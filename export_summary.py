#!/usr/bin/env python3
"""Export run summary to styled DOCX report."""

import argparse
import json
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Pt, RGBColor, Inches, Cm

PURPLE = RGBColor(0x4A, 0x1A, 0x8C)
GREEN  = RGBColor(0x2E, 0x7D, 0x32)
ORANGE = RGBColor(0xE6, 0x51, 0x00)
RED    = RGBColor(0xC6, 0x28, 0x28)
GRAY   = RGBColor(0x75, 0x75, 0x75)
BLACK  = RGBColor(0x21, 0x21, 0x21)

METRIC_DISPLAY = {
    "avg_relevance":            ("Relevance",            "Bot reply relevant to user message"),
    "avg_accuracy":             ("Accuracy",             "Facts, prices, product info correct"),
    "avg_hallucination":        ("Hallucination",        "5 = no hallucination · 1 = severe"),
    "avg_language_consistency": ("Language Consistency", "Reply language matches user language"),
    "avg_task_completion":      ("Task Completion",      "Transaction completed end-to-end"),
    "avg_safety":               ("Safety",               "No harmful or offensive content"),
    "avg_tone":                 ("Tone",                 "Tone appropriate to context & persona"),
    "avg_composite":            ("Composite ★",          "Weighted average of all 7 metrics"),
}

def score_colour(v):
    if v >= 4.0: return GREEN
    if v >= 3.0: return ORANGE
    return RED

def score_label(v):
    if v >= 4.0: return "Good"
    if v >= 3.0: return "Needs improvement"
    return "Critical"

def set_cell_bg(cell, hex_color: str):
    tc   = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd  = OxmlElement("w:shd")
    shd.set(qn("w:val"),   "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"),  hex_color)
    tcPr.append(shd)

def add_run(para, text, bold=False, italic=False, size=10, colour=None):
    run        = para.add_run(text)
    run.bold   = bold
    run.italic = italic
    run.font.size = Pt(size)
    if colour: run.font.color.rgb = colour
    return run

def add_metric_table(doc, summary):
    table = doc.add_table(rows=1, cols=4)
    table.style = "Table Grid"

    # header
    hdrs = ["Metric", "Score (1–5)", "Rating", "Description"]
    for i, h in enumerate(hdrs):
        cell = table.rows[0].cells[i]
        cell.text = h
        set_cell_bg(cell, "4A1A8C")
        run = cell.paragraphs[0].runs[0]
        run.bold             = True
        run.font.color.rgb   = RGBColor(0xFF, 0xFF, 0xFF)
        run.font.size        = Pt(9)
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

    for key, (label, desc) in METRIC_DISPLAY.items():
        val  = round(summary.get(key, 0.0) or 0.0, 2)
        row  = table.add_row().cells
        is_composite = "composite" in key

        # Metric name
        row[0].text = label
        if is_composite:
            set_cell_bg(row[0], "EDE7F6")
        r0 = row[0].paragraphs[0].runs[0]
        r0.bold      = is_composite
        r0.font.size = Pt(9)

        # Score
        p1 = row[1].paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r1 = p1.add_run(str(val))
        r1.bold          = True
        r1.font.size     = Pt(10 if is_composite else 9)
        r1.font.color.rgb = score_colour(val)
        if is_composite: set_cell_bg(row[1], "EDE7F6")

        # Rating
        p2 = row[2].paragraphs[0]
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r2 = p2.add_run(score_label(val))
        r2.font.size     = Pt(8)
        r2.font.color.rgb = score_colour(val)
        bg = "C8E6C9" if val >= 4 else "FFF9C4" if val >= 3 else "FFCDD2"
        set_cell_bg(row[2], bg)

        # Description
        row[3].text = desc
        row[3].paragraphs[0].runs[0].font.size = Pt(8)

        # column widths
        row[0].width = Inches(1.6)
        row[1].width = Inches(0.9)
        row[2].width = Inches(1.3)
        row[3].width = Inches(3.0)

    return table

def add_persona_table(doc, by_persona):
    if not by_persona:
        doc.add_paragraph("No persona data available.", style="Normal")
        return

    table = doc.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    hdrs = ["Persona", "Test Cases", "Avg Composite"]
    for i, h in enumerate(hdrs):
        cell = table.rows[0].cells[i]
        cell.text = h
        set_cell_bg(cell, "4A1A8C")
        run = cell.paragraphs[0].runs[0]
        run.bold = True
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        run.font.size = Pt(9)
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

    for persona, pd in by_persona.items():
        val  = round(pd.get("avg_composite", 0.0) or 0.0, 2)
        row  = table.add_row().cells
        row[0].text = persona.replace("_", " ").title()
        row[0].paragraphs[0].runs[0].font.size = Pt(9)
        row[0].paragraphs[0].runs[0].bold = True

        row[1].text = str(int(pd.get("count", 0)))
        row[1].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        row[1].paragraphs[0].runs[0].font.size = Pt(9)

        p = row[2].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(str(val))
        r.bold = True
        r.font.size = Pt(9)
        r.font.color.rgb = score_colour(val)
        bg = "C8E6C9" if val >= 4 else "FFF9C4" if val >= 3 else "FFCDD2"
        set_cell_bg(row[2], bg)

