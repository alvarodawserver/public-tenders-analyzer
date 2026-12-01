"""Select the day's tenders about web development, software and AI with a budget below 70,000 EUR.

Two stages:
1. Automatic signals: IT CPV codes (of the tender or of any of its lots), related CPV codes and
   specific keywords in the object, plus the amount check (budget WITHOUT VAT, 0 < amount < 70,000).
   A total >= 70,000 with some lot below 70,000 is sent to manual review (at most "dudoso").
2. Manual review: every candidate with a valid (or missing) amount gets a decision written by hand in
   data/out/revision_manual.csv (incluir / dudoso / excluir + subcategory + reason). Candidates with
   no decision yet are reported as pending.

Input:  data/out/all_<date>.csv (from parse_feed.py)
Output: data/out/candidates.csv, selected.csv, borderline.csv, excluded.csv

Usage:
    python src/filter.py
    python src/filter.py --date 2026-11-24
"""
import argparse
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "out"
REVIEW_FILE = OUT / "revision_manual.csv"

MAX_AMOUNT = 70000.0  # budget without VAT, strictly below
# Only used to decide whether to WARN that the amount with VAT might reach 70,000 when the feed
# does not give it. Never stored as data: the real VAT can differ (some services are exempt).
GENERAL_VAT = 1.21

# CPV prefixes. IT = software / IT services. RELATED = IT-adjacent (hardware, equipment maintenance,
# telecom): not enough on their own, they only send the tender to manual review.
CPV_IT = ("72", "48")
CPV_RELATED = ("302", "503", "516", "642")

# Specific expressions only: generic words ("programa", "desarrollo", "plataforma", "digital",
# "licencia") matched works, races and food supplies in the exploration, so they are not used alone.
KEYWORDS = re.compile(
    r"software|programari"
    r"|aplicaci[oó]n(es)? (inform[aá]tica|web|m[oó]vil)|aplicaci[oó] inform[aà]tica|aplicatiu"
    r"|\bapps?\b"
    r"|(p[aá]gina|portal|sitio|lloc)s? web|\bweb\b|sede electr[oó]nica"
    r"|inteligencia artificial|intel[·.l]*lig[eè]ncia artificial|chatbot|xatbot|asistente virtual"
    r"|machine learning|aprendizaje autom[aá]tico|big data"
    r"|\bsaas\b|\berp\b|\bcrm\b"
    r"|plataforma (digital|virtual|tecnol[oó]gica|web|inform[aá]tica|online|electr[oó]nica)"
    r"|sistemas? de informaci[oó]n|sistema d.informaci[oó]",
    re.IGNORECASE,
)
# "IA" only in capitals, so it does not match the letters "ia" inside ordinary words
KEYWORD_IA = re.compile(r"\bIA\b")

EXTRA_COLUMNS = ["cpv_it", "cpv_relacionado", "palabras_clave", "estado_importe", "avisos",
                 "decision", "subcategoria", "motivo"]


def parse_amount(text):
    """Feed amounts use a dot as decimal separator ("62119.9"). Returns None if empty or not a number."""
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def signals(row):
    """Automatic signals for one tender. CPV codes of the lots count too: some tenders only
    declare their software CPV inside a lot."""
    cpvs = []
    for c in row["cpv"].split(";") + row["cpv_lotes"].split(";"):
        if c and c not in cpvs:
            cpvs.append(c)
    text = row["objeto"]
    words = {m.group(0).lower() for m in KEYWORDS.finditer(text)}
    words |= {m.group(0) for m in KEYWORD_IA.finditer(text)}
    return {
        "cpv_it": ";".join(c for c in cpvs if c.startswith(CPV_IT)),
        "cpv_relacionado": ";".join(c for c in cpvs if c.startswith(CPV_RELATED)),
        "palabras_clave": ";".join(sorted(words)),
    }


