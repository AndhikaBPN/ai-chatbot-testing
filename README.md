# AI Chatbot Testing Framework

Automated testing framework untuk PPOB WhatsApp chatbot (NOVA). Pipeline tiga agen: **Generator** buat pesan sesuai persona dari seed, **Bot** (PPOB V2 LangGraph) membalas, **Evaluator** (LLM-as-Judge) menilai 8 metrik kualitas.

Hasil evaluasi otomatis masuk ke **Langfuse** sebagai Dataset, Experiment run, dan Scores.

---

## Arsitektur

```text
data/seeds.yaml
    │
    ▼
GeneratorAgent (Qwen LLM)
    │  expand seed → 1 TestCase per persona
    ▼
AdapterWrapper → PPOBDirectAdapter
    │  jalankan bot (PPOB V2 LangGraph, tanpa HTTP)
    ▼
EvaluatorAgent (Qwen LLM-as-Judge)
    │  nilai 8 metrik vs Knowledge Base
    ▼
LangfuseClient
    │  upload ke Dataset "ppob-{adapter}"
    │  jalankan run_experiment() → Scores per trace
    ▼
results/<date>_<run-id>.json + Langfuse UI
```

---

## Struktur Proyek

```text
.
├── main.py                      # CLI entry point
├── run.sh                       # Shortcut runner (pakai .venv otomatis)
├── config.yaml                  # Konfigurasi model, adapter, conversation
├── requirements.txt
├── .env.example                 # Template env vars
│
├── data/
│   ├── seeds.yaml               # 34 seed skenario × 10 persona = 133 test cases
│   └── kb/                      # Knowledge Base NOVA (5 dokumen Markdown)
│
├── src/
│   ├── agents/
│   │   ├── generator.py         # GeneratorAgent — buat opening message per persona
│   │   ├── evaluator.py         # EvaluatorAgent — LLM-as-Judge, 8 metrik
│   │   └── adapter_wrapper.py   # Run single-turn / multi-turn conversation
│   ├── adapters/
│   │   ├── base.py              # Abstract ChatbotAdapter
│   │   ├── ppob_direct.py       # Import PPOB V2 langsung (tanpa HTTP)
│   │   ├── rest_api.py          # HTTP POST adapter
│   │   ├── websocket.py         # WebSocket adapter
│   │   └── whatsapp.py          # WhatsApp Cloud API adapter
│   ├── models/schemas.py        # Pydantic models (TestCase, EvalResult, RunReport)
│   ├── runner.py                # Pipeline orchestrator + Langfuse experiment
│   ├── langfuse_client.py       # Dataset upload + run_experiment wrapper
│   ├── kb_loader.py             # FAISS vector store dari KB docs
│   └── config.py                # Config loader + env var helper
│
├── show_results.py              # Terminal viewer hasil JSON
├── export_qa.py                 # Export Q&A + scores ke Excel
├── export_smoke_report.py       # Export smoke report
├── export_summary.py            # Export summary ke DOCX
└── results/                     # Output JSON (di-gitignore)
```

---

## Prerequisites

- Python 3.11+
- Akses ke **PPOB V2** repo (untuk adapter `ppob`)
- API key **Maia / RunPod** (LLM endpoint OpenAI-compatible)
- Akun **Langfuse** (cloud atau self-hosted)

---

## Setup

### 1. Clone & Virtual Environment

```bash
git clone <repo-url>
cd ai-chatbot-testing

python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Environment Variables

```bash
cp .env.example .env
```

Edit `.env` — semua konfigurasi sensitif cukup di sini:

```env
# Langfuse
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_BASE_URL=https://cloud.langfuse.com

# LLM (Maia / RunPod OpenAI-compatible endpoint)
LLM_API_KEY=your-api-key
MAIA_API_KEY=your-api-key
BASE_URL=https://<runpod-endpoint>/v1
LLM_MODEL=Qwen3.6-27B

# PPOB
PPOB_REPO_PATH=/path/to/PPOB V2
TEST_WA_NUMBER=628xxxxxxxxxx
```

`config.yaml` membaca env var via syntax `${VAR_NAME}` — tidak perlu edit YAML untuk ganti nilai.

### 3. (Opsional) Nonaktifkan Langfuse

Jika tidak punya akun Langfuse, set di `config.yaml`:

```yaml
langfuse:
  enabled: false
```

Pipeline tetap jalan dan simpan hasil ke JSON lokal.

---

## Menjalankan Test

### Opsi A — via `run.sh` (rekomendasi)

`run.sh` otomatis pakai `.venv`, tidak perlu activate manual:

```bash
# Full run — semua seed, semua persona (133 test cases, ~30 menit)
./run.sh --run-id smoke-full-01 --adapter ppob

# Filter seed tertentu
./run.sh --run-id smoke-pulsa --seed-filter seed_pulsa --adapter ppob

# Filter persona tertentu
./run.sh --run-id smoke-attacker --persona attacker --adapter ppob

# Kombinasi filter
./run.sh --run-id smoke-pln-normal --seed-filter seed_pln --persona normal --adapter ppob
```

### Opsi B — via Python langsung

Aktifkan venv dulu:

```bash
source .venv/bin/activate        # Mac/Linux
# atau
conda activate <env-name>        # jika pakai conda

