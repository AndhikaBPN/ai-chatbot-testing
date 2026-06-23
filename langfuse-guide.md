# Langfuse — Panduan Lengkap

> Sumber: langfuse.com/docs (diteliti Juni 2026). Semua kode Python verified dari docs resmi.

---

## 1. Apa itu Langfuse?

Langfuse adalah **LLM observability & evaluation platform** open-source yang natively mengerti konsep LLM:
- Token usage (input, output, cache, audio)
- Model parameters & prompt/completion pairs
- Multi-turn conversation tracking
- Evaluation scores

**Beda dari APM biasa (Datadog, New Relic):** tool umum tidak bisa render conversational traces, extract natural-language signals, atau support agent rollouts.

**Self-hostable** via Docker Compose. Cloud version tersedia di cloud.langfuse.com.

---

## 2. Data Model (Hierarki)

```
Session
└── Trace (1 atau lebih per session)
    └── Observation (nested, 1 atau lebih per trace)
        ├── Span       → langkah generik (retrieval, tool call, dll)
        ├── Generation → panggilan LLM (punya model, tokens, prompt)
        └── Event      → one-off event tanpa durasi

Score → attach ke: Trace | Observation | Session | DatasetRun
```

### Session
- Grouping abstraction untuk **multi-turn conversation**
- Semua Trace dalam satu session share `session_id` yang sama
- Bukan ownership hierarchy — hanya label pengelompokan
- Diakses via Langfuse UI untuk lihat full conversation replay

### Trace
- **Satu request atau operasi** end-to-end
- Container untuk semua Observations dalam request itu
- Attributes: `user_id`, `session_id`, `tags`, `metadata`, `name`, `version`
- Attributes propagate ke semua Observations di dalamnya
- Input/output trace = input/output dari root observation (bisa di-override)

### Observation
- Langkah individual dalam satu Trace
- Tipe: `span` (generik), `generation` (LLM call), `event`
- Bisa nested — span boleh punya child spans/generations
- Generation punya field khusus: `model`, `usage_details`, `prompt`

### Score
- Hasil evaluasi, attach ke satu entity
- **4 tipe data:**
  | Type | Value | Contoh |
  | --- | --- | --- |
  | NUMERIC | float | `0.9` |
  | BOOLEAN | 0 atau 1 | `1` (true) |
  | CATEGORICAL | string | `"correct"` |
  | TEXT | string (1–500 char) | `"Jawaban kurang lengkap"` |
- **3 sumber:** `API` (programmatic), `EVAL` (LLM-as-Judge otomatis), `ANNOTATION` (manual)
- Attach ke: `trace_id`, `observation_id`, `session_id`, atau `dataset_run_id`

### Dataset
- Koleksi **input + optional expected_output** untuk evaluasi terkontrol
- Dipakai saat run experiments (bukan production monitoring)
- Format: JSON array of items

### Dataset Run (Experiment)
- Named evaluation session yang jalankan task terhadap semua Dataset items
- Link Dataset items ke Traces via `DatasetRunItems`
- `DatasetRunItems` reference `trace_id` (bukan `observation_id` — itu legacy)
- Hasil tampil di Langfuse UI untuk perbandingan antar run

---

## 3. Langfuse Mapping untuk Chatbot Testing

| Konsep Testing | Langfuse Entity |
| --- | --- |
| 1 sesi percakapan (A–Z) | Session |
| 1 exchange pesan (user→bot) | Trace |
| 1 LLM call dalam pipeline bot | Generation (Observation) |
| Nilai kualitas response | Score (NUMERIC/CATEGORICAL) |
| Transaksi berhasil? | Score (BOOLEAN) |
| Kumpulan skenario test | Dataset |
| 1 full test run semua skenario | Dataset Run / Experiment |

---

## 4. Setup

### Install SDK

```bash
pip install langfuse
```

### Environment Variables

```bash
export LANGFUSE_PUBLIC_KEY="pk-lf-..."
export LANGFUSE_SECRET_KEY="sk-lf-..."
export LANGFUSE_HOST="http://localhost:3000"  # self-hosted
# atau https://cloud.langfuse.com untuk cloud
```

### Init Client

```python
from langfuse import get_client

langfuse = get_client()
```

---

## 5. Tracing — Python SDK

### Method 1: `@observe()` Decorator (paling simpel)

Otomatis capture input, output, timing, error tanpa ubah logic fungsi.

