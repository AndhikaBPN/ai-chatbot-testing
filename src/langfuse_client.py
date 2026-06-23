from __future__ import annotations

from langfuse import Langfuse
from src.models.schemas import TestCase
from src import config


class LangfuseClient:
    def __init__(self):
        keys = config.langfuse_keys()
        self._enabled = config.get("langfuse.enabled", True)
        if self._enabled:
            self.lf = Langfuse(
                public_key=keys["public_key"],
                secret_key=keys["secret_key"],
                host=keys["host"],
            )

    @property
    def enabled(self) -> bool:
        return self._enabled

    # ── Dataset management ────────────────────────────────────────────────

    def ensure_dataset(self, name: str, description: str = "") -> None:
        """Create dataset if not exists (idempotent)."""
        if not self._enabled:
            return
        try:
            self.lf.get_dataset(name)
        except Exception:
            self.lf.create_dataset(name=name, description=description)

    def upsert_dataset_item(self, dataset_name: str, tc: TestCase) -> None:
        """Upload test case as dataset item. Uses tc.id as upsert key."""
        if not self._enabled:
            return
        self.lf.create_dataset_item(
            dataset_name=dataset_name,
            id=tc.id,
            input=tc.model_dump(mode="json"),
            metadata={
                "seed_ref": tc.seed_ref,
                "persona": tc.persona.value,
                "topic": tc.topic,
            },
        )

    def get_dataset(self, name: str):
        """Return Langfuse dataset object for run_experiment()."""
        return self.lf.get_dataset(name)

    def flush(self) -> None:
        if self._enabled:
            self.lf.flush()
