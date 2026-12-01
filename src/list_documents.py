"""Write the checklist of tender documents (PCAP / PPT) to download BY HAND.

No document is downloaded here: robots.txt forbids automated access to most of the platforms (see NOTES.md).
For every selected and borderline tender the script writes the links from the feed, or the tender page when the
feed has no link, and creates the empty folder where the PDFs must be saved.

Input:  data/out/selected.csv, data/out/borderline.csv (from filter.py)
Output: data/out/pliegos_a_descargar.md and empty folders data/raw/docs/<expediente>/

Usage:
    python src/list_documents.py
"""
import csv
import re
from urllib.parse import urlparse

from filter import OUT, ROOT

DOCS = ROOT / "data" / "raw" / "docs"


def folder_name(expediente):
    """Expediente numbers contain '/' and spaces, which cannot go in a folder name: keep letters, digits, '.', '-'."""
    return re.sub(r"[^A-Za-z0-9.-]+", "_", expediente).strip("_")


def platform(url):
    """Domain of a link, to know on which website the documents are."""
    return urlparse(url).netloc.removeprefix("www.") if url else "-"


def load(name):
    with open(OUT / f"{name}.csv", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def entry(n, row, label):
    """Markdown block for one tender."""
    folder = DOCS / folder_name(row["expediente"])
    folder.mkdir(parents=True, exist_ok=True)
    lines = [
        f"## {n}. {row['expediente']} ({label})",
        "",
        f"- **Órgano:** {row['organo']}",
        f"- **Objeto:** {row['objeto'][:250]}",
        f"- **Importe sin IVA (feed):** {row['importe_sin_iva']} €",
        f"- **Plataforma:** {platform(row['enlace'])}",
        f"- **Página de la licitación:** {row['enlace']}",
    ]
    for kind, url in (("PCAP", row["pcap_url"]), ("PPT", row["ppt_url"])):
        if url:
            lines.append(f"- [ ] **{kind}:** {url}")
        else:
            lines.append(f"- [ ] **{kind}:** sin enlace en el feed: buscarlo en la página de la licitación")
    lines += [
        "- [ ] **Anexos** si el PCAP remite a ellos para los criterios de adjudicación o el precio "
        "(p. ej. \"cuadro de características\" o \"anexo de criterios\")",
        f"- **Guardar en:** `{folder.relative_to(ROOT).as_posix()}/` como `PCAP.pdf`, `PPT.pdf`, "
        "`ANEXO_<nombre>.pdf`",
        "",
    ]
    return lines


def main():
    selected, borderline = load("selected"), load("borderline")
    out = [
        "# Pliegos a descargar a mano",
        "",
        "Generado por `src/list_documents.py`. Las descargas se hacen desde el navegador porque el robots.txt de la",
        "PLACSP, de Galicia y de Euskadi prohíbe el acceso automático (ver NOTES.md). Marca cada casilla al guardar",
        "el fichero. Si un enlace no funciona, entra en la página de la licitación y busca la pestaña de documentos.",
        "",
    ]
    n = 0
    for rows, label in ((selected, "seleccionada"), (borderline, "dudosa")):
        for row in rows:
            n += 1
            out += entry(n, row, label)

    path = OUT / "pliegos_a_descargar.md"
    path.write_text("\n".join(out), encoding="utf-8")
    missing = sum(1 for r in selected + borderline for u in (r["pcap_url"], r["ppt_url"]) if not u)
    print(f"tenders: {n} ({len(selected)} selected, {len(borderline)} borderline); documents without link: {missing}")
    print(f"checklist -> {path.relative_to(ROOT)}; empty folders -> {DOCS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