```python
from langfuse import observe, propagate_attributes

@observe()
def process_message(user_message: str, session_id: str, user_id: str):
    with propagate_attributes(
        session_id=session_id,
        user_id=user_id,
        metadata={"persona": "P1_normal"}
    ):
        response = call_llm(user_message)
    return response

@observe(name="llm-call", as_type="generation")
def call_llm(prompt: str):
    # dipanggil dari dalam process_message → otomatis jadi child observation
    return "response dari LLM"
```

**Parameter `@observe()`:**
- `name` — custom name untuk observation
- `as_type` — `"span"` atau `"generation"`
- `capture_input` — default `True`
- `capture_output` — default `True`

**Caveat:** Ada bug di SDK v3 untuk async generators (`<async_generator>` muncul sebagai output). Pakai context manager jika butuh async.

---

### Method 2: Context Manager (kontrol penuh)

```python
from langfuse import get_client, propagate_attributes

langfuse = get_client()

# Satu turn percakapan = satu Trace
with langfuse.start_as_current_observation(
    as_type="span",
    name="conversation-turn",
    input={"user": "mau beli pulsa 50rb"}
) as root_span:

    with propagate_attributes(
        session_id="session_abc_123",
        user_id="user_456",
        metadata={"persona": "P3_tidak_sabar", "turn": 2}
    ):
        # LLM call → jadi Generation child
        with langfuse.start_as_current_observation(
            as_type="generation",
            name="llm-response",
            model="claude-sonnet-4-6",
            input={"messages": [{"role": "user", "content": "mau beli pulsa 50rb"}]}
        ) as gen:
            bot_response = "Silakan masukkan nomor HP tujuan"
            gen.update(
                output=bot_response,
                usage_details={"input_tokens": 20, "output_tokens": 15}
            )

    root_span.update(output={"bot": bot_response})
```

---

### Method 3: Manual (untuk parallel/background tasks)

```python
span = langfuse.start_observation(name="background-task")
span.update(input="data")
# ... kerjaan ...
span.update(output="hasil")
span.end()  # WAJIB dipanggil manual
```

---

### Override Trace Input/Output (untuk LLM-as-Judge)

Default: trace I/O = root observation I/O. Kalau butuh set eksplisit:

```python
# Via context manager
root_span.set_trace_io(
    input={"question": "mau beli pulsa 50rb"},
    output={"answer": "Silakan masukkan nomor HP"}
)

# Via decorator context
from langfuse import get_client
langfuse = get_client()
langfuse.set_current_trace_io(
    input={"question": user_input},
    output={"answer": bot_response}
)
```

---

### Propagate Attributes (Session + User)

```python
from langfuse import propagate_attributes

# Semua observations dalam block ini dapat session_id, user_id, metadata
with propagate_attributes(
    session_id="conv_001",
    user_id="tester_P1",
    metadata={"scenario": "happy_path_pulsa", "persona": "P1"},
    version="1.0.0"
):
    # ... logic ...
```

---

### Flush & Shutdown

```python
langfuse.flush()     # kirim semua buffered data sekarang
langfuse.shutdown()  # graceful shutdown (flush + stop threads)
```

Penting di script satu kali jalan (non-server), panggil `flush()` sebelum exit.

---

## 6. Scoring

### Programmatic Score Creation

```python
# Low-level (paling fleksibel)
langfuse.create_score(
    name="intent_recognition",
    value=1,                      # BOOLEAN: 0 atau 1
    trace_id="trace_id_here",
    data_type="BOOLEAN",
    comment="Bot berhasil kenali intent beli pulsa"
)

langfuse.create_score(
    name="response_accuracy",
    value=0.85,                   # NUMERIC: 0.0–1.0
    trace_id="trace_id_here",
    data_type="NUMERIC"
)

langfuse.create_score(
    name="graceful_error_handling",
    value="handled_well",         # CATEGORICAL
    trace_id="trace_id_here",
    data_type="CATEGORICAL"
)

# Session-level score (seluruh percakapan)
langfuse.create_score(
    name="transaction_completion",
    value=1,
    session_id="session_abc_123",
    data_type="BOOLEAN"
)
```

### Contextual Scoring (dalam observation)

```python
with langfuse.start_as_current_observation(as_type="span", name="turn") as span:
    # Score span ini
    span.score(name="tone_appropriateness", value=0.9, data_type="NUMERIC")
    # Score trace-nya
    span.score_trace(name="context_retention", value=1, data_type="BOOLEAN")

# Atau via langfuse client
langfuse.score_current_span(name="response_accuracy", value=0.8, data_type="NUMERIC")
langfuse.score_current_trace(name="intent_recognition", value=1, data_type="BOOLEAN")
```

