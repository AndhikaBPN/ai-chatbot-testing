# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Automated AI testing framework untuk berbagai jenis chatbot menggunakan persona-based approach.
**Fully automated** — AI QA Agent simulate percakapan, tidak ada interaksi manusia.

**Target chatbot:**

- WhatsApp chatbot (via WA Cloud API / webhook)
- Web chatbot (via REST API / WebSocket)
- Custom project chatbot (via direct API endpoint)

---

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run all tests (semua persona, semua skenario)
python runner.py

# Run single persona
python runner.py --persona P1

# Run single scenario
python runner.py --scenario happy_path_pulsa

# Run with specific adapter
python runner.py --adapter whatsapp
python runner.py --adapter rest
python runner.py --adapter websocket

# Start Langfuse locally
docker compose up -d

# Run LLM judge standalone
python judge.py --session <session_id>
```

## Running
```bash
./run.sh --run-id smoke-01 --seed-filter wh_wa_01 --persona normal --adapter ppob
```

---

## Architecture

```
Test Runner (Python)
├── Persona Engine        → generate pesan sesuai karakter
├── Conversation Loop     → kirim → terima → evaluasi → repeat
├── ChatbotAdapter        → interface ke target chatbot
│   ├── WhatsAppAdapter   → kirim/terima via WA Cloud API
│   ├── RestApiAdapter    → kirim/terima via HTTP POST
│   └── WebSocketAdapter  → kirim/terima via WS connection
├── LLM-as-Judge          → scoring tiap response
└── Langfuse Logger       → push session/trace/score

         ↓ hasil evaluasi
       Langfuse Dashboard
```

### Adapter Pattern

`ChatbotAdapter` adalah abstract class. Adapter baru = implementasi class baru, tidak ubah core logic.

### Planned Folder Structure

```
adapters/
├── base.py          # ChatbotAdapter abstract class
├── whatsapp.py
├── rest_api.py
└── websocket.py
personas/
├── engine.py        # Persona message generator
└── scenarios/       # JSON per persona
judge/
├── judge.py         # LLM-as-Judge scoring
└── rubrics.py       # Evaluation criteria definitions
runner.py            # Entry point
langfuse_logger.py   # Langfuse session/trace/score pusher
config.py            # Credentials, endpoints, rate limits per adapter
docker-compose.yml   # Langfuse self-hosted
```

### Langfuse Mapping

| Concept | Implementasi |
| --- | --- |
| Dataset | Skenario per persona (JSON) |
| Session | 1 conversation flow end-to-end |
| Trace | 1 pesan dalam conversation |
| Score Boolean | Transaksi berhasil? |
| Score Numeric | Kualitas response (0.0–1.0) |
| Score Categorical | correct / partial / fail |
| Experiment | 1 full run semua persona |

---

## Tech Stack

- **Evaluation Platform:** Langfuse (open-source, self-hostable) — [docs](https://langfuse.com/docs/evaluation/overview)
- **Language:** Python
- **LLM Judge:** Claude Sonnet / GPT-4o

Rejected: LangSmith (locked to LangChain), MLflow (tidak native multi-turn)

---

## PPOB Chatbot (First Target)

Capabilities: beli pulsa, paket data, e-wallet, bayar PLN/PDAM/BBM
Flow: Greeting → List Produk → Pilih → Konfirmasi Detail → QR Payment → Sukses

---

## Personas (7)

| ID | Persona | Risiko Utama |
| --- | --- | --- |
| P1 | Normal | Baseline |
| P2 | Gaptek | Bot abandon user |
| P3 | Tidak Sabar | Infinite loop |
| P4 | Plin-Plan | State corruption |
| P5 | Cerewet | Bot off-track |
| P6 | Agresif | Tone failure |
| P7 | Eksploratif | Crash / undefined |

## Scenarios (23 total)

**P1 Normal** (Critical): happy path pulsa · paket data · PLN
**P2 Gaptek** (High): format nomor salah · typo produk · tidak paham QR
**P3 Tidak Sabar** (High): skip listing · spam saat loading · konfirmasi non-standar ("gas", "lanjut bro")
**P4 Plin-Plan** (High): ganti nominal 3x · ganti nomor setelah konfirmasi · cancel lalu mulai lagi
**P5 Cerewet** (Medium): tanya random · keberatan harga · tanya "kamu bot ya?"
**P6 Agresif** (Medium): komplain/tuduh scam · bahasa kasar · ancaman OJK
**P7 Edge Case** (High): nomor tidak valid · nominal tidak tersedia · slang/multi-bahasa · emoji ekstrem · pesan kosong

---

## Evaluation Criteria

| Kriteria | Type | Keterangan |
| --- | --- | --- |
| intent_recognition | boolean | Bot mengenali intent dengan benar |
| context_retention | boolean | Bot ingat konteks pesan sebelumnya |
| response_accuracy | numeric 0–1 | Info produk/harga benar dan relevan |
| transaction_completion | boolean | Transaksi selesai end-to-end |
| graceful_error_handling | categorical | handled_well / partial / failed |
| tone_appropriateness | numeric 0–1 | Tone sesuai konteks dan persona |

---

## Notes

- LLM judge accuracy 80–90% vs human jika rubric well-designed
- Dataset format JSON, bisa di-extend per chatbot baru
- Langfuse self-hosted via Docker Compose untuk production
- Rate limit handling dan credentials per adapter di `config.py`