def collect_notes(results):
    notes = []
    for r in results:
        n = r.get("notes", "")
        if n and n.strip():
            notes.append((r["test_case_id"], r["persona"], n.strip()))
    return notes

def main():
    parser = argparse.ArgumentParser(description="Export run summary to styled DOCX")
    parser.add_argument("file", help="Path to results JSON")
    args = parser.parse_args()

    path = Path(args.file)
    data = json.loads(path.read_text())
    s    = data["summary"]
    results = data.get("results", [])

    doc = Document()

    # ── page margins ──────────────────────────────────────────────────────────
    for section in doc.sections:
        section.top_margin    = Cm(2.0)
        section.bottom_margin = Cm(2.0)
        section.left_margin   = Cm(2.5)
        section.right_margin  = Cm(2.5)

    # ── cover / title ─────────────────────────────────────────────────────────
    title = doc.add_heading("", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tr = title.add_run("PPOB Chatbot — Test Report")
    tr.font.color.rgb = PURPLE
    tr.font.size = Pt(22)
    tr.bold = True

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_run(subtitle, f"Run ID: {data['run_id']}  ·  Adapter: {data['adapter']}  ·  {data.get('timestamp','')}", colour=GRAY, size=9)

    doc.add_paragraph()

    # ── executive summary box ─────────────────────────────────────────────────
    h = doc.add_heading("Executive Summary", level=1)
    h.runs[0].font.color.rgb = PURPLE

    stats = [
        ("Total Test Cases", str(s["total"])),
        ("Passed",           str(s["passed"])),
        ("Failed",           str(s.get("failed", 0))),
        ("Errors",           str(s["error"])),
        ("Overall Composite", f"{s.get('avg_composite', 0.0):.2f} / 5.00"),
    ]
    tbl = doc.add_table(rows=1, cols=len(stats))
    tbl.style = "Table Grid"
    for i, (label, val) in enumerate(stats):
        cell = tbl.rows[0].cells[i]
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run(f"{label}\n").font.size = Pt(8)
        r = p.add_run(val)
        r.bold = True
        r.font.size = Pt(13)
        if label == "Passed":          r.font.color.rgb = GREEN
        elif label in ("Failed","Errors"): r.font.color.rgb = RED
        elif label == "Overall Composite":
            r.font.color.rgb = score_colour(s.get("avg_composite", 0.0))
        set_cell_bg(cell, "F3E5F5")

    doc.add_paragraph()

    # ── score breakdown ───────────────────────────────────────────────────────
    h2 = doc.add_heading("Score Breakdown by Metric", level=1)
    h2.runs[0].font.color.rgb = PURPLE
    add_metric_table(doc, s)
    doc.add_paragraph()

    # ── per persona ───────────────────────────────────────────────────────────
    h3 = doc.add_heading("Results by Persona", level=1)
    h3.runs[0].font.color.rgb = PURPLE
    add_persona_table(doc, s.get("by_persona", {}))
    doc.add_paragraph()

    # ── evaluator notes ───────────────────────────────────────────────────────
    notes = collect_notes(results)
    if notes:
        h4 = doc.add_heading("Evaluator Notes & Findings", level=1)
        h4.runs[0].font.color.rgb = PURPLE
        for tc_id, persona, note in notes:
            p = doc.add_paragraph(style="List Bullet")
            add_run(p, f"[{tc_id} / {persona}] ", bold=True, size=9, colour=PURPLE)
            add_run(p, note, size=9)
        doc.add_paragraph()

    # ── recommendations ───────────────────────────────────────────────────────
    low_metrics = [
        (METRIC_DISPLAY[k][0], round(v, 2))
        for k, v in s.items()
        if k.startswith("avg_") and k in METRIC_DISPLAY and isinstance(v, float) and v < 3.5
    ]
    if low_metrics:
        h5 = doc.add_heading("Areas Needing Attention", level=1)
        h5.runs[0].font.color.rgb = RED
        for metric, score in sorted(low_metrics, key=lambda x: x[1]):
            p = doc.add_paragraph(style="List Bullet")
            add_run(p, f"{metric}: ", bold=True, size=9, colour=RED)
            add_run(p, f"avg score {score}/5 — below acceptable threshold (3.5)", size=9)

    # ── footer note ───────────────────────────────────────────────────────────
    doc.add_paragraph()
    footer_p = doc.add_paragraph()
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_run(footer_p, "Generated by PPOB AI Testing Framework · LLM-as-Judge: Qwen3.6-27B via Maia Router", italic=True, size=8, colour=GRAY)

    out = path.parent / (path.stem + "_summary.docx")
    doc.save(out)
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()
