#!/usr/bin/env bash
# Deploy asuramaya.com: regenerate resume.pdf and resume.docx from the
# current resume.html first, so a deploy can never ship either stale next to
# fresh page content, then push everything with wrangler. Run this instead
# of bare `wrangler deploy` whenever resume.html changed (harmless no-op
# otherwise — both render steps are fast and idempotent).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

python3 scripts/render_resume_pdf.py

# resume.docx needs python-docx, which lives in scripts/.venv (see that
# script's own docstring for why it's not just a system package here).
# Secondary artifact — don't block the whole deploy if the venv is missing,
# just warn loudly so it doesn't go stale silently.
if [ -x scripts/.venv/bin/python3 ]; then
  scripts/.venv/bin/python3 scripts/render_resume_docx.py
else
  echo "warning: scripts/.venv not found, skipping resume.docx regeneration" \
       "— it may be stale. Set up with:" >&2
  echo "  python3 -m venv --system-site-packages scripts/.venv && scripts/.venv/bin/pip install python-docx" >&2
fi

NODE_OPTIONS="--dns-result-order=ipv4first" npx wrangler deploy
