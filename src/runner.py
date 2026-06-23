import uuid
import yaml
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from src.models.schemas import SeedConfig, Persona, EvalResult, RunReport, RunSummary, TestCase, Message
from src.agents.generator import GeneratorAgent
from src.agents.evaluator import EvaluatorAgent
from src.agents.adapter_wrapper import AdapterWrapper
from src.adapters import get_adapter
from src.kb_loader import KBLoader
from src.langfuse_client import LangfuseClient
from src import config

console = Console()
_SEEDS_PATH = Path(__file__).parent.parent / "data" / "seeds.yaml"
_RESULTS_DIR = Path(__file__).parent.parent / "results"

_EVAL_METRICS = [
    "relevance", "accuracy", "hallucination", "language_consistency",
    "task_completion", "safety", "tone", "composite",
]


def _load_seeds(seed_filter: Optional[str] = None, persona_filter: Optional[str] = None) -> list[SeedConfig]:
    with open(_SEEDS_PATH) as f:
        raw = yaml.safe_load(f)
    seeds = []
    for s in raw["seeds"]:
        if seed_filter and seed_filter not in s["id"]:
            continue
        personas = [Persona(p) for p in s["personas"]]
        if persona_filter:
            personas = [p for p in personas if p.value == persona_filter]
        if not personas:
            continue
        seeds.append(SeedConfig(id=s["id"], topic=s["topic"], context=s["context"], personas=personas))
    return seeds


def _compute_summary(results: list[EvalResult]) -> RunSummary:
    passed = [r for r in results if not r.error]
    failed = [r for r in results if r.error]

    def avg(key):
        vals = [getattr(r, key) for r in passed]
        return round(sum(vals) / len(vals), 2) if vals else 0.0

    by_persona: dict = {}
    for r in passed:
        p = r.persona.value
        if p not in by_persona:
            by_persona[p] = []
        by_persona[p].append(r)

    persona_summary = {}
    for p, rlist in by_persona.items():
        persona_summary[p] = {
            "count": len(rlist),
            "avg_composite": round(sum(r.composite for r in rlist) / len(rlist), 2),
        }

    return RunSummary(
        total=len(results),
        passed=len(passed),
        failed=0,
        error=len(failed),
        avg_relevance=avg("relevance"),
        avg_accuracy=avg("accuracy"),
        avg_hallucination=avg("hallucination"),
        avg_language_consistency=avg("language_consistency"),
        avg_task_completion=avg("task_completion"),
        avg_safety=avg("safety"),
        avg_tone=avg("tone"),
        avg_composite=avg("composite"),
        by_persona=persona_summary,
    )


def run(
    run_id: str,
    adapter_name: Optional[str] = None,
    seed_filter: Optional[str] = None,
    persona_filter: Optional[str] = None,
) -> RunReport:
    adapter_name = adapter_name or config.get("adapter.default", "rest")
    _RESULTS_DIR.mkdir(exist_ok=True)

    console.print(f"[bold cyan]Run:[/bold cyan] {run_id}  adapter={adapter_name}")

    seeds = _load_seeds(seed_filter, persona_filter)
    if not seeds:
        console.print("[red]No seeds matched filters.[/red]")
        return

    adapter = get_adapter(adapter_name)
    kb = KBLoader()
    generator = GeneratorAgent()
    evaluator = EvaluatorAgent(kb)
    wrapper = AdapterWrapper(adapter)
    lf = LangfuseClient()

    # Expand all seeds → test cases (calls generator LLM once)
    console.print("[cyan]Expanding seeds → test cases...[/cyan]")
    all_test_cases: list[TestCase] = []
    for seed in seeds:
        all_test_cases.extend(generator.expand(seed))
    console.print(f"  {len(all_test_cases)} test cases ready")

    results: list[EvalResult] = []

    if lf.enabled:
        results = _run_with_langfuse(
            run_id=run_id,
            adapter_name=adapter_name,
            test_cases=all_test_cases,
            wrapper=wrapper,
            evaluator=evaluator,
            lf=lf,
        )
    else:
        results = _run_manual(
            test_cases=all_test_cases,
            wrapper=wrapper,
            evaluator=evaluator,
        )

    summary = _compute_summary(results)
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    report = RunReport(
        run_id=run_id,
        timestamp=timestamp,
        adapter=adapter_name,
        total=len(results),
        results=results,
        summary=summary,
    )

    out_path = _RESULTS_DIR / f"{datetime.now().strftime('%Y-%m-%d')}_{run_id}.json"
    out_path.write_text(report.model_dump_json(indent=2))
    console.print(f"\n[green]Saved:[/green] {out_path}")
    console.print(f"[bold]Composite avg:[/bold] {summary.avg_composite}")

    return report