def amount_status(row, review):
    """Classify the budget without VAT and collect warnings for the reader.

    If the feed has no amount with VAT but it was checked by hand on the tender page
    (review column importe_con_iva_web), that value is copied into the row and labelled.
    """
    warnings = []
    web_vat = (review or {}).get("importe_con_iva_web", "")
    if not row["importe_con_iva"] and web_vat:
        row["importe_con_iva"] = web_vat
        warnings.append("importe con IVA tomado de la web de la licitación (no viene en el feed)")
    sin_iva = parse_amount(row["importe_sin_iva"])
    con_iva = parse_amount(row["importe_con_iva"])
    if row["baja_feed"]:
        warnings.append(f"dada de baja en el feed: {row['baja_feed']}")
    if sin_iva is None or sin_iva == 0:
        return "no_informado", warnings
    if sin_iva >= MAX_AMOUNT:
        # Rule chosen by Alvaro: the total decides, but a tender whose total is >= 70,000 and that
        # has some lot below 70,000 is not dropped automatically: it goes to manual review and,
        # at most, to "dudoso".
        lots = [parse_amount(a) for a in row["importes_lotes"].split(";")]
        cheap = [f"lote {i}: {a:.2f}" for i, a in enumerate(lots, 1) if a and a < MAX_AMOUNT]
        if cheap:
            warnings.append("total >= 70.000 pero con lotes < 70.000 (" + "; ".join(cheap) + ")")
            return "lote_bajo_70k", warnings
        return "supera_70k", warnings
    if con_iva is not None and con_iva >= MAX_AMOUNT:
        warnings.append("importe con IVA >= 70.000 (entra por el criterio sin IVA)")
    if con_iva is None:
        warnings.append("importe con IVA no disponible en el feed")
        if sin_iva * GENERAL_VAT >= MAX_AMOUNT:
            warnings.append("con IVA general (21 %) podría superar 70.000: comprobar en la web o el pliego")
    return "ok", warnings


def load_review():
    """Manual decisions keyed by id_feed. Missing file = nothing reviewed yet."""
    if not REVIEW_FILE.exists():
        return {}
    with open(REVIEW_FILE, encoding="utf-8-sig", newline="") as f:
        return {r["id_feed"]: r for r in csv.DictReader(f)}


def write_csv(path, rows, columns):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--date", default="2026-11-24", help="publication date, YYYY-MM-DD")
    args = parser.parse_args()

    with open(OUT / f"all_{args.date}.csv", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    columns = list(rows[0].keys()) + EXTRA_COLUMNS
    review = load_review()

    candidates, selected, borderline, excluded, pending = [], [], [], [], []
    for row in rows:
        row.update(signals(row))
        if not (row["cpv_it"] or row["cpv_relacionado"] or row["palabras_clave"]):
            continue  # no IT signal at all: not a candidate
        decision = review.get(row["id_feed"])
        status, warnings = amount_status(row, decision)
        row["estado_importe"] = status
        row["avisos"] = " | ".join(warnings)
        candidates.append(row)

        if status == "supera_70k":
            row.update(decision="excluir", motivo="importe sin IVA >= 70.000")
            excluded.append(row)
            continue

        if decision is None:
            pending.append(row)
            continue
        row.update(decision=decision["decision"], subcategoria=decision["subcategoria"], motivo=decision["motivo"])
        if status == "no_informado" and row["decision"] == "incluir":
            # we cannot claim it is below 70,000 if the amount is not in the feed
            row["decision"] = "dudoso"
            row["motivo"] += " | importe sin IVA no informado en el feed"
        if status == "lote_bajo_70k" and row["decision"] == "incluir":
            # the tender as a whole is above the limit; only some lot is below it
            row["decision"] = "dudoso"
            row["motivo"] += " | importe total >= 70.000; solo algún lote está por debajo"
        {"incluir": selected, "dudoso": borderline, "excluir": excluded}[row["decision"]].append(row)

    write_csv(OUT / "candidates.csv", candidates, columns)
    write_csv(OUT / "selected.csv", selected, columns)
    write_csv(OUT / "borderline.csv", borderline, columns)
    write_csv(OUT / "excluded.csv", excluded, columns)

    print(f"tenders read: {len(rows)}; with some IT signal: {len(candidates)}")
    print(f"selected: {len(selected)} | borderline: {len(borderline)} | excluded: {len(excluded)} "
          f"| pending manual review: {len(pending)}")
    for row in pending:
        print(f"  PENDING [{row['fuente']}] {row['expediente']} | {row['importe_sin_iva'] or '-'} | "
              f"cpv_it={row['cpv_it'] or '-'} rel={row['cpv_relacionado'] or '-'} "
              f"kw={row['palabras_clave'] or '-'} | {row['objeto'][:90]!r}")
        if row["avisos"]:
            print(f"      avisos: {row['avisos']}")


if __name__ == "__main__":
    main()
