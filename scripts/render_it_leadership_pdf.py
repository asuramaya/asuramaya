#!/usr/bin/env python3
"""Regenerate public/resume-it-leadership.pdf from public/resume-it-leadership.html.

Same machinery as render_resume_pdf.py, pointed at the IT/business-technology
leadership variant of the resume (leadership-first framing for Business
Technology Manager / IT Manager roles). That page splices resume.html's own
<head> and <style> verbatim, so every print rule and font decision here is
identical to the primary resume's by construction.

resume.pdf is a baked snapshot, not source — nothing keeps it in sync with
resume.html automatically once you edit the page. Run this before every
deploy that touches resume.html (scripts/deploy.sh does this for you).

Renders the LOCAL file directly (file://), not the live site, so it works
before you've deployed and never captures stale/cached content. Needs a
Chrome/Chromium binary and the `websockets` Python package; both are assumed
already present on a dev machine, this is a maintainer tool, not part of the
site's own build (the site itself still has none).
"""
import asyncio
import base64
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
RESUME_HTML = REPO_ROOT / "public" / "resume-it-leadership.html"
RESUME_PDF = REPO_ROOT / "public" / "resume-it-leadership.pdf"
# Deliberately a company name, not summary prose: the summary gets reworded
# often while this string does not.
FRESH_MARKER = "Stewart Holdings Group"

# Section headers an ATS text-extractor should see as clean, unbroken words —
# if letter-spacing (or anything else) creeps back onto h2 in print, these
# start coming out as "S U M M A R Y" instead. See ATS_CHECKS below.
SECTION_HEADERS = ["SUMMARY", "SKILLS", "EXPERIENCE", "ADOPTION"]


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


async def render(port):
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

        file_url = RESUME_HTML.as_uri()
        await send("Page.navigate", {"url": file_url})
        await wait_loaded()

        fonts = await send("Runtime.evaluate", {
            "expression": "document.fonts ? document.fonts.ready.then(() => true) : true",
            "returnByValue": True, "awaitPromise": True,
        })
        if "error" in fonts:
            sys.exit(f"Waiting on webfonts failed: {fonts['error']}")

        check = await send("Runtime.evaluate", {
            "expression": f"document.body.innerText.includes({json.dumps(FRESH_MARKER)})",
            "returnByValue": True,
        })
        if not check.get("result", {}).get("result", {}).get("value", False):
            print(f"warning: rendered page is missing the expected marker text "
                  f"({FRESH_MARKER!r}) — resume.html may have changed shape; "
                  f"update FRESH_MARKER in this script.", file=sys.stderr)

        await asyncio.sleep(0.3)  # final layout settle

        result = await send("Page.printToPDF", {
            "printBackground": True,
            "displayHeaderFooter": False,
            "preferCSSPageSize": True,
        })
        pdf_b64 = result["result"]["data"]
        RESUME_PDF.write_bytes(base64.b64decode(pdf_b64))

        await send("Target.closeTarget", {"targetId": tab["id"]})


def check_no_type3_fonts(pdf_bytes):
    """Type 3 (procedural/bitmap) font embedding is a documented ATS-parsing
    risk — glyph-to-Unicode mapping under it is unreliable enough that a text
    extractor can mangle whole words. Confirmed directly on this file once
    already (Google Fonts' variable-font Inter triggered it; self-hosted
    static Inter fixed it). Dependency-free: just checks the raw PDF object
    dictionaries, no poppler-utils required."""
    if b"/Subtype/Type3" in pdf_bytes or b"/Subtype /Type3" in pdf_bytes:
        print("warning: resume.pdf embeds a Type3 (procedural) font — this is a "
              "known ATS text-extraction risk. If a font was just added/changed, "
              "make sure it's a static (non-variable) local file, not a Google "
              "Fonts <link>.", file=sys.stderr)
        return False
    return True


def check_ats_text_extraction():
    """Best-effort: uses pdftotext (poppler-utils) if present to verify the
    section headers extract as clean single words, not letter-spaced garbage
    ("S U M M A R Y"). Skips quietly if pdftotext isn't installed — this is a
    convenience check, not something to gate a render on."""
    pdftotext = shutil.which("pdftotext")
    if not pdftotext:
        print("note: pdftotext not found, skipping ATS text-extraction check "
              "(font-embedding check above still ran).", file=sys.stderr)
        return
    try:
        text = subprocess.run(
            [pdftotext, str(RESUME_PDF), "-"],
            capture_output=True, text=True, timeout=15, check=True,
        ).stdout
    except Exception as e:
        print(f"note: pdftotext extraction check failed to run ({e}), skipping.", file=sys.stderr)
        return
    for header in SECTION_HEADERS:
        if header not in text:
            print(f"warning: section header {header!r} did not extract as a clean "
                  f"word from resume.pdf — likely letter-spacing or a similar "
                  f"CSS property surviving into the print stylesheet. Check "
                  f"@media print for anything with letter-spacing/tracking on "
                  f"headers.", file=sys.stderr)


def main():
    if not RESUME_HTML.exists():
        sys.exit(f"{RESUME_HTML} not found.")

    chrome = find_chrome()
    port = free_port()
    user_data_dir = tempfile.mkdtemp(prefix="resume-pdf-chrome-")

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
        asyncio.run(render(port))
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(user_data_dir, ignore_errors=True)

    size_kb = RESUME_PDF.stat().st_size / 1024
    print(f"wrote {RESUME_PDF} ({size_kb:.0f} KB)")

    check_no_type3_fonts(RESUME_PDF.read_bytes())
    check_ats_text_extraction()


if __name__ == "__main__":
    main()
