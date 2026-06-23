#!/usr/bin/env python3
"""
Export smoke test comparison report to styled Excel.
Accepts one or more results JSON files, produces single 'Hasil Smoke Test' workbook.

Usage:
    python export_smoke_report.py results/*.json
    python export_smoke_report.py results/r1.json results/r2.json -o reports/q2.xlsx
"""

import argparse
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# ── palette ────────────────────────────────────────────────────────────────────
PURPLE_DARK  = "4A1A8C"
PURPLE_LIGHT = "EDE7F6"
WHITE        = "FFFFFF"
LIGHT_GRAY   = "F5F5F5"
MID_GRAY     = "9E9E9E"

def thin():
    s = Side(style="thin", color="BDBDBD")
    return Border(left=s, right=s, top=s, bottom=s)

def score_fill(v10):
    if v10 >= 8.0: return PatternFill("solid", fgColor="C8E6C9")
    if v10 >= 6.0: return PatternFill("solid", fgColor="FFF9C4")
    return              PatternFill("solid", fgColor="FFCDD2")

def score_font(v10, bold=True, size=10):
    if v10 >= 8.0: return Font(bold=bold, size=size, color="1B5E20")
    if v10 >= 6.0: return Font(bold=bold, size=size, color="E65100")
    return              Font(bold=bold, size=size, color="C62828")

def to10(v): return round((v / 5.0) * 10, 2)

# columns: display label → summary key
SCORE_COLS = [
    ("Acc",       "avg_accuracy"),
    ("Tone",      "avg_tone"),
    ("Hall ↓",    "avg_hallucination"),
    ("Lang",      "avg_language_consistency"),
    ("Compl",     "avg_task_completion"),
    ("Safety",    "avg_safety"),
    ("Composite", "avg_composite"),
]

def load_run(path: Path) -> dict:
    data = json.loads(path.read_text())
    s    = data["summary"]

    model = data.get("model", "Qwen3.6-27B")
    if model == "Qwen3.6-27B" and data.get("results"):
        model = data["results"][0].get("metadata", {}).get("model", model)

    failed    = s.get("failed", 0) + s.get("error", 0)
    total_str = f"{s['total']} ({failed} failed)"
    passed_pct = round(s.get("passed", 0) / max(s["total"], 1) * 100)

    scores = {col: to10(s.get(key, 0.0) or 0.0) for col, key in SCORE_COLS}
    return {
        "run_id":     data["run_id"],
        "model":      model,
        "adapter":    data.get("adapter", "-"),
        "timestamp":  data.get("timestamp", ""),
        "total":      total_str,
        "passed_pct": passed_pct,
        "total_raw":  s["total"],
        "scores":     scores,
    }

# ── Sheet 1: Comparison Table ──────────────────────────────────────────────────
def build_comparison(ws, runs):
    ws.title = "Hasil Smoke Test"

    # ── title ──────────────────────────────────────────────────────────────────
    n_cols = 4 + len(SCORE_COLS)
    ws.merge_cells(f"A1:{get_column_letter(n_cols)}1")
    c = ws["A1"]
    c.value     = "Hasil Smoke Test — PPOB Chatbot Evaluation"
    c.font      = Font(name="Calibri", bold=True, size=16, color=PURPLE_DARK)
    c.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 32

    ws.append([])

    # ── legend bar ─────────────────────────────────────────────────────────────
    ws.append(["Score legend (0–10):"])
    ws.cell(ws.max_row, 1).font = Font(bold=True, size=8, color=MID_GRAY)

    legend = [("≥ 8.0  Good", "C8E6C9", "1B5E20"), ("6.0–7.9  Fair", "FFF9C4", "E65100"), ("< 6.0  Poor", "FFCDD2", "C62828")]
    col = 2
    for label, bg, fg in legend:
        c = ws.cell(ws.max_row, col, value=label)
        c.fill      = PatternFill("solid", fgColor=bg)
        c.font      = Font(bold=True, size=8, color=fg)
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border    = thin()
        col += 1
    ws.row_dimensions[ws.max_row].height = 16

    ws.append([])

    # ── header row ─────────────────────────────────────────────────────────────
    header_labels = ["Run ID", "Model", "Adapter", "Total (failed)"] + [c for c, _ in SCORE_COLS]
    ws.append(header_labels)
    hdr_row = ws.max_row
    for ci in range(1, len(header_labels) + 1):
        cell = ws.cell(hdr_row, ci)
        cell.font      = Font(bold=True, color=WHITE, size=10, name="Calibri")
        cell.fill      = PatternFill("solid", fgColor=PURPLE_DARK)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border    = thin()
    ws.row_dimensions[hdr_row].height = 24

    # ── data rows ──────────────────────────────────────────────────────────────
    for idx, run in enumerate(runs):
        row_data = [run["run_id"], run["model"], run["adapter"], run["total"]]
        ws.append(row_data)
        dr = ws.max_row
        bg = LIGHT_GRAY if idx % 2 == 0 else WHITE

        for ci in range(1, 5):
            cell = ws.cell(dr, ci)
            cell.font      = Font(size=9, name="Calibri")
            cell.fill      = PatternFill("solid", fgColor=bg)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border    = thin()

        for si, (col_label, _) in enumerate(SCORE_COLS, start=5):
            val  = run["scores"].get(col_label, 0.0)
            cell = ws.cell(dr, si, value=val)
            cell.fill      = score_fill(val)
            cell.font      = score_font(val)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border    = thin()

        ws.row_dimensions[dr].height = 28

    # ── column widths ──────────────────────────────────────────────────────────
    widths = [16, 16, 10, 14] + [10] * len(SCORE_COLS)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    ws.freeze_panes = f"A{hdr_row + 1}"

