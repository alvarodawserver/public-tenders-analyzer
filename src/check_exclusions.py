"""Look for false negatives: tenders the filter never considered that might still be about software.

filter.py only looks at tenders with a strong signal (IT CPV or specific keywords). This script takes
the rest (non-candidates with a budget below 70,000 EUR, or with no budget) and throws a deliberately
WIDE net over them: generic words and nearby CPV divisions that were too noisy for the filter. It
decides nothing: it writes a list to be reviewed by hand, plus a fixed random sample to check on the
tender web pages.

Input:  data/out/all_<date>.csv, data/out/candidates.csv
Output: data/out/revision_exclusiones.csv

Usage:
    python src/check_exclusions.py
    python src/check_exclusions.py --date 2026-11-24 --sample 10
"""
import argparse
import csv
import random
import re
from collections import Counter

from filter import MAX_AMOUNT, OUT, parse_amount, write_csv

# Wide net: each entry is (label, pattern). Generic on purpose: noise is fine here, a miss is not.
# Spanish, Catalan and Galician forms, because the aggregated feed mixes regional languages.
WIDE_WORDS = [
    ("informatica", r"inform[aàá]tic"),
    ("digital", r"digital"),
    ("tecnologia", r"tecnol[oòó]xi|tecnol[oòó]gi"),
    ("licencia", r"licen[cz]i|llic[eè]nci"),
    ("plataforma", r"plataforma"),
    ("programa", r"programa|programari"),
    ("datos", r"\bdatos\b|\bdades\b|base de datos|bases de dades"),
    ("sistema", r"sistema"),
    ("telematica", r"telem[aàá]tic"),
    ("ciber", r"ciber"),
    ("electronico", r"electr[oòó]nic"),
    ("online", r"online|en l[ií]nea|virtual"),
    ("documental", r"documental"),
    ("aplicacion", r"aplicaci|aplicaci[oó]|aplicativ"),
    ("ordenador_servidor", r"ordenador|ordinador|servidor"),
    ("red_internet", r"\bred(es)?\b|\bxarxa|internet|wifi|fibra"),
    ("nube_hosting", r"\bnube\b|cloud|n[uú]vol|hosting|alojamiento web|dominio"),
    ("automatizacion", r"automatiz|automatitz|rob[oò]tic"),
    ("inteligencia", r"intel[·.l]*lig[eè]ncia|intelixencia|inteligen"),
    ("portal_app", r"portal|\bapps?\b|m[oò]vil"),
    ("soporte_mantenimiento_ti", r"soporte t[eé]cnico|suport t[eè]cnic|helpdesk|centro de atenci[oó]n"),
    ("suscripcion", r"suscrip|subscrip"),
    ("sig_gis", r"\bSIG\b|\bGIS\b|geogr[aàá]fic|cartogr"),
    ("formacion_online", r"e-learning|teleformaci|formaci[oó] en l[ií]nia|formaci[oó]n online"),
]
WIDE_WORDS_RE = [(label, re.compile(p, re.IGNORECASE)) for label, p in WIDE_WORDS]

# Nearby CPV divisions (first two digits): IT equipment (30), radio/TV/telecom equipment (32),
# software (48), repair and maintenance (50), installation (51), telecom services (64),
# IT services (72), business services incl. research and marketing (79), education (80).
WIDE_CPV = ("30", "32", "48", "50", "51", "64", "72", "79", "80")

SAMPLE_SEED = 24112026  # fixed seed: the same sample comes out every time, so it can be repeated

COLUMNS = ["fuente", "expediente", "organo", "importe_sin_iva", "cpv_todos", "red_palabras", "red_cpv",
           "muestra", "objeto", "enlace"]


def wide_net(row):
    """Labels of the wide-net words and CPV codes that match one tender."""
    words = [label for label, rx in WIDE_WORDS_RE if rx.search(row["objeto"])]
    cpvs = [c for c in row["cpv_todos"].split(";") if c.startswith(WIDE_CPV)]
    return words, cpvs


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--date", default="2026-11-24", help="publication date, YYYY-MM-DD")
    parser.add_argument("--sample", type=int, default=10, help="size of the random sample to check on the web")
    args = parser.parse_args()

    with open(OUT / f"all_{args.date}.csv", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    with open(OUT / "candidates.csv", encoding="utf-8-sig", newline="") as f:
        candidate_ids = {r["id_feed"] for r in csv.DictReader(f)}

    # Non-candidates whose budget is below 70,000 or missing (0 / empty = not informed, also reviewed)
    pool = []
    for row in rows:
        if row["id_feed"] in candidate_ids:
            continue
        amount = parse_amount(row["importe_sin_iva"])
        if amount is not None and amount >= MAX_AMOUNT:
            continue
        cpvs = []
        for c in row["cpv"].split(";") + row["cpv_lotes"].split(";"):
            if c and c not in cpvs:
                cpvs.append(c)
        row["cpv_todos"] = ";".join(cpvs)
        pool.append(row)

    sample_ids = {r["id_feed"] for r in random.Random(SAMPLE_SEED).sample(pool, min(args.sample, len(pool)))}

    word_counter, hits = Counter(), []
    for row in pool:
        words, cpvs = wide_net(row)
        row["red_palabras"] = ";".join(words)
        row["red_cpv"] = ";".join(cpvs)
        row["muestra"] = "si" if row["id_feed"] in sample_ids else ""
        word_counter.update(words)
        if words or cpvs:
            hits.append(row)

    # Hits first, then the sample, then the rest: the whole pool is written so it can all be read
    pool.sort(key=lambda r: (not (r["red_palabras"] or r["red_cpv"]), r["muestra"] != "si", r["expediente"]))
    write_csv(OUT / "revision_exclusiones.csv", pool, COLUMNS)

    print(f"non-candidates below 70,000 or without amount: {len(pool)}")
    print(f"caught by the wide net: {len(hits)} (words: {sum(1 for r in hits if r['red_palabras'])}, "
          f"CPV: {sum(1 for r in hits if r['red_cpv'])})")
    print("hits per word:", ", ".join(f"{w}={n}" for w, n in word_counter.most_common()))
    print("\n--- caught by the wide net ---")
    for r in hits:
        print(f"  {r['expediente'][:28]:28} {r['importe_sin_iva'] or '-':>10} "
              f"w={r['red_palabras'] or '-'} cpv={r['red_cpv'] or '-'} | {r['objeto'][:80]!r}")
    print(f"\n--- random sample to check on the web (seed {SAMPLE_SEED}) ---")
    for r in pool:
        if r["muestra"]:
            print(f"  {r['expediente'][:28]:28} {r['importe_sin_iva'] or '-':>10} | {r['objeto'][:70]!r}\n"
                  f"      {r['enlace']}")
    print(f"\nfull list -> data/out/revision_exclusiones.csv")


if __name__ == "__main__":
    main()
