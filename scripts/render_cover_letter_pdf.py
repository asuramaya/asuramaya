#!/usr/bin/env python3
"""Regenerate cover-letter-forward-deployed-engineer.pdf from the
.md file's own body paragraphs.

cover-letter-forward-deployed-engineer.md is the source of truth for the
letter text (see its own header note). This script parses the paragraphs
between the "Dear ..." line and "Sincerely," straight out of that file,
wraps them in a real letter layout (name/contact header, a generic "Dear
Hiring Team," salutation instead of the bracket placeholders, the body,
sign-off), and prints it with headless Chrome.

Reuses the same font hardening already proven on resume.pdf: self-hosted
static Inter (public/assets/fonts/), not a Google Fonts variable-font
<link>, because Chrome/Skia embeds the latter as Type 3 (procedural)
glyphs, which breaks ATS text extraction. See render_resume_pdf.py's own
docstring for the full story; same fix, same font files, reused here
rather than re-solved.

Needs a Chrome/Chromium binary and the `websockets` Python package
(already required by render_resume_pdf.py).
"""
import asyncio
import base64
import json
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets

REPO_ROOT = Path(__file__).resolve().parent.parent
# Optional argv[1]: path to a different letter's .md, so a role-specific
# letter (e.g. applications/<role>/cover-letter.md, kept out of public/ and
# therefore never deployed) renders through this same machinery instead of
# spawning another near-identical script. Output lands beside its source.
if len(sys.argv) > 1:
    LETTER_MD = Path(sys.argv[1]).resolve()
    LETTER_PDF = LETTER_MD.with_suffix(".pdf")
else:
    LETTER_MD = REPO_ROOT / "public" / "cover-letter-forward-deployed-engineer.md"
    LETTER_PDF = REPO_ROOT / "public" / "cover-letter-forward-deployed-engineer.pdf"
FONT_DIR = REPO_ROOT / "public" / "assets" / "fonts"

NAME = "Hector Chavez"
CONTACT = [
    ("hector@asuramaya.com", "mailto:hector@asuramaya.com"),
    ("github.com/asuramaya", "https://github.com/asuramaya"),
    ("linkedin.com/in/hector-chavez-291765237", "https://www.linkedin.com/in/hector-chavez-291765237"),
]
SALUTATION = "Dear Hiring Team,"


def extract_paragraphs():
    """Pull the letter body straight out of the .md file: everything
    between the "Dear ..." salutation line and the "Sincerely," sign-off,
    split into paragraphs. Keeps this script from ever drifting out of
    sync with hand-edits to the .md, same reasoning as
    render_resume_docx.py parsing resume.html instead of duplicating its
    text."""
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


def build_html(paragraphs):
    font_dir_uri = FONT_DIR.as_uri()
    contact_html = " &middot; ".join(f'<a href="{href}">{label}</a>' for label, href in CONTACT)
    body_html = "\n".join(f"      <p>{p}</p>" for p in paragraphs)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Hector Chavez &mdash; Cover Letter</title>
