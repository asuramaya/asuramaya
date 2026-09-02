#!/usr/bin/env python3
"""Regenerate application-answers.docx from application-questions.json.

Same source and reasoning as render_application_answers_pdf.py — this one
just emits DOCX for parity with the resume/cover-letter pair, so all three
documents on resume.html offer the same PDF/.docx/Print set.

Needs `python-docx` — see scripts/.venv (same venv render_resume_docx.py
and render_cover_letter_docx.py use, gitignored, set up per
CONTRIBUTING.md).
"""
import json
import sys
from pathlib import Path

from docx import Document
from docx.shared import Pt

REPO_ROOT = Path(__file__).resolve().parent.parent
ANSWERS_JSON = REPO_ROOT / "public" / "application-questions.json"
ANSWERS_DOCX = REPO_ROOT / "public" / "application-answers.docx"

NAME = "Hector Chavez"
SUBTITLE = "Application Answers — real answers written for real applications"

BODY_FONT = "Calibri"
BODY_SIZE = Pt(10.5)


def load_companies():
    if not ANSWERS_JSON.exists():
        sys.exit(f"{ANSWERS_JSON} not found.")
    data = json.loads(ANSWERS_JSON.read_text())
    if not data:
        sys.exit(f"{ANSWERS_JSON} is empty — nothing to render.")
    return data


def build(doc, companies):
    style = doc.styles["Normal"]
    style.font.name = BODY_FONT
    style.font.size = BODY_SIZE
    style.paragraph_format.space_after = Pt(8)
    style.paragraph_format.line_spacing = 1.15

    for section in doc.sections:
        section.top_margin = Pt(54)
        section.bottom_margin = Pt(54)
        section.left_margin = Pt(54)
        section.right_margin = Pt(54)

    name = doc.add_paragraph()
    run = name.add_run(NAME)
    run.bold = True
    run.font.size = Pt(16)
    name.paragraph_format.space_after = Pt(2)

    subtitle = doc.add_paragraph(SUBTITLE)
    subtitle.runs[0].font.size = Pt(9.5)
    subtitle.paragraph_format.space_after = Pt(20)

    for company, entry in companies.items():
        heading = doc.add_paragraph()
        run = heading.add_run(company)
        run.bold = True
        run.font.size = Pt(13)
        website = entry.get("website", "")
        if website:
            site_run = heading.add_run("  " + website)
            site_run.font.size = Pt(9.5)
        heading.paragraph_format.space_before = Pt(16)
        heading.paragraph_format.space_after = Pt(8)

        for question, answer in entry.get("questions", {}).items():
            q = doc.add_paragraph()
            q_run = q.add_run(question)
            q_run.bold = True
            q.paragraph_format.space_after = Pt(4)

            for p in answer.split("\n\n"):
                p = p.strip()
                if p:
                    doc.add_paragraph(p)


def main():
    companies = load_companies()
    doc = Document()
    build(doc, companies)
    doc.save(ANSWERS_DOCX)
    size_kb = ANSWERS_DOCX.stat().st_size / 1024
    print(f"wrote {ANSWERS_DOCX} ({size_kb:.0f} KB)")


if __name__ == "__main__":
    main()
