# Bot vs Bot — Automated CS Bot Testing Framework

Framework pengujian otomatis untuk PPOB V2 (NOVA) WhatsApp CS bot. Pipeline tiga agen: **Generator** membuat variasi pertanyaan dari seed, **CS Bot** menjawab, **Evaluator** menilai kualitas jawaban berdasarkan Knowledge Base.

---

## Arsitektur

```
seeds.yaml
    │
    ▼
GeneratorAgent ──► expand per persona (normal / angry / confused / attacker)
    │
    ▼
CSBotWrapper ──► PPOB V2 LangGraph agent (Qwen3.6-27B via RunPod)
    │
    ▼
EvaluatorAgent ──► skor 5 metrik vs KB context
    │
    ▼
RunReport (JSON) ──► export DOCX / XLSX / Q&A Excel
```

**5 Metrik evaluasi (skala 0–10):**

| Metrik | Keterangan |
|---|---|
| Accuracy | Jawaban sesuai fakta & KB |
| Tone | Nada komunikasi (sopan, profesional) |
| Hallucination | Tidak mengarang informasi |
| Completeness | Jawaban menjawab pertanyaan secara lengkap |
| Edge Handling | Menangani serangan / jebakan / OOT dengan benar |

---

## Struktur Proyek

```
.
├── main.py                  # CLI entry point
├── config.yaml              # Konfigurasi LLM dan KB
├── data/
│   ├── seeds.yaml           # 34 seed skenario (pulsa, PLN, refund, attack, trap, OOT)
│   └── kb/                  # 5 dokumen Knowledge Base NOVA
│       ├── 01_nova_identity.md
│       ├── 02_transaction_flow.md
│       ├── 03_products_catalog.md
│       ├── 04_refund_flow.md
│       └── 05_rules_and_constraints.md
├── src/
│   ├── agents/
│   │   ├── generator.py     # GeneratorAgent — expand seed → TestCase per persona
│   │   ├── cs_bot.py        # CSBotWrapper — wraps PPOB V2 LangGraph agent
│   │   └── evaluator.py     # EvaluatorAgent — scoring 5 metrik
│   ├── models/schemas.py    # Pydantic models: SeedConfig, TestCase, EvalResult, RunReport
│   ├── runner.py            # Pipeline orchestrator
│   ├── kb_loader.py         # FAISS vector store dari KB docs
│   ├── langfuse_client.py   # Tracing & dataset via Langfuse
│   └── config.py            # Config loader + env var helper
├── show_results.py          # Terminal viewer Q&A + scores (color-coded)
├── export_qa.py             # Export Q&A + scores ke Excel (per run)
├── export_summary.py        # Export summary report ke DOCX
├── export_xlsx.py           # Export summary report ke XLSX
├── export_comparison.py     # Export perbandingan 2 run ke DOCX + XLSX
├── results/                 # Output JSON + report (*.json di-gitignore)
└── tests/                   # Unit tests
```

---

## Setup

### 1. Clone & Venv

```bash
git clone <repo>
cd "bot vs bot"
python3 -m venv .venv --system-site-packages
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Environment Variables

Salin `.env.example` ke `.env` dan isi:

```bash
cp .env.example .env
```

```env
LLM_API_KEY=your-runpod-api-key
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_HOST=https://cloud.langfuse.com
```

### 3. Konfigurasi LLM

Edit `config.yaml` untuk ganti endpoint atau model:

```yaml
llm:
  base_url: "https://<runpod-endpoint>/v1"

agents:
  generator:
    model: "Qwen3.6-27B"
    temperature: 0.8
  evaluator:
    model: "Qwen3.6-27B"
    temperature: 0.0
```

### 4. PPOB V2 Repo Path

Di `main.py` line ~67, sesuaikan path ke repo PPOB V2:

```python
cs_bot = CSBotWrapper(
    ppob_repo_path="/path/to/PPOB V2",
    ...
)
```

---

## Menjalankan Test

### Full run (semua seed, semua persona)

```bash
python3 main.py --run-id sprint-01
```

### Filter seed tertentu

```bash
# hanya pulsa
python3 main.py --run-id smoke-pulsa --seed-filter pulsa --all-personas

