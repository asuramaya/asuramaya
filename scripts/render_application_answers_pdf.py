#!/usr/bin/env python3
"""Regenerate application-answers.pdf from application-questions.json.

application-questions.json is a hand-maintained, growing reference store of
job-application Q&A answers, organized by company. This script renders it
into a single browsable/printable PDF, linked from resume.html's downloads
bar (and rendered inline there too, straight from the same JSON) as a work
sample of how the answers are written — it is NOT an ATS-targeted document,
so none of the text-extraction hardening that render_resume_pdf.py and
render_cover_letter_pdf.py care about applies here.

Needs a Chrome/Chromium binary and the `websockets` Python package (already
required by render_resume_pdf.py / render_cover_letter_pdf.py).
"""
import asyncio
import base64
import html
import json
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
ANSWERS_JSON = REPO_ROOT / "public" / "application-questions.json"
ANSWERS_PDF = REPO_ROOT / "public" / "application-answers.pdf"
FONT_DIR = REPO_ROOT / "public" / "assets" / "fonts"


def load_companies():
    if not ANSWERS_JSON.exists():
        sys.exit(f"{ANSWERS_JSON} not found.")
    data = json.loads(ANSWERS_JSON.read_text())
    if not data:
        sys.exit(f"{ANSWERS_JSON} is empty — nothing to render.")
    return data


def build_html(companies):
    font_dir_uri = FONT_DIR.as_uri()

    sections = []
    for company, entry in companies.items():
        website = entry.get("website", "")
        questions = entry.get("questions", {})
        qa_html = []
        for question, answer in questions.items():
            paragraphs = "".join(
                f"        <p>{html.escape(p)}</p>\n"
                for p in answer.split("\n\n") if p.strip()
            )
            qa_html.append(f"""      <div class="qa">
        <div class="q">{html.escape(question)}</div>
{paragraphs}      </div>""")
        website_html = (
            f' &middot; <a href="{html.escape(website)}">{html.escape(website)}</a>'
            if website else ""
        )
        sections.append(f"""    <section class="company">
      <h2>{html.escape(company)}{website_html}</h2>
{chr(10).join(qa_html)}
    </section>""")

    body_html = "\n\n".join(sections)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Hector Chavez &mdash; Application Answers</title>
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
  main {{ max-width: 6.5in; margin: 0 auto; padding: 0.5in 0.05in; }}
  header.head {{ border-bottom: 2px solid #16161a; padding-bottom: 14px; margin-bottom: 26px; }}
  .name {{ font-size: 16pt; font-weight: 700; letter-spacing: -0.01em; }}
  .subtitle {{ font-size: 9.5pt; color: #5e5e68; margin-top: 4px; }}
  .company {{ margin-bottom: 28px; }}
  .company h2 {{
    font-size: 12.5pt; font-weight: 700; color: #b9701b;
    border-bottom: 1px solid #d8d8de; padding-bottom: 5px; margin-bottom: 12px;
    break-after: avoid;
  }}
  .company h2 a {{ color: #b9701b; font-weight: 600; font-size: 9.5pt; text-decoration: none; }}
  .qa {{ margin-bottom: 16px; }}
  .q {{ font-weight: 600; margin-bottom: 4px; }}
  .qa p {{ color: #3a3a42; margin-bottom: 6px; }}
  @page {{ margin: 0.75in; }}
</style>
</head>
<body>
  <main>
    <header class="head">
      <div class="name">Hector Chavez</div>
      <div class="subtitle">Application Answers — real answers written for real applications</div>
    </header>
{body_html}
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
        ANSWERS_PDF.write_bytes(base64.b64decode(pdf_b64))

        await send("Target.closeTarget", {"targetId": tab["id"]})


def main():
    companies = load_companies()
    html_doc = build_html(companies)

    with tempfile.TemporaryDirectory(prefix="application-answers-pdf-") as tmpdir:
        html_path = Path(tmpdir) / "application-answers.html"
        html_path.write_text(html_doc)

        chrome = find_chrome()
        port = free_port()
        user_data_dir = tempfile.mkdtemp(prefix="application-answers-pdf-chrome-")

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

    size_kb = ANSWERS_PDF.stat().st_size / 1024
    print(f"wrote {ANSWERS_PDF} ({size_kb:.0f} KB)")


if __name__ == "__main__":
    main()