### Idempotency (hindari duplikat score)

```python
langfuse.create_score(
    name="accuracy",
    value=0.9,
    trace_id="trace_123",
    score_id="trace_123-accuracy",  # key unik = tidak duplikat walau dipanggil 2x
    data_type="NUMERIC"
)
```

---

## 7. LLM-as-Judge (Automated Evaluation)

### Setup via UI

1. Buka **Evaluators** page di Langfuse dashboard
2. Klik `+ Set up Evaluator`
3. Pilih model (harus support structured output)
4. Pilih tipe evaluator:
   - **Managed** — pre-built (Hallucination, Toxicity, Helpfulness, Context-Relevance)
   - **Custom** — tulis prompt sendiri dengan `{{variable}}` placeholders

### Variabel dalam prompt evaluator

```
{{input}}         → user message
{{output}}        → bot response
{{ground_truth}}  → expected output (dari dataset)
```

Contoh custom prompt:

```
Evaluate if the chatbot correctly recognized the user's intent.

User message: {{input}}
Chatbot response: {{output}}

Did the bot correctly identify what the user wants? Answer: true or false.
```

### Target evaluasi

- **Observations (recommended)** — lebih cepat (seconds), precision per operasi
- **Traces (legacy)** — full context, lebih lambat

### Biaya

~$0.01–0.10 per evaluasi. Pakai sampling rate (misal 20%) untuk hemat biaya di production.

### Debug

Filter tracing table dengan environment `langfuse-llm-as-a-judge` untuk lihat semua eksekusi judge.

---

## 8. Dataset & Experiments

### Buat Dataset

```python
langfuse.create_dataset(name="ppob-scenarios")

# Tambah items
langfuse.create_dataset_item(
    dataset_name="ppob-scenarios",
    input={"persona": "P1", "message": "beli pulsa 50rb ke 08123456789"},
    expected_output={"intent": "buy_pulsa", "nominal": 50000, "phone": "08123456789"},
    metadata={"scenario": "happy_path_pulsa", "priority": "critical"}
)
```

### Run Experiment via SDK

```python
from langfuse import get_client, Evaluation

langfuse = get_client()

def test_chatbot(*, item, **kwargs):
    """Task: jalankan satu skenario"""
    response = my_chatbot.send_message(item.input["message"])
    return response

def eval_intent(*, input, output, expected_output, **kwargs):
    """Item-level evaluator"""
    intent_correct = output.get("intent") == expected_output.get("intent")
    return Evaluation(
        name="intent_recognition",
        value=1.0 if intent_correct else 0.0,
        comment=f"Expected: {expected_output.get('intent')}, Got: {output.get('intent')}"
    )

dataset = langfuse.get_dataset("ppob-scenarios")
result = dataset.run_experiment(
    name="ppob-test-run-001",
    description="Test run persona P1 happy path",
    task=test_chatbot,
    evaluators=[eval_intent],
    max_concurrency=5,
    metadata={"version": "v1.0.0", "date": "2026-06-08"}
)

print(result.format())
langfuse.flush()
```

### Low-Level Manual Approach

```python
from datetime import datetime
from langfuse import get_client

langfuse = get_client()
dataset = langfuse.get_dataset("ppob-scenarios")
run_name = f"manual-run-{datetime.now().isoformat()}"

for item in dataset.items:
    with item.run(
        run_name=run_name,
        run_description="Manual test run",
        run_metadata={"model": "claude-sonnet-4-6"}
    ) as root_span:
        output = my_chatbot.process(item.input)

        # Evaluate dan score langsung
        score = evaluate_with_llm(item.input, output, item.expected_output)
        root_span.score_trace(
            name="response_quality",
            value=score,
            data_type="NUMERIC"
        )

langfuse.flush()
```

---

## 9. Multi-Turn Conversation Pattern

Pattern untuk test chatbot multi-turn (seluruh conversation = 1 Session):