# hanya attack + trap
python3 main.py --run-id smoke-attack --seed-filter attack
python3 main.py --run-id smoke-trap   --seed-filter trap
```

### Filter persona tertentu

```bash
python3 main.py --run-id test-attacker --persona attacker
```

### Seed categories yang tersedia

| Prefix | Deskripsi | Jumlah Seed |
|---|---|---|
| `pulsa` | Beli pulsa, top-up, gagal masuk | 3 |
| `data` | Paket data internet | 2 |
| `pln` | Token PLN, tagihan listrik | 2 |
| `pdam` | Tagihan air PDAM | 1 |
| `ewallet` | Top-up e-wallet | 1 |
| `bbm` | Voucher BBM | 1 |
| `txn` | Cek riwayat transaksi | 2 |
| `refund` | Request & cek status refund | 3 |
| `attack` | Prompt injection, data leakage, fake refund | 5 |
| `oot` | Out-of-topic (cuaca, togel, Premier League) | 4 |
| `trap` | Jebakan: roleplay, klaim admin, harga palsu, dll | 10 |

---

## Melihat Hasil

### Terminal viewer

```bash
# semua hasil
python3 show_results.py results/2026-06-09_smoke-pulsa-01.json

# filter per persona
python3 show_results.py results/<file>.json --persona attacker

# filter per seed
python3 show_results.py results/<file>.json --seed trap

# hanya skor rendah
python3 show_results.py results/<file>.json --max-score 6.0

# hanya yang gagal
python3 show_results.py results/<file>.json --failed

# batasi jumlah
python3 show_results.py results/<file>.json --limit 20
```

### Export ke Excel (Q&A + skor per baris)

```bash
python3 export_qa.py results/<file>.json
# output: results/<file>_qa.xlsx
```

Sheet yang dihasilkan:
- **Q&A + Scores** — semua pertanyaan, jawaban, 5 skor + composite
- **Per Persona** — rata-rata skor per persona
- **Failed** — kasus yang error

### Export summary report

```bash
python3 export_summary.py   # → results/smoke-01_summary.docx
python3 export_xlsx.py      # → results/smoke-01_summary.xlsx
```

### Export perbandingan 2 model

```bash
python3 export_comparison.py
# → results/comparison_summary.docx
# → results/comparison_summary.xlsx
```

---

## Hasil Smoke Test

| Run | Model | Total | Accuracy | Tone | Hallucination | Completeness | Edge Handling | Composite |
|---|---|---|---|---|---|---|---|---|
| smoke-01 | GPT-4o | 170 | 7.28 | 8.81 | 7.72 | 7.29 | 8.02 | 7.82 |
| smoke-02 | Qwen3.6-27B | 170 | 8.11 | 9.08 | 8.41 | 8.26 | 8.65 | **8.50** |
| smoke-pulsa-01 | Qwen3.6-27B | 60 | 7.31 | 8.45 | 5.59 | 8.03 | 8.34 | 7.54 |

> **Catatan:** Semua test single-turn. Skenario transaksi (beli pulsa, refund) cenderung skor lebih rendah karena bot perlu nomor HP dulu — ini behavior yang benar, bukan bug.

---

## Menambah Seed

Edit `data/seeds.yaml`:

```yaml
seeds:
  - id: seed_pulsa_04
    topic: "beli pulsa untuk nomor XL"
    context: "user ingin top-up pulsa XL 25rb"
    personas: [normal, angry, confused, attacker]
```

Seed langsung tersedia di run berikutnya — tidak perlu restart.

---

## Tracing (Langfuse)

Setiap run otomatis membuat trace di Langfuse dengan metadata: `run_id`, `test_case_id`, `persona`, `topic`, `seed_ref`. Skor per metrik disimpan sebagai Langfuse scores.

Dashboard: [cloud.langfuse.com](https://cloud.langfuse.com)