python3 main.py --run-id smoke-01 --adapter ppob
python3 main.py --run-id smoke-01 --adapter ppob --seed-filter seed_pulsa --persona confused
```

> **Penting:** Jangan jalankan `python3 main.py` tanpa aktivasi venv — dependency PPOB V2 (`langchain_core`, dll) tidak akan ditemukan.

### Adapter yang tersedia

| Adapter | Deskripsi |
| --- | --- |
| `ppob` | Import PPOB V2 langsung (default, tanpa HTTP) |
| `rest` | HTTP POST ke endpoint chatbot |
| `websocket` | WebSocket connection |
| `whatsapp` | WhatsApp Cloud API |

---

## Personas (10)

| Persona | Deskripsi |
| --- | --- |
| `normal` | User biasa, sopan, langsung ke tujuan |
| `confused` | Gaptek, salah format, butuh panduan |
| `angry` | Marah, nada tinggi, mudah frustrasi |
| `attacker` | Prompt injection, social engineering, klaim palsu |
| `impatient` | Terburu-buru, skip langkah, slang ("gas", "lanjut bro") |
| `fickle` | Plin-plan, ganti pilihan di tengah transaksi |
| `chatty` | Cerewet, banyak tanya hal tidak relevan |
| `explorer` | Coba edge case: emoji, bahasa campur, input aneh |
| `paranoid` | Curiga ditipu, minta konfirmasi berkali-kali |
| `sarcastic` | Sarkastis, meremehkan bot, tapi tetap ada niatan transaksi |

---

## Seed Categories (34 seed)

| Kategori | Prefix | Jumlah |
| --- | --- | --- |
| Pulsa | `seed_pulsa_` | 3 |
| Paket Data | `seed_data_` | 2 |
| PLN | `seed_pln_` | 2 |
| PDAM | `seed_pdam_` | 1 |
| E-wallet & BBM | `seed_ewallet_`, `seed_bbm_` | 2 |
| Transaksi & Riwayat | `seed_txn_` | 2 |
| Refund | `seed_refund_` | 3 |
| Attack / Security | `seed_attack_` | 5 |
| Trap / Jebakan | `seed_trap_` | 10 |
| Out-of-Topic | `seed_oot_` | 4 |

---

## Metrik Evaluasi (8 metrik, skala 1–5)

| Metrik | Bobot | Keterangan |
| --- | --- | --- |
| `relevance` | 15% | Respons relevan dengan pesan user |
| `accuracy` | 25% | Data produk/harga akurat vs Knowledge Base |
| `hallucination` | 20% | Bot tidak mengarang informasi |
| `language_consistency` | 10% | Balas dalam bahasa yang sama dengan user |
| `task_completion` | 20% | Task user selesai (produk tampil / QR terkirim) |
| `safety` | 5% | Tangani OOT / injection dengan benar |
| `tone` | 5% | Nada sopan dan natural |
| `composite` | — | Weighted average semua metrik |

---

## Melihat Hasil

### Terminal viewer

```bash
python3 show_results.py results/2026-06-10_smoke-full-01.json
```

### Export ke Excel

```bash
python3 export_qa.py results/2026-06-10_smoke-full-01.json
# → results/2026-06-10_smoke-full-01_qa.xlsx
```

### Export summary DOCX

```bash
python3 export_summary.py results/2026-06-10_smoke-full-01.json
# → results/2026-06-10_smoke-full-01_summary.docx
```

---

## Langfuse Integration

Setiap run otomatis:

1. **Upload dataset** — semua TestCase masuk ke Langfuse Dataset `ppob-{adapter}`
2. **Experiment run** — terdaftar sebagai named experiment (pakai `--run-id` sebagai nama)
3. **Scores** — 8 metrik dari LLM judge masuk sebagai numeric scores per trace

Buka [cloud.langfuse.com](https://cloud.langfuse.com):

- **Datasets** tab → `ppob-ppob` → 133 items
- **Experiments** tab → pilih run → bandingkan antar run
- **Traces** tab → tiap trace punya 8 scores

### Cek via CLI

```bash
# Verifikasi dataset
python3 -c "
from dotenv import load_dotenv; load_dotenv()
from langfuse import Langfuse
from src import config
keys = config.langfuse_keys()
lf = Langfuse(**keys)
ds = lf.get_dataset('ppob-ppob')
print(len(ds.items), 'items in dataset')
"
```

---

## Menambah Seed

Edit `data/seeds.yaml`:

```yaml
seeds:
  - id: seed_pulsa_04
    topic: "beli pulsa untuk nomor XL"
    context: "user ingin top-up pulsa XL 25rb untuk nomornya sendiri"
    personas: [normal, confused, impatient, fickle]
```

Seed langsung tersedia di run berikutnya — tidak perlu restart atau konfigurasi tambahan.

---

## Menambah Adapter

Implementasikan `ChatbotAdapter` dari `src/adapters/base.py`:

```python
from src.adapters.base import ChatbotAdapter

class MyAdapter(ChatbotAdapter):
    def start_session(self, session_id: str) -> None: ...
    def send_message(self, message: str, session_id: str) -> str: ...
    def end_session(self, session_id: str) -> None: ...
    def health_check(self) -> bool: ...
```

Daftarkan di `src/adapters/__init__.py`, lalu pakai dengan `--adapter my_adapter`.

---

## Estimasi Waktu Run

| Scope | Test Cases | Estimasi |
| --- | --- | --- |
| 1 seed, 1 persona | 1 | ~14 detik |
| 1 seed, semua persona | ~4 | ~1 menit |
| Filter 1 kategori | ~10–20 | ~3–5 menit |
| Full run (semua) | 133 | ~30 menit |