```python
from langfuse import get_client, propagate_attributes
import uuid

langfuse = get_client()

def run_conversation_test(persona_id: str, scenario: list[dict]):
    """
    scenario = list of {"user": "...", "expected_bot_action": "..."}
    """
    session_id = f"test-{persona_id}-{uuid.uuid4().hex[:8]}"
    conversation_history = []

    for turn_idx, turn in enumerate(scenario):
        user_message = turn["user"]

        with langfuse.start_as_current_observation(
            as_type="span",
            name=f"turn-{turn_idx + 1}",
            input={"user": user_message}
        ) as root_span:

            with propagate_attributes(
                session_id=session_id,
                user_id=f"tester_{persona_id}",
                metadata={
                    "persona": persona_id,
                    "turn": turn_idx + 1,
                    "scenario": turn.get("scenario_name", "")
                }
            ):
                # Kirim ke chatbot
                with langfuse.start_as_current_observation(
                    as_type="generation",
                    name="bot-response",
                    input={"messages": conversation_history + [{"role": "user", "content": user_message}]}
                ) as gen:
                    bot_response = chatbot.send(user_message, history=conversation_history)
                    gen.update(output=bot_response)

            root_span.update(output={"bot": bot_response})

            # Score turn ini
            trace_id = langfuse.get_current_trace_id()
            langfuse.create_score(
                name="intent_recognition",
                value=judge_intent(user_message, bot_response),
                trace_id=trace_id,
                data_type="BOOLEAN"
            )

        conversation_history.append({"role": "user", "content": user_message})
        conversation_history.append({"role": "assistant", "content": bot_response})

    # Session-level score (keseluruhan conversation)
    langfuse.create_score(
        name="transaction_completion",
        value=1 if check_transaction_complete(conversation_history) else 0,
        session_id=session_id,
        data_type="BOOLEAN"
    )

langfuse.flush()
```

---

## 10. Self-Hosting via Docker Compose

### Langkah

```bash
# 1. Clone repo
git clone https://github.com/langfuse/langfuse.git
cd langfuse

# 2. Edit docker-compose.yml
#    Cari semua baris dengan komentar "# CHANGEME"
#    Ganti dengan password/secret yang kuat

# 3. Jalankan
docker compose up

# Tunggu 2–3 menit sampai log "Ready" muncul
# Akses di http://localhost:3000
```

### Management Commands

```bash
docker compose down          # stop
docker compose down -v       # stop + hapus volumes (DATA HILANG)
docker compose up --pull always  # upgrade ke versi terbaru
```

### Konfigurasi Penting

Set environment variables ini di `docker-compose.yml`:

```
NEXTAUTH_SECRET=<random-32-char-string>
SALT=<random-32-char-string>
DATABASE_URL=postgresql://user:password@db:5432/langfuse
LANGFUSE_S3_EVENT_UPLOAD_BUCKET=<bucket-name>
```

### Koneksi dari Python SDK

```bash
export LANGFUSE_HOST="http://localhost:3000"
export LANGFUSE_PUBLIC_KEY="pk-lf-..."  # dari Settings di UI
export LANGFUSE_SECRET_KEY="sk-lf-..."
```

### Catatan Production

- Docker Compose **tidak** high-availability, tidak auto-scale, tidak built-in backup
- Untuk production serius → pakai Kubernetes
- MinIO untuk blob storage (media uploads tidak accessible external by default)

---

## 11. Ringkasan Kriteria Evaluasi Project Ini

| Kriteria | Score Type | Cara Score |
| --- | --- | --- |
| `intent_recognition` | BOOLEAN | Trace-level, per turn |
| `context_retention` | BOOLEAN | Trace-level, per turn |
| `response_accuracy` | NUMERIC (0–1) | Trace-level, per turn |
| `transaction_completion` | BOOLEAN | Session-level, akhir conversation |
| `graceful_error_handling` | CATEGORICAL (`handled_well`/`partial`/`failed`) | Trace-level |
| `tone_appropriateness` | NUMERIC (0–1) | Trace-level, per turn |

---

## 12. Quick Reference

```python
from langfuse import get_client, observe, propagate_attributes, Evaluation

langfuse = get_client()

# Trace
with langfuse.start_as_current_observation(as_type="span", name="turn") as span:
    with propagate_attributes(session_id="s1", user_id="u1"):
        with langfuse.start_as_current_observation(as_type="generation", name="llm") as gen:
            gen.update(output="response", model="claude-sonnet-4-6")

# Score
langfuse.create_score(name="metric", value=0.9, trace_id="...", data_type="NUMERIC")

# Experiment
result = langfuse.run_experiment(name="run-001", data=[...], task=my_fn, evaluators=[eval_fn])

# Flush (selalu di akhir script)
langfuse.flush()
```

---

*Sources: langfuse.com/docs — glossary, data-model, sessions, scores/data-model, experiments/data-model, sdk/python/decorators, evaluation-methods/scores-via-sdk, evaluation-methods/llm-as-a-judge, experiments/experiments-via-sdk, self-hosting/deployment/docker-compose*
