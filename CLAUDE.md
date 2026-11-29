# Project: Public tenders challenge (job application task)

## What this is
A time-boxed practical challenge for a job application (FDE de licitaciones). The task, as given:

> Saca todas las licitaciones publicadas el 24 de noviembre de 2026 en España relacionadas con desarrollo web,
> software e inteligencia artificial, con un importe inferior a 70.000 €.
> Para cada licitación: datos básicos (número de expediente, órgano de contratación, título y enlace directo) y
> estos 4 bloques sacados directamente de los pliegos (PCAP/PPT):
> - **Qué piden:** objeto y trabajos, en 3-4 líneas.
> - **Cuánto pagan:** importe sin y con IVA, duración, prórrogas y forma de pago.
> - **Baremo:** tabla `criterio | puntos | cómo se calcula` (incluye la fórmula del precio y el criterio de anormalidad/baja temeraria).
> - **Cierre:** fecha y hora exacta, y dónde se presenta.
>
> Se comprobará el resultado contra la lista real de ese día. Se puede usar Claude Code o el agente que se prefiera.

Deliverables: a result file (Excel, PDF or MD), a 2-4 minute explanatory video where the user speaks, and the
exported AI conversation (or the prompts). Deadline: Friday 5 December 2026, 23:59 (Spain).

## About the user
- Junior developer, Spanish speaker, **no prior experience with public tenders**. He must be able to explain every
  step in his own words in the video, so teach as you go.
- Using AI is explicitly allowed here, so you may write code, but in small steps, explaining *why*, and he runs and
  reviews each step. Do not dump a finished pipeline.
- Reply in **Spanish**. Code, comments, docstrings and commit messages in **English**.

## How to work
1. **Learn first.** Before any code, explain with simple examples: what a licitación is, PCAP vs PPT, CPV codes,
   baremo (scoring criteria), price formula, baja temeraria/anormal, and what "importe sin/con IVA" means.
2. **Plan, then wait for approval.** Propose the steps and wait before implementing.
3. **Small steps, each one verified:** (a) get the official data for 2026-11-24, (b) filter, (c) get the documents,
   (d) extract the 4 blocks, (e) build the result table.
4. **Verify against the source.** After each step, pick at least 3 tenders and compare the output with the real
   tender page. Write every error found and how it was fixed in `NOTES.md` (it will be used in the video).
5. Never invent data. If something is not in the documents, write `No encontrado en el pliego` instead of guessing,
   and say where you looked.

## Data sources and rules (important)
- **Official sources first.** Spain's Plataforma de Contratación del Sector Público publishes open data
  (syndication feeds in ATOM/XML, specification published by the Ministerio de Hacienda, also listed on datos.gob.es).
  Read the official specification before writing a parser; do not assume the structure of the feeds.
- **No scraping that bypasses blocks.** Respect `robots.txt` and the site's terms. If something is blocked, do not
  work around it with proxies, fake user agents or prompt tricks: look for the official open-data route or note the
  limitation. If a document can only be obtained by breaking a rule, report it instead.
- Be polite with downloads: only fetch documents for tenders that pass the filter, add pauses between requests,
  cache what is downloaded (`data/raw/`, git-ignored) and never re-download.
- Filtering: published on 2026-11-24; amount below 70.000 € (state clearly whether this is with or without VAT and
  keep both values); topic = web development, software and AI, using CPV codes (e.g. IT services and software
  packages families) **plus** keywords in title/object. Explain the criteria; list borderline cases separately.
- No secrets in the repo: `.env` is git-ignored, keep a `.env.example`. No personal data in the output.

## Stack
- Python (check the installed version with `python --version`). Use a virtual environment (`python -m venv .venv`).
- Prefer the standard library plus `requests`, `lxml` or `feedparser`, `pandas`, and a PDF text library
  (`pypdf` or `pdfplumber`). **Ask before adding any other dependency.**
- Extraction of the 4 blocks from pliegos: first extract the text of the documents; then use Claude to read each
  one and answer the four blocks, quoting the relevant passage. No paid API calls without asking first.
- Output: one row per tender (CSV or Excel) plus a readable Markdown/PDF version with the baremo tables.

## Time-box
Aim for about 3-4 hours in total. If a step is taking too long, say so and propose the simplest honest alternative
(for example, fewer tenders fully verified rather than many unverified).

## Record for the application
- Keep the full conversation, including mistakes and corrections; it will be exported and attached.
- Keep `NOTES.md` with: sources used, filters, what was verified by hand, errors found and fixed.
- Prepare a short outline for the video: where the data came from, how it was filtered, how the documents were
  obtained, how each block was extracted, how it was verified, tools used, what was learned.

## Environment notes (Windows)
- Windows 11 with PowerShell. To run an executable by its full quoted path in PowerShell, prefix it with `&`.
- The Windows username contains an accented character (`Álvaro`; short path `C:\Users\LVARO~1`). If a path,
  virtualenv or encoding error appears, suspect that first. Read and write files as UTF-8.