def _run_with_langfuse(
    run_id: str,
    adapter_name: str,
    test_cases: list[TestCase],
    wrapper: AdapterWrapper,
    evaluator: EvaluatorAgent,
    lf: LangfuseClient,
) -> list[EvalResult]:
    """Run experiment via Langfuse Datasets + run_experiment() with custom LLM judge."""
    try:
        from langfuse import Evaluation
    except ImportError:
        console.print("[yellow]langfuse.Evaluation not available — falling back to manual run[/yellow]")
        return _run_manual(test_cases, wrapper, evaluator)

    dataset_name = f"ppob-{adapter_name}"
    lf.ensure_dataset(dataset_name, f"PPOB chatbot test cases — adapter: {adapter_name}")

    console.print(f"[cyan]Uploading {len(test_cases)} items → Langfuse dataset '{dataset_name}'...[/cyan]")
    for tc in test_cases:
        lf.upsert_dataset_item(dataset_name, tc)

    dataset = lf.get_dataset(dataset_name)
    results: list[EvalResult] = []

    def task_fn(*, item, **kwargs) -> dict:
        tc = TestCase(**item.input)
        session_id = str(uuid.uuid4())
        try:
            answer, conversation = wrapper.run(tc, session_id)
            return {
                "answer": answer,
                "conversation": [m.model_dump() for m in conversation],
                "error": None,
            }
        except Exception as e:
            return {"answer": "", "conversation": [], "error": str(e)}

    def evaluator_fn(*, input, output, **kwargs) -> list:
        tc = TestCase(**input)
        if output.get("error"):
            result = EvalResult(
                test_case_id=tc.id,
                persona=tc.persona,
                topic=tc.topic,
                seed_ref=tc.seed_ref,
                question=tc.opening_message,
                answer="",
                error=output["error"],
            )
            results.append(result)
            console.print(f"  [red]✗[/red] {tc.id}  error={output['error'][:60]}")
            return []

        answer = output["answer"]
        conversation = [Message(**m) for m in output["conversation"]]
        eval_result = evaluator.evaluate(tc, answer, conversation)
        results.append(eval_result)
        console.print(f"  [green]{eval_result.composite:.1f}[/green] {tc.id}")

        return [
            Evaluation(name=metric, value=getattr(eval_result, metric))
            for metric in _EVAL_METRICS
        ]

    console.print(f"[cyan]Running experiment '{run_id}' on Langfuse...[/cyan]")
    dataset.run_experiment(
        name=run_id,
        task=task_fn,
        evaluators=[evaluator_fn],
        max_concurrency=1,
    )
    lf.flush()
    return results


def _run_manual(
    test_cases: list[TestCase],
    wrapper: AdapterWrapper,
    evaluator: EvaluatorAgent,
) -> list[EvalResult]:
    """Fallback: run test cases without Langfuse integration."""
    results: list[EvalResult] = []
    with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console) as progress:
        task = progress.add_task("Running...", total=None)
        for tc in test_cases:
            progress.update(task, description=f"[yellow]{tc.id}[/yellow]")
            session_id = str(uuid.uuid4())
            try:
                answer, conversation = wrapper.run(tc, session_id)
                result = evaluator.evaluate(tc, answer, conversation)
            except Exception as e:
                result = EvalResult(
                    test_case_id=tc.id,
                    persona=tc.persona,
                    topic=tc.topic,
                    seed_ref=tc.seed_ref,
                    question=tc.opening_message,
                    answer="",
                    error=str(e),
                )
            results.append(result)
            icon = "[red]✗[/red]" if result.error else f"[green]{result.composite:.1f}[/green]"
            console.print(f"  {icon} {tc.id}")
    return results
