#!/usr/bin/env python3
"""Regenerate public/resume.docx from public/resume.html.

A secondary artifact alongside resume.pdf: DOCX still parses more reliably
than PDF on some older/stricter ATS installs (Taleo specifically is the one
commonly called out), because it's structured XML the parser reads more or
less directly rather than having to geometrically reconstruct text layout
from a PDF's positioned glyphs. resume.pdf stays the default/primary
download — it's the one that preserves visual fidelity for the human who
reads it after clearing screening.

Parses resume.html directly (BeautifulSoup) rather than hand-duplicating the
content here, so this can't drift out of sync the way a hand-maintained copy
would. Run this whenever resume.html changes, same as
scripts/render_resume_pdf.py (scripts/deploy.sh runs both).

Built for ATS-safety specifically, informed by direct multi-engine testing
done on the PDF pipeline:
  - Real Word "Heading" styles for section headers (SUMMARY, SKILLS, ...) —
    DOCX parsers can key off paragraph style names directly, which is more
    reliable than text-pattern matching against a section-header wordlist.
  - Native "List Bullet" paragraphs for every bullet — sidesteps the whole
    class of bullet-marker-detachment bugs found testing the PDF across
    poppler/pdfminer.six/PyMuPDF/pypdf/pdf.js.
  - Calibri: Word's own default body font, no embedding needed, on every
    documented ATS-safe-font list.
  - No tables, no columns, no text boxes, no headers/footers — contact info
    lives in the document body.
  - Plain ASCII hyphens throughout; no en-dashes, no exotic separators.

Needs `python-docx` and `beautifulsoup4` (bs4 is already an apt dependency
elsewhere on this box; python-docx isn't and needed a dedicated venv this
session — see scripts/.venv, gitignored). Run via that venv's Python.
"""
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

REPO_ROOT = Path(__file__).resolve().parent.parent
RESUME_HTML = REPO_ROOT / "public" / "resume.html"
RESUME_DOCX = REPO_ROOT / "public" / "resume.docx"

BODY_FONT = "Calibri"
BODY_SIZE = Pt(10.5)


def clean_text(s):
    """Collapse the HTML source's own line-wrapping whitespace into single
    spaces — resume.html wraps long attribute/text lines for readability in
    the editor, that's not meaningful whitespace in the rendered content."""
    return re.sub(r"\s+", " ", s).strip()


def add_runs(paragraph, node, bold=False):
    """Walk an HTML node's children in order, emitting docx runs with bold
    tracking <strong> tags and everything else plain — preserves the same
    emphasis (endpoint counts, dollar figures, tool names) the PDF shows."""
    for child in node.children:
        if isinstance(child, NavigableString):
            text = clean_text(str(child))
            if text:
                run = paragraph.add_run((" " if not text.startswith((",", ".", ";", ":")) else "") + text
                                         if paragraph.runs else text)
                run.bold = bold
        elif child.name == "br":
            paragraph.add_run().add_break()
        elif child.name == "strong":
            add_runs(paragraph, child, bold=True)
        else:
            add_runs(paragraph, child, bold=bold)


def add_paragraph_from_node(doc, node, style=None):
    p = doc.add_paragraph(style=style)
    add_runs(p, node)
    return p


def set_default_font(doc):
    style = doc.styles["Normal"]
    style.font.name = BODY_FONT
    style.font.size = BODY_SIZE
    # Word's built-in style defaults (space before/after headings, list
    # spacing) are generous enough on their own to push this past 2 pages —
    # tighten them the same way the print CSS was tuned for resume.pdf,
    # rather than shrinking the font past what's comfortably readable.
    style.paragraph_format.space_after = Pt(6)
    style.paragraph_format.line_spacing = 1.08

    for heading_name in ("Heading 1", "Heading 2", "Heading 3"):
        hstyle = doc.styles[heading_name]
        hstyle.font.name = BODY_FONT
        hstyle.font.color.rgb = None  # inherit — don't let the theme force a colored heading
        hstyle.font.size = Pt(13)
        hstyle.paragraph_format.space_before = Pt(24)
        hstyle.paragraph_format.space_after = Pt(4)

    bullet_style = doc.styles["List Bullet"]
    bullet_style.font.name = BODY_FONT
    bullet_style.font.size = BODY_SIZE
    bullet_style.paragraph_format.space_after = Pt(2)
    bullet_style.paragraph_format.line_spacing = 1.08


def build(soup, doc):
    set_default_font(doc)
    for section in doc.sections:
        section.top_margin = Pt(30)
        section.bottom_margin = Pt(30)
        section.left_margin = Pt(45)
        section.right_margin = Pt(45)

    # --- Header: name, titles, contact links --- all plain body paragraphs,
    # no header/footer region (ATS commonly can't read document
    # headers/footers). Same order as resume.html's own source now. No
    # location — it's already on all three Experience entries below.
    name = doc.add_paragraph()
    run = name.add_run(clean_text(soup.select_one(".name").get_text()))
    run.bold = True
    run.font.size = Pt(20)

    titles = doc.add_paragraph()
    titles.add_run(clean_text(soup.select_one(".titles").get_text())).bold = True

    doc.add_paragraph(clean_text(soup.select_one(".contact").get_text()))

    # --- Summary ---
    h2 = doc.add_paragraph("Summary", style="Heading 2")
    for p in soup.select("#summary p"):
        add_paragraph_from_node(doc, p)

    # --- Skills ---
    doc.add_paragraph("Skills", style="Heading 2")
    for row in soup.select(".skill-row"):
        p = doc.add_paragraph()
        k = row.select_one(".k")
        v = row.select_one(".v")
        run = p.add_run(clean_text(k.get_text()) + " ")
        run.bold = True
        p.add_run(clean_text(v.get_text()))

    # --- Infrastructure & Operations Experience ---
    exp_section = soup.find("h2", string=re.compile("Infrastructure")).find_parent("section")
    doc.add_paragraph("Infrastructure & Operations Experience", style="Heading 2")
    for job in exp_section.select(".job"):
        co = clean_text(job.select_one(".job-co").get_text())
        when = clean_text(job.select_one(".job-when").get_text())
        role = clean_text(job.select_one(".job-role").get_text())
        p = doc.add_paragraph()
        p.add_run(co).bold = True
        p.add_run(f"   |   {when}")
        doc.add_paragraph(role).runs[0].italic = True
        scope = job.select_one(".job-scope")
        if scope:
            add_paragraph_from_node(doc, scope)
        for li in job.select("ul.bullets > li"):
            add_paragraph_from_node(doc, li, style="List Bullet")

    # --- Independent Engineering ---
    ie_section = soup.find("h2", string=re.compile("Independent Engineering")).find_parent("section")
    doc.add_paragraph("Independent Engineering", style="Heading 2")
    intro = ie_section.select_one("p.job-scope")
    if intro:
        add_paragraph_from_node(doc, intro)
    for li in ie_section.select("ul.bullets > li"):
        add_paragraph_from_node(doc, li, style="List Bullet")


def main():
    if not RESUME_HTML.exists():
        sys.exit(f"{RESUME_HTML} not found.")
    soup = BeautifulSoup(RESUME_HTML.read_text(), "lxml")
    doc = Document()
    build(soup, doc)
    doc.save(RESUME_DOCX)
    size_kb = RESUME_DOCX.stat().st_size / 1024
    print(f"wrote {RESUME_DOCX} ({size_kb:.0f} KB)")


if __name__ == "__main__":
    main()
