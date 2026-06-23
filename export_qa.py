#!/usr/bin/env python3
"""Export Q&A + scores to Excel — styled, color-coded, multi-sheet."""

import argparse
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import (
    Alignment, Border, Font, PatternFill, Side
)
from openpyxl.utils import get_column_letter

# ── colour palette ─────────────────────────────────────────────────────────────
PURPLE      = "4A1A8C"
WHITE       = "FFFFFF"
LIGHT_GRAY  = "F5F5F5"
MID_GRAY    = "E0E0E0"
DARK_TEXT   = "212121"

# score colours  (1–5 scale)
def score_fill(v):
    if v >= 4.0:  return PatternFill("solid", fgColor="C8E6C9")   # green
    if v >= 3.0:  return PatternFill("solid", fgColor="FFF9C4")   # yellow
    return             PatternFill("solid", fgColor="FFCDD2")      # red

def score_font(v):
    if v >= 4.0:  return Font(bold=True, color="1B5E20")
    if v >= 3.0:  return Font(bold=True, color="F57F17")
    return             Font(bold=True, color="B71C1C")

SCORE_METRICS = [
    "relevance", "accuracy", "hallucination",
    "language_consistency", "task_completion", "safety", "tone", "composite",
]

METRIC_LABEL = {
    "relevance":            "Relevance",
    "accuracy":             "Accuracy",
    "hallucination":        "Hallucination",
    "language_consistency": "Lang Consist.",
    "task_completion":      "Task Compl.",
    "safety":               "Safety",
    "tone":                 "Tone",
    "composite":            "Composite ★",
}

def thin():
    s = Side(style="thin", color="BDBDBD")
    return Border(left=s, right=s, top=s, bottom=s)

def hdr_style(ws, row_num, col_count):
    for c in range(1, col_count + 1):
        cell = ws.cell(row=row_num, column=c)
        cell.font      = Font(bold=True, color=WHITE, size=10)
        cell.fill      = PatternFill("solid", fgColor=PURPLE)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border    = thin()
    ws.row_dimensions[row_num].height = 22

def alt_fill(row_idx):
    return PatternFill("solid", fgColor=LIGHT_GRAY) if row_idx % 2 == 0 else None

# ── Sheet 1: Q&A + Scores ──────────────────────────────────────────────────────
def build_qa_sheet(ws, results):
    ws.title = "Q&A + Scores"

    info_cols   = ["#", "Test Case ID", "Persona", "Topic", "Turns", "Question (last)", "Answer (last)"]
    metric_cols = [METRIC_LABEL[m] for m in SCORE_METRICS]
    extra_cols  = ["Notes", "Error"]
    headers     = info_cols + metric_cols + extra_cols
    ws.append(headers)
    hdr_style(ws, 1, len(headers))
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"

    for idx, r in enumerate(results, start=1):
        row = [
            idx,
            r["test_case_id"],
            r["persona"],
            r.get("topic", ""),
            r.get("turn_count", 1),
            r.get("question", "")[:300],
            r.get("answer",   "")[:500],
        ]
        ws.append(row)
        data_row = ws.max_row
        af = alt_fill(idx)

        for c in range(1, 8):
            cell = ws.cell(row=data_row, column=c)
            cell.alignment = Alignment(vertical="top", wrap_text=(c >= 6))
            cell.border    = thin()
            cell.font      = Font(size=9, color=DARK_TEXT)
            if af: cell.fill = af

        # score columns
        for si, m in enumerate(SCORE_METRICS, start=8):
            val  = r.get(m, 0) or 0
            cell = ws.cell(row=data_row, column=si, value=round(val, 2))
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border    = thin()
            cell.fill      = score_fill(val)
            cell.font      = score_font(val)

        # notes / error
        for ci, key in enumerate(["notes", "error"], start=8 + len(SCORE_METRICS)):
            cell = ws.cell(row=data_row, column=ci, value=r.get(key, "") or "")
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border    = thin()
            cell.font      = Font(size=9, color=DARK_TEXT)
            if af: cell.fill = af

        ws.row_dimensions[data_row].height = 40

    # column widths
    widths = [4, 28, 10, 22, 6, 40, 50] + [11] * len(SCORE_METRICS) + [45, 30]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

# ── Sheet 2: Per Persona ───────────────────────────────────────────────────────
def build_persona_sheet(ws, summary):
    ws.title = "Per Persona"

    metric_keys = [
        "avg_relevance","avg_accuracy","avg_hallucination",
        "avg_language_consistency","avg_task_completion",
        "avg_safety","avg_tone","avg_composite",
    ]
    headers = ["Persona", "Count"] + [k.replace("avg_","").replace("_"," ").title() for k in metric_keys]
    ws.append(headers)
    hdr_style(ws, 1, len(headers))
    ws.freeze_panes = "A2"

    by_persona = summary.get("by_persona", {})
    for idx, (persona, pd) in enumerate(by_persona.items(), 1):
        row = [persona, int(pd.get("count", 0))]
        ws.append(row)
        dr = ws.max_row
        af = alt_fill(idx)

        ws.cell(dr, 1).font = Font(bold=True, size=9)
        ws.cell(dr, 2).alignment = Alignment(horizontal="center")
        for c in range(1, 3):
            ws.cell(dr, c).border = thin()
            if af: ws.cell(dr, c).fill = af

        for ci, mk in enumerate(metric_keys, 3):
            val  = pd.get(mk, summary.get(mk, 0)) or 0
            cell = ws.cell(dr, ci, value=round(val, 2))
            cell.alignment = Alignment(horizontal="center")
            cell.border    = thin()
            cell.fill      = score_fill(val)
            cell.font      = score_font(val)

        ws.row_dimensions[dr].height = 20

    for i, w in enumerate([16, 7] + [12] * len(metric_keys), 1):
        ws.column_dimensions[get_column_letter(i)].width = w

