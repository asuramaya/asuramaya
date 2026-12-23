# Cover Letter: Forward Deployed Engineer

Deliberately generic and open, not built for one specific posting: only
[Date] / [Hiring Manager Name] / [Company Name] need filling in below. The
pitch is the combination itself, trusted on-site technical liaison and
someone who ships real production software independently, which most
candidates only have one half of. Wording is pulled straight from
resume.html and the project write-ups on asuramaya.com wherever it fit, not
paraphrased into generic cover-letter voice.

This is the source of truth for the letter text; `scripts/render_cover_letter_pdf.py`
and `scripts/render_cover_letter_docx.py` parse the body paragraphs (between
the "Dear" line and "I'd welcome") straight out of this file and wrap them
in a proper letter header/salutation/signature, same pattern as
resume.html feeding resume.pdf/resume.docx. Edit the letter here, then
regenerate.

---

[Date]

[Hiring Manager Name, or "[Team] Hiring Team" if unlisted]
[Company Name]

Dear [Hiring Manager Name / Hiring Team],

For three years, executives at a $3 billion construction holding company
came to me first when something broke. I also build and ship my own software,
most of it open source, and direct a fleet of coding agents to do it.

At Stewart Holdings Group I owned identity, security, endpoint management,
networking, and vendor relationships across 1,000+ endpoints for all seven
companies, as the primary technical liaison to executives. I migrated legacy
infrastructure to modern cloud identity and security. I wrote the
integrations between our business systems, working with vendor engineers to
learn each platform's API and data contracts and then building against them:
shop operations automated against the CollectiveData API, and ingestion and
extraction against Deltek ERP specs that tied field budgeting and operations
to accounting in the office. A PowerShell and Python suite I built ran user
and data lifecycle management end to end and auto-triaged most of a
20-ticket-a-day queue.

Independently, I build and deploy projects that solve real-world problems.
monsterhouse is a SaaS that turns livestreams into short clips: a GPU
container reads the stream's chat, audio, and video, an LLM judges each
moment, and the best ones are rendered and published to YouTube. It bills by
the stream minute. osiris is the shared memory my coding agents work from, a
Postgres ledger that records where every fact came from. The rest of
github.com/asuramaya, nearly thirty public projects, includes a browser DJ
app, a Xen virtualization toolkit written in Rust, model-forensics tooling
for LLM interpretability, and a family of Linux system daemons.

I'd welcome the chance to talk about what you're building and where I'd fit
into shipping it. Thank you for your time and consideration.

Sincerely,
Hector Chavez
[hector@asuramaya.com](mailto:hector@asuramaya.com) · [github.com/asuramaya](https://github.com/asuramaya) · [linkedin.com/in/hector-chavez-291765237](https://www.linkedin.com/in/hector-chavez-291765237)

---

### Before sending, check:

- [ ] No bracket or note above made it into the final copy
- [ ] Company name and hiring manager name spelled exactly as the
      posting/site spells them
- [ ] If the posting itself never says "forward deployed" but the role
      clearly is one (embedded, on-site, customer-facing engineering), the
      letter still works without the jargon; it never uses the term
