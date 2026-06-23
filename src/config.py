import os
import yaml
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

_ROOT = Path(__file__).parent.parent
_config: dict = {}


def load() -> dict:
    global _config
    if _config:
        return _config
    config_path = _ROOT / "config.yaml"
    with open(config_path) as f:
        _config = yaml.safe_load(f)
    return _config


def get(key: str, default=None):
    parts = key.split(".")
    node = load()
    for p in parts:
        if not isinstance(node, dict):
            return default
        node = node.get(p)
        if node is None:
            return default
    # Expand ${ENV_VAR} references in string values
    if isinstance(node, str) and node.startswith("${") and node.endswith("}"):
        env_key = node[2:-1]
        return os.getenv(env_key, default)
    return node


def env(key: str, default: str = "") -> str:
    return os.getenv(key, default)


def maia_api_key() -> str:
    return env("MAIA_API_KEY") or env("LLM_API_KEY")


def llm_base_url() -> str:
    return env("BASE_URL") or get("llm.base_url", "https://maiarouter.ai/v1")


def langfuse_keys() -> dict:
    return {
        "public_key": env("LANGFUSE_PUBLIC_KEY"),
        "secret_key": env("LANGFUSE_SECRET_KEY"),
        "host": env("LANGFUSE_HOST") or env("LANGFUSE_BASE_URL") or get("langfuse.host", "https://cloud.langfuse.com"),
    }


def ppob_repo_path() -> str:
    return env("PPOB_REPO_PATH") or get("adapter.ppob.ppob_repo_path", "")


def test_wa_number() -> str:
    return env("TEST_WA_NUMBER") or get("adapter.ppob.test_wa_number", "") or get("adapter.whatsapp.test_wa_number", "")
