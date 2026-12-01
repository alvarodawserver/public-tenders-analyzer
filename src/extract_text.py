"""Extract the text of every downloaded tender document (PDF) into a .txt file, page by page.

The PDFs were saved by hand in data/raw/docs/<expediente>/. Each one becomes
data/raw/text/<expediente>/<same name>.txt, with a marker before every page ("=== página 3 ===") so that
every fact taken from it later can be quoted together with its page number.

Already extracted files are skipped (cache), unless --force is given. A PDF with very little text per page
is flagged: it is probably scanned (an image), and pypdf cannot read images.

Usage:
    python src/extract_text.py
    python src/extract_text.py --force
"""
import argparse
import logging
import re

from pypdf import PdfReader

from filter import ROOT

DOCS = ROOT / "data" / "raw" / "docs"
TEXT = ROOT / "data" / "raw" / "text"
MIN_CHARS_PER_PAGE = 200  # below this on average, the PDF is probably a scan

# pypdf prints harmless warnings about slightly malformed PDFs; they would hide the summary
logging.getLogger("pypdf").setLevel(logging.ERROR)


def clean(text):
    """Collapse runs of spaces and of blank lines; keep single line breaks (they help reading tables)."""
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def extract(pdf_path):
    """Return (text with page markers, number of pages, number of characters)."""
    reader = PdfReader(str(pdf_path))
    parts, chars = [], 0
    for number, page in enumerate(reader.pages, 1):
        page_text = clean(page.extract_text() or "")
        chars += len(page_text)
        parts.append(f"=== página {number} ===\n{page_text}")
    return "\n\n".join(parts) + "\n", len(reader.pages), chars


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="extract again files that already have a .txt")
    args = parser.parse_args()

    done = skipped = 0
    problems = []
    for pdf in sorted(DOCS.rglob("*.pdf")):
        out = TEXT / pdf.parent.name / (pdf.stem + ".txt")
        label = f"{pdf.parent.name}/{pdf.name}"
        if out.exists() and not args.force:
            skipped += 1
            continue
        try:
            text, pages, chars = extract(pdf)
        except Exception as error:  # a damaged PDF must not stop the other ones
            problems.append(f"{label}: cannot be read ({error})")
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        done += 1
        warning = ""
        if pages and chars / pages < MIN_CHARS_PER_PAGE:
            warning = "  <- very little text: probably scanned"
            problems.append(f"{label}: {chars} characters in {pages} pages (probably scanned)")
        print(f"{label[:80]:80} {pages:3} pages {chars:7} chars{warning}")

    tenders = len({p.parent.name for p in DOCS.rglob("*.pdf")})
    print(f"\ntenders with documents: {tenders} | extracted now: {done} | already extracted (skipped): {skipped}")
    print(f"text -> {TEXT.relative_to(ROOT)}")
    for p in problems:
        print("PROBLEM:", p)


if __name__ == "__main__":
    main()
