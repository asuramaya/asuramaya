#!/usr/bin/env bash
# Deploy asuramaya.com: regenerate every baked snapshot (resume.pdf/docx,
# the cover letter's pdf/docx, application-answers.pdf) from its own source
# first, so a deploy can never ship any of them stale next to fresh
# page/letter/JSON content, then push everything with wrangler. Run this
# instead of bare `wrangler deploy` whenever resume.html, the cover letter
# .md, or application-questions.json changed (harmless no-op otherwise —
# every render step here is fast and idempotent).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

python3 scripts/render_resume_pdf.py
python3 scripts/render_it_leadership_pdf.py
python3 scripts/render_cover_letter_pdf.py
python3 scripts/render_application_answers_pdf.py

# The .docx renders need python-docx, which lives in scripts/.venv (see
# render_resume_docx.py's own docstring for why it's not just a system
# package here). Secondary artifacts — don't block the whole deploy if the
# venv is missing, just warn loudly so they don't go stale silently.
if [ -x scripts/.venv/bin/python3 ]; then
  scripts/.venv/bin/python3 scripts/render_resume_docx.py
  scripts/.venv/bin/python3 scripts/render_it_leadership_docx.py
  scripts/.venv/bin/python3 scripts/render_cover_letter_docx.py
  scripts/.venv/bin/python3 scripts/render_application_answers_docx.py
else
  echo "warning: scripts/.venv not found, skipping .docx regeneration" \
       "(resume, IT-leadership resume, cover letter, application answers) — they may be stale. Set up with:" >&2
  echo "  python3 -m venv --system-site-packages scripts/.venv && scripts/.venv/bin/pip install python-docx" >&2
fi

NODE_OPTIONS="--dns-result-order=ipv4first" npx wrangler deploy
