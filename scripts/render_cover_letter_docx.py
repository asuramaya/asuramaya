#!/usr/bin/env python3
"""Regenerate cover-letter-forward-deployed-engineer.docx from the
.md file's own body paragraphs.

Same source of truth and parsing as render_cover_letter_pdf.py (see that
script's docstring); this one just emits DOCX instead of PDF, same
reasoning as resume.docx existing alongside resume.pdf: some older ATS
installs parse DOCX more reliably than any PDF.

Needs `python-docx` — see scripts/.venv (same venv render_resume_docx.py
uses, gitignored, set up per CONTRIBUTING.md).
"""
import re
import sys
from pathlib import Path

from docx import Document
from docx.shared import Pt

REPO_ROOT = Path(__file__).resolve().parent.parent
# Optional argv[1]: path to a different letter's .md, so a role-specific
# letter (e.g. applications/<role>/cover-letter.md, kept out of public/ and
# therefore never deployed) renders through this same machinery instead of
# spawning another near-identical script. Output lands beside its source.
if len(sys.argv) > 1:
    LETTER_MD = Path(sys.argv[1]).resolve()
    LETTER_DOCX = LETTER_MD.with_suffix(".docx")
else:
    LETTER_MD = REPO_ROOT / "public" / "cover-letter-forward-deployed-engineer.md"
    LETTER_DOCX = REPO_ROOT / "public" / "cover-letter-forward-deployed-engineer.docx"

NAME = "Hector Chavez"
CONTACT_LINE = "hector@asuramaya.com · github.com/asuramaya · linkedin.com/in/hector-chavez-291765237"
SALUTATION = "Dear Hiring Team,"

BODY_FONT = "Calibri"
BODY_SIZE = Pt(11)


def extract_paragraphs():
    text = LETTER_MD.read_text()
    m = re.search(r"^Dear .+?,\s*\n\n(.*?)\n\nSincerely,", text, re.S | re.M)
    if not m:
        sys.exit(f"Couldn't find the letter body (Dear ... / Sincerely,) in {LETTER_MD}")
    block = m.group(1)
    paragraphs = [re.sub(r"\s+", " ", p).strip() for p in block.split("\n\n")]
    paragraphs = [p for p in paragraphs if p]
    if not paragraphs:
        sys.exit(f"Parsed zero body paragraphs out of {LETTER_MD} — check its structure.")
    return paragraphs


def build(doc, paragraphs):
    style = doc.styles["Normal"]
    style.font.name = BODY_FONT
    style.font.size = BODY_SIZE
    style.paragraph_format.space_after = Pt(10)
    style.paragraph_format.line_spacing = 1.15

    for section in doc.sections:
        section.top_margin = Pt(54)
        section.bottom_margin = Pt(54)
        section.left_margin = Pt(54)
        section.right_margin = Pt(54)

    name = doc.add_paragraph()
    run = name.add_run(NAME)
    run.bold = True
    run.font.size = Pt(17)
    name.paragraph_format.space_after = Pt(4)

    contact = doc.add_paragraph(CONTACT_LINE)
    contact.runs[0].font.size = Pt(9.5)
    contact.paragraph_format.space_after = Pt(16)

    doc.add_paragraph(SALUTATION)

    for p in paragraphs:
        doc.add_paragraph(p)

    signoff1 = doc.add_paragraph("Sincerely,")
    signoff1.paragraph_format.space_after = Pt(2)
    doc.add_paragraph(NAME)


def main():
    if not LETTER_MD.exists():
        sys.exit(f"{LETTER_MD} not found.")
    paragraphs = extract_paragraphs()
    doc = Document()
    build(doc, paragraphs)
    doc.save(LETTER_DOCX)
    size_kb = LETTER_DOCX.stat().st_size / 1024
    print(f"wrote {LETTER_DOCX} ({size_kb:.0f} KB)")


if __name__ == "__main__":
    main()