<style>
  @font-face {{
    font-family: 'Inter'; font-weight: 400; font-style: normal;
    src: url('{font_dir_uri}/Inter-Regular.ttf') format('truetype');
  }}
  @font-face {{
    font-family: 'Inter'; font-weight: 600; font-style: normal;
    src: url('{font_dir_uri}/Inter-SemiBold.ttf') format('truetype');
  }}
  @font-face {{
    font-family: 'Inter'; font-weight: 700; font-style: normal;
    src: url('{font_dir_uri}/Inter-Bold.ttf') format('truetype');
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: 'Inter', system-ui, sans-serif;
    font-size: 10.5pt; line-height: 1.5; color: #16161a;
  }}
  /* 0.35in, not 0.6in: this sits on top of @page's own 0.75in margin, so
     0.6in meant 1.35in of dead space above the letterhead and cost a
     one-page letter its last four lines. */
  main {{ max-width: 6.5in; margin: 0 auto; padding: 0.35in 0.05in; }}
  .name {{ font-size: 17pt; font-weight: 700; letter-spacing: -0.01em; }}
  .contact {{ font-size: 9.5pt; color: #3a3a42; margin-top: 6px; }}
  .contact a {{ color: #3a3a42; text-decoration: none; }}
  header.head {{ border-bottom: 2px solid #16161a; padding-bottom: 12px; margin-bottom: 18px; }}
  .salutation {{ margin-bottom: 12px; }}
  .body p {{ margin-bottom: 12px; }}
  /* A sign-off stranded alone on page two is the classic one-page-letter
     failure; keep it with the paragraph above it. */
  .signoff {{ break-inside: avoid; }}
  .signoff p {{ margin-bottom: 2px; }}
  @page {{ margin: 0.75in; }}
</style>
</head>
<body>
  <main>
    <header class="head">
      <div class="name">{NAME}</div>
      <div class="contact">{contact_html}</div>
    </header>
    <div class="salutation">{SALUTATION}</div>
    <div class="body">
{body_html}
    </div>
    <div class="signoff">
      <p>Sincerely,</p>
      <p>{NAME}</p>
    </div>
  </main>
</body>
</html>
"""


def find_chrome():
    for name in ("google-chrome", "google-chrome-stable", "chromium-browser", "chromium"):
        path = shutil.which(name)
        if path:
            return path
    sys.exit("No Chrome/Chromium binary found on PATH.")


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for_devtools(port, proc, timeout=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            sys.exit(f"Chrome exited early (code {proc.returncode}) before DevTools came up.")
        try:
            with urllib.request.urlopen(f"http://localhost:{port}/json/version", timeout=1) as r:
                json.loads(r.read())
                return
        except Exception:
            time.sleep(0.3)
    sys.exit(f"DevTools never came up on port {port} after {timeout}s.")


async def render(port, html_path):
    req = urllib.request.Request(f"http://localhost:{port}/json/new?about:blank", method="PUT")
    with urllib.request.urlopen(req) as r:
        tab = json.loads(r.read())
    ws_url = tab["webSocketDebuggerUrl"]

    async with websockets.connect(ws_url, max_size=None) as ws:
        msg_id = 0

        async def send(method, params=None):
            nonlocal msg_id
            msg_id += 1
            this_id = msg_id
            await ws.send(json.dumps({"id": this_id, "method": method, "params": params or {}}))
            while True:
                raw = await ws.recv()
                data = json.loads(raw)
                if data.get("id") == this_id:
                    return data

        await send("Page.enable")

        async def wait_loaded():
            for _ in range(60):
                res = await send("Runtime.evaluate", {"expression": "document.readyState", "returnByValue": True})
                if res.get("result", {}).get("result", {}).get("value") == "complete":
                    return
                await asyncio.sleep(0.5)
            sys.exit("Page never reached readyState=complete.")

        await send("Page.navigate", {"url": html_path.as_uri()})
        await wait_loaded()

        fonts = await send("Runtime.evaluate", {
            "expression": "document.fonts ? document.fonts.ready.then(() => true) : true",
            "returnByValue": True, "awaitPromise": True,
        })
        if "error" in fonts:
            sys.exit(f"Waiting on webfonts failed: {fonts['error']}")

        await asyncio.sleep(0.3)  # final layout settle

        result = await send("Page.printToPDF", {
            "printBackground": True,
            "displayHeaderFooter": False,
            "preferCSSPageSize": True,
        })
        pdf_b64 = result["result"]["data"]
        LETTER_PDF.write_bytes(base64.b64decode(pdf_b64))

        await send("Target.closeTarget", {"targetId": tab["id"]})


def check_no_type3_fonts(pdf_bytes):
    """Same ATS-safety guard as render_resume_pdf.py — see that script for
    the full story on why Type 3 embedding is a real text-extraction risk."""
    if b"/Subtype/Type3" in pdf_bytes or b"/Subtype /Type3" in pdf_bytes:
        print("warning: cover-letter PDF embeds a Type3 (procedural) font — "
              "this is a known ATS text-extraction risk.", file=sys.stderr)
        return False
    return True


def main():
    if not LETTER_MD.exists():
        sys.exit(f"{LETTER_MD} not found.")
    paragraphs = extract_paragraphs()
    html = build_html(paragraphs)

    with tempfile.TemporaryDirectory(prefix="cover-letter-pdf-") as tmpdir:
        html_path = Path(tmpdir) / "cover-letter.html"
        html_path.write_text(html)

        chrome = find_chrome()
        port = free_port()
        user_data_dir = tempfile.mkdtemp(prefix="cover-letter-pdf-chrome-")

        proc = subprocess.Popen(
            [
                chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
                f"--remote-debugging-port={port}",
                f"--user-data-dir={user_data_dir}",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            wait_for_devtools(port, proc)
            asyncio.run(render(port, html_path))
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
            shutil.rmtree(user_data_dir, ignore_errors=True)

    size_kb = LETTER_PDF.stat().st_size / 1024
    print(f"wrote {LETTER_PDF} ({size_kb:.0f} KB)")
    check_no_type3_fonts(LETTER_PDF.read_bytes())


if __name__ == "__main__":
    main()