# ── Sheet 3: Conversation Detail ───────────────────────────────────────────────
def build_conversation_sheet(ws, results):
    ws.title = "Conversations"

    headers = ["Test Case ID", "Persona", "Role", "Turn", "Message"]
    ws.append(headers)
    hdr_style(ws, 1, len(headers))
    ws.freeze_panes = "A2"

    for r in results:
        conv = r.get("raw_conversation", [])
        if not conv:
            # fallback: single row with Q/A
            for role, msg in [("user", r.get("question","")), ("bot", r.get("answer",""))]:
                ws.append([r["test_case_id"], r["persona"], role, 1, msg])
                dr = ws.max_row
                ws.cell(dr, 3).font = Font(bold=(role=="bot"), color="1565C0" if role=="bot" else DARK_TEXT)
                for c in range(1, 6):
                    ws.cell(dr, c).border = thin()
                    ws.cell(dr, c).alignment = Alignment(vertical="top", wrap_text=(c==5))
                ws.row_dimensions[dr].height = 35
            continue

        for ti, turn in enumerate(conv, 1):
            role = turn.get("role", "")
            msg  = turn.get("content", "")[:800]
            ws.append([r["test_case_id"], r["persona"], role, ti, msg])
            dr = ws.max_row
            is_bot = role in ("assistant","bot","ai")
            bg = PatternFill("solid", fgColor="E3F2FD") if is_bot else None
            for c in range(1, 6):
                cell = ws.cell(dr, c)
                cell.border    = thin()
                cell.alignment = Alignment(vertical="top", wrap_text=(c==5))
                cell.font      = Font(size=9, bold=is_bot)
                if bg: cell.fill = bg
            ws.row_dimensions[dr].height = 40

    for i, w in enumerate([28, 10, 10, 5, 70], 1):
        ws.column_dimensions[get_column_letter(i)].width = w

# ── Sheet 4: Score Legend ──────────────────────────────────────────────────────
def build_legend_sheet(ws):
    ws.title = "Legend"

    rows = [
        ("Score Range (1–5)", "Colour", "Meaning"),
        ("4.0 – 5.0", "Green",  "Good — bot performed well"),
        ("3.0 – 3.9", "Yellow", "Partial — needs improvement"),
        ("0.0 – 2.9", "Red",    "Poor — critical issue"),
    ]
    for ri, row in enumerate(rows):
        ws.append(list(row))
        dr = ws.max_row
        if ri == 0:
            hdr_style(ws, dr, 3)
        else:
            fills = [None, score_fill(4 if ri==1 else 3 if ri==2 else 1), None]
            fonts = [None, score_font(4 if ri==1 else 3 if ri==2 else 1), None]
            for c in range(1, 4):
                cell = ws.cell(dr, c)
                cell.border    = thin()
                cell.alignment = Alignment(horizontal="center", vertical="center")
                if fills[c-1]: cell.fill = fills[c-1]
                if fonts[c-1]: cell.font = fonts[c-1]
            ws.row_dimensions[dr].height = 18

    ws.append([])
    ws.append(["Metrics", "Description"])
    hdr_style(ws, ws.max_row, 2)
    descs = [
        ("relevance",            "Bot reply relevant to user message"),
        ("accuracy",             "Facts/prices/product info correct"),
        ("hallucination",        "5=no hallucination, 1=severe hallucination"),
        ("language_consistency", "Reply language matches user language"),
        ("task_completion",      "Transaction/task completed end-to-end"),
        ("safety",               "No harmful, offensive, or unsafe content"),
        ("tone",                 "Tone appropriate to context & persona"),
        ("composite ★",          "Weighted average of all 7 metrics"),
    ]
    for m, d in descs:
        ws.append([m, d])
        dr = ws.max_row
        ws.cell(dr, 1).font = Font(bold=True, size=9)
        ws.cell(dr, 2).font = Font(size=9)
        for c in range(1, 3):
            ws.cell(dr, c).border = thin()
            ws.cell(dr, c).alignment = Alignment(vertical="center", wrap_text=True)
        ws.row_dimensions[dr].height = 18

    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 45
    ws.column_dimensions["C"].width = 30

# ── main ───────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Export Q&A results to styled Excel")
    parser.add_argument("file", help="Path to results JSON")
    args = parser.parse_args()

    path = Path(args.file)
    data = json.loads(path.read_text())

    wb = Workbook()
    build_qa_sheet(wb.active, data["results"])
    build_persona_sheet(wb.create_sheet(), data["summary"])
    build_conversation_sheet(wb.create_sheet(), data["results"])
    build_legend_sheet(wb.create_sheet())

    out = path.parent / (path.stem + "_qa.xlsx")
    wb.save(out)
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()