# ── Sheet 2: Run Details ───────────────────────────────────────────────────────
def build_details(ws, runs):
    ws.title = "Run Details"

    headers = ["Run ID", "Model", "Adapter", "Timestamp", "Total", "Passed %"] + [c for c, _ in SCORE_COLS]
    ws.append(headers)
    hdr_row = ws.max_row
    for ci in range(1, len(headers) + 1):
        c = ws.cell(hdr_row, ci)
        c.font      = Font(bold=True, color=WHITE, size=9)
        c.fill      = PatternFill("solid", fgColor=PURPLE_DARK)
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border    = thin()
    ws.row_dimensions[hdr_row].height = 20
    ws.freeze_panes = f"A{hdr_row + 1}"

    for idx, run in enumerate(runs):
        row = [
            run["run_id"], run["model"], run["adapter"],
            run["timestamp"], run["total_raw"],
            f"{run['passed_pct']}%",
        ] + [run["scores"].get(col, 0.0) for col, _ in SCORE_COLS]
        ws.append(row)
        dr = ws.max_row
        bg = LIGHT_GRAY if idx % 2 == 0 else WHITE

        for ci in range(1, 7):
            c = ws.cell(dr, ci)
            c.font      = Font(size=9)
            c.fill      = PatternFill("solid", fgColor=bg)
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.border    = thin()

        for si, (col_label, _) in enumerate(SCORE_COLS, start=7):
            val  = run["scores"].get(col_label, 0.0)
            cell = ws.cell(dr, si, value=val)
            cell.fill      = score_fill(val)
            cell.font      = score_font(val, size=9)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border    = thin()

        ws.row_dimensions[dr].height = 20

    widths = [16, 16, 10, 20, 8, 8] + [10] * len(SCORE_COLS)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

# ── Sheet 3: Score Trend ───────────────────────────────────────────────────────
def build_trend(ws, runs):
    ws.title = "Score Trend"

    if len(runs) < 2:
        ws.cell(1, 1).value = "Need ≥ 2 runs for trend analysis."
        return

    all_cols = [c for c, _ in SCORE_COLS]
    headers  = ["Metric"] + [r["run_id"] for r in runs] + ["Trend"]
    ws.append(headers)
    hdr_row = ws.max_row
    for ci in range(1, len(headers) + 1):
        c = ws.cell(hdr_row, ci)
        c.font      = Font(bold=True, color=WHITE, size=9)
        c.fill      = PatternFill("solid", fgColor=PURPLE_DARK)
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border    = thin()
    ws.row_dimensions[hdr_row].height = 20

    for mi, col_label in enumerate(all_cols):
        ws.append([col_label])
        dr = ws.max_row
        bg = LIGHT_GRAY if mi % 2 == 0 else WHITE

        vals = []
        for ri, run in enumerate(runs, start=2):
            val  = run["scores"].get(col_label, 0.0)
            vals.append(val)
            cell = ws.cell(dr, ri, value=val)
            cell.fill      = score_fill(val)
            cell.font      = score_font(val, size=9)
            cell.alignment = Alignment(horizontal="center")
            cell.border    = thin()

        # trend arrow
        trend = "→"
        if len(vals) >= 2:
            diff = vals[-1] - vals[0]
            trend = "↑ " + f"+{diff:.1f}" if diff > 0.2 else ("↓ " + f"{diff:.1f}" if diff < -0.2 else "→ stable")
        trend_cell = ws.cell(dr, len(runs) + 2, value=trend)
        trend_cell.font      = Font(bold=True, size=9, color="1B5E20" if "↑" in trend else "C62828" if "↓" in trend else MID_GRAY)
        trend_cell.alignment = Alignment(horizontal="center")
        trend_cell.border    = thin()

        ws.cell(dr, 1).font      = Font(bold=True, size=9)
        ws.cell(dr, 1).fill      = PatternFill("solid", fgColor=bg)
        ws.cell(dr, 1).alignment = Alignment(vertical="center")
        ws.cell(dr, 1).border    = thin()
        ws.row_dimensions[dr].height = 20

    widths = [14] + [12] * len(runs) + [14]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

# ── main ───────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Smoke test comparison report")
    parser.add_argument("files", nargs="+", help="Results JSON files")
    parser.add_argument("-o", "--output", help="Output xlsx (default: results/smoke_report.xlsx)")
    args = parser.parse_args()

    runs = []
    for f in args.files:
        p = Path(f)
        if not p.exists():
            print(f"[SKIP] {f} not found")
            continue
        try:
            runs.append(load_run(p))
        except Exception as e:
            print(f"[ERROR] {f}: {e}")

    if not runs:
        print("No valid result files.")
        return

    wb = Workbook()
    build_comparison(wb.active, runs)
    build_details(wb.create_sheet(), runs)
    build_trend(wb.create_sheet(), runs)

    out = Path(args.output) if args.output else Path("results/smoke_report.xlsx")
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()
