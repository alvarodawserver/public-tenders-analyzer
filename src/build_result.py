"""Build the final deliverable from the tender cards.

Reads only local files:
  - data/out/bloques/*.json   one card per selected tender (the 4 blocks, with sources)
  - data/out/selected.csv     to check that every selected tender has a card
  - data/out/borderline.csv   borderline tenders, listed at the end with link and reason

Writes:
  - data/out/resultado.csv    one row per tender (semicolon-separated, opens in Excel)
  - data/out/resultado.html   readable report with the scoring tables
  - data/out/resultado.pdf    the same report printed by Microsoft Edge in headless mode

Usage:
  python src/build_result.py            # CSV + HTML + PDF
  python src/build_result.py --no-pdf   # CSV + HTML only (print the HTML by hand)
"""

import argparse
import csv
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "out"
CARDS_DIR = OUT / "bloques"  # excluded cards live in bloques/excluidas/ and are ignored

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

# Summary of art. 85 RGLCAP (RD 1098/2001). Several pliegos only say "according to
# art. 85", so the report explains it once in an annex. This text comes from the
# regulation, not from any pliego, and the report says so.
ART85_RGLCAP = [
    "1 licitador: oferta más de 25 unidades porcentuales por debajo del presupuesto base de licitación.",
    "2 licitadores: oferta más de 20 unidades porcentuales por debajo de la otra oferta.",
    "3 licitadores: más de 10 unidades porcentuales por debajo de la media de las ofertas. Para la media se "
    "excluye la oferta más alta si supera la media en más de 10 unidades. En todo caso, una baja de más de "
    "25 unidades se considera desproporcionada.",
    "4 o más licitadores: más de 10 unidades porcentuales por debajo de la media. Si alguna oferta supera la "
    "media en más de 10 unidades, se calcula una media nueva sin ella; si quedan menos de 3 ofertas, la media "
    "nueva se hace con las 3 más bajas.",
]


# ---------------------------------------------------------------- loading

def load_cards():
    """Return the selected tender cards, sorted by closing date (soonest first)."""
    cards = []
    for path in sorted(CARDS_DIR.glob("*.json")):
        with open(path, encoding="utf-8") as f:
            card = json.load(f)
        card["_cierre_dt"] = parse_deadline(card["cierre"]["fecha_hora"]["valor"])
        cards.append(card)
    cards.sort(key=lambda c: c["_cierre_dt"])
    return cards


def parse_deadline(text):
    """Turn '09-12-2026, 23:59' (optionally with seconds) into a datetime."""
    m = re.match(r"(\d{2})-(\d{2})-(\d{4}), (\d{2}):(\d{2})", text)
    if not m:
        raise ValueError(f"Unexpected deadline format: {text!r}")
    day, month, year, hour, minute = map(int, m.groups())
    return datetime(year, month, day, hour, minute)


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def check_cards_match_selection(cards):
    """Every tender in selected.csv must have exactly one card, and vice versa."""
    selected = {row["expediente"] for row in read_csv(OUT / "selected.csv")}
    with_card = {c["expediente"] for c in cards}
    missing = selected - with_card
    extra = with_card - selected
    if missing or extra:
        sys.exit(f"Cards and selection differ. Without card: {sorted(missing)}. "
                 f"Card but not selected: {sorted(extra)}")


# ---------------------------------------------------------------- CSV

def baremo_summary(card):
    """'Precio (80); Memoria técnica (20)' — short version of the scoring table."""
    return "; ".join(f"{c['criterio']} ({c['puntos']})" for c in card["baremo"]["criterios"])


def write_csv(cards, path):
    pay = lambda c, key: c["cuanto_pagan"][key]["valor"]
    rows = []
    for c in cards:
        rows.append({
            "expediente": c["expediente"],
            "ref_organo": c.get("ref_organo", ""),
            "organo": c["organo"],
            "titulo": c["titulo"],
            "enlace": c["enlace"],
            "que_piden": c["que_piden"]["texto"],
            "importe_sin_iva": pay(c, "importe_sin_iva"),
            "importe_con_iva": pay(c, "importe_con_iva"),
            "valor_estimado": pay(c, "valor_estimado"),
            "duracion": pay(c, "duracion"),
            "prorrogas": pay(c, "prorrogas"),
            "forma_pago": pay(c, "forma_pago"),
            "baremo_total": c["baremo"]["total_puntos"],
            "baremo_criterios": baremo_summary(c),
            "formula_precio": c["baremo"]["formula_precio"]["texto"],
            "baja_anormal": c["baremo"]["baja_anormal"]["texto"],
            "cierre_fecha_hora": c["cierre"]["fecha_hora"]["valor"],
            "cierre_lugar": c["cierre"]["lugar"]["texto"],
        })
    # utf-8-sig adds a BOM so Excel detects the accents; ";" is the separator
    # Excel expects with Spanish regional settings.
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


# ---------------------------------------------------------------- HTML

def esc(text):
    return html.escape(str(text))


def src(text):
    """A source reference, shown small and grey under each value."""
    return f'<div class="src">Fuente: {esc(text)}</div>'


def link(url):
    return f'<a href="{esc(url)}">{esc(url)}</a>'


def fmt_eur(value):
    """'25200' -> '25.200,00 €' (Spanish number format)."""
    if not value:
        return "No informado"
    s = f"{float(value):,.2f}"  # 25,200.00
    return s.replace(",", "X").replace(".", ",").replace("X", ".") + " €"


def render_card(n, c):
    pay = c["cuanto_pagan"]
    bar = c["baremo"]
    cie = c["cierre"]
    ref = f' · Ref. del órgano: {esc(c["ref_organo"])}' if c.get("ref_organo") else ""

    pay_rows = "".join(
        f"<tr><th>{label}</th><td>{esc(pay[key]['valor'])}{src(pay[key]['fuente'])}</td></tr>"
        for label, key in [
            ("Importe sin IVA", "importe_sin_iva"),
            ("Importe con IVA", "importe_con_iva"),
            ("Valor estimado", "valor_estimado"),
            ("Duración", "duracion"),
            ("Prórrogas", "prorrogas"),
            ("Forma de pago", "forma_pago"),
        ]
    )
    crit_rows = "".join(
        f"<tr><td>{esc(x['criterio'])}</td><td class='pts'>{esc(x['puntos'])}</td><td>{esc(x['como'])}</td></tr>"
        for x in bar["criterios"]
    )
    check = cie["fecha_hora"].get("comprobacion")
    check_html = f"<p class='note'>Comprobación: {esc(check)}</p>" if check else ""
    notes = "".join(f"<li>{esc(x)}</li>" for x in c.get("notas", []))
    notes_html = f"<h3>Notas</h3><ul class='notes'>{notes}</ul>" if notes else ""
    docs = ", ".join(esc(d) for d in c.get("documentos", []))

    return f"""
<section class="card" id="t{n}">
  <h2>{n}. {esc(c['titulo'])}</h2>
  <table class="basic">
    <tr><th>Expediente</th><td>{esc(c['expediente'])}{ref}</td></tr>
    <tr><th>Órgano de contratación</th><td>{esc(c['organo'])}</td></tr>
    <tr><th>Enlace</th><td class="url">{link(c['enlace'])}</td></tr>
    <tr><th>Documentos leídos</th><td class="small">{docs}</td></tr>
  </table>

  <h3>Qué piden</h3>
  <p>{esc(c['que_piden']['texto'])}</p>
  {src(c['que_piden']['fuente'])}

  <h3>Cuánto pagan</h3>
  <table class="kv">{pay_rows}</table>

  <h3>Baremo · {esc(bar['total_puntos'])}</h3>
  <table class="baremo">
    <tr><th>Criterio</th><th>Puntos</th><th>Cómo se calcula</th></tr>
    {crit_rows}
  </table>
  <p><b>Fórmula del precio:</b> {esc(bar['formula_precio']['texto'])}</p>
  {src(bar['formula_precio']['fuente'])}
  <p><b>Baja temeraria / oferta anormal:</b> {esc(bar['baja_anormal']['texto'])}</p>
  {src(bar['baja_anormal']['fuente'])}

  <h3>Cierre</h3>
  <table class="kv">
    <tr><th>Fecha y hora</th><td><b>{esc(cie['fecha_hora']['valor'])}</b>{src(cie['fecha_hora']['fuente'])}</td></tr>
    <tr><th>Dónde se presenta</th><td>{esc(cie['lugar']['texto'])}{src(cie['lugar']['fuente'])}</td></tr>
    <tr><th>Regla del pliego</th><td>{esc(cie['plazo_pliego']['texto'])}{src(cie['plazo_pliego']['fuente'])}</td></tr>
  </table>
  {check_html}
  {notes_html}
</section>"""


def render_summary(cards):
    rows = "".join(
        f"<tr><td>{n}</td><td><a href='#t{n}'>{esc(c['expediente'])}</a></td><td>{esc(c['organo'])}</td>"
        f"<td>{esc(c['titulo'])}</td><td class='num'>{esc(short_amount(c, 'importe_sin_iva'))}</td>"
        f"<td class='num'>{esc(short_amount(c, 'importe_con_iva'))}</td>"
        f"<td class='num'>{esc(c['cierre']['fecha_hora']['valor'])}</td></tr>"
        for n, c in enumerate(cards, 1)
    )
    return f"""
<table class="summary">
  <tr><th>#</th><th>Expediente</th><th>Órgano</th><th>Título</th><th>Sin IVA</th><th>Con IVA</th><th>Cierre</th></tr>
  {rows}
</table>"""


def short_amount(card, key):
    """Only the amount, without the explanation in brackets: '33.600,00 € (30.000 ...)' -> '33.600,00 €'."""
    return card["cuanto_pagan"][key]["valor"].split(" (")[0]


def render_borderline(rows):
    # A list rather than a table: long URLs need the full page width to stay readable.
    body = "".join(
        f"<li><b>{esc(r['expediente'])}</b> · {esc(r['organo'])} · {esc(fmt_eur(r['importe_sin_iva']))} sin IVA"
        f"<br>{esc(r['objeto'])}"
        f"<br><i>Por qué es dudosa:</i> {esc(r['motivo'])}"
        f"<br><span class='url'>{link(r['enlace'])}</span></li>"
        for r in rows
    )
    return f"""
<section class="annex">
  <h2>Casos dudosos (para revisión humana)</h2>
  <p>No forman parte del resultado. Son de menos de 70.000 € y tienen parte informática, pero mezclan equipos
  y software, así que no está claro que sean «desarrollo web, software o IA». Se listan para que no se pierdan,
  sin ficha completa.</p>
  <ul class="borderline">{body}</ul>
</section>"""


CSS = """
@page { size: A4; margin: 14mm 13mm; }
body { font-family: "Segoe UI", Arial, sans-serif; font-size: 10pt; color: #1a1a1a; line-height: 1.35; }
h1 { font-size: 18pt; margin: 0 0 4px; }
h2 { font-size: 13pt; margin: 0 0 8px; border-bottom: 2px solid #1f4e79; padding-bottom: 3px; color: #1f4e79; }
h3 { font-size: 11pt; margin: 14px 0 4px; color: #1f4e79; }
p { margin: 4px 0; }
a { color: #1f4e79; }
table { border-collapse: collapse; width: 100%; margin: 4px 0; }
th, td { border: 1px solid #c8c8c8; padding: 4px 6px; vertical-align: top; text-align: left; }
th { background: #eef3f8; }
table.kv th, table.basic th { width: 22%; }
td.pts { text-align: center; white-space: nowrap; font-weight: bold; }
td.num { white-space: nowrap; }
td.url, .url a { word-break: break-all; font-size: 8pt; }
table.summary { font-size: 8.5pt; }
.src { color: #6b6b6b; font-size: 7.5pt; margin-top: 2px; }
.small { font-size: 8.5pt; }
.note { font-size: 8.5pt; color: #444; }
ul.notes { font-size: 9pt; margin: 2px 0; }
ul.borderline li { margin-bottom: 10px; page-break-inside: avoid; }
.card, .annex { page-break-before: always; }
tr { page-break-inside: avoid; }
.meta { color: #444; font-size: 9pt; }
"""


def render_html(cards, borderline):
    generated = datetime.now().strftime("%d-%m-%Y %H:%M")
    cards_html = "".join(render_card(n, c) for n, c in enumerate(cards, 1))
    art85 = "".join(f"<li>{esc(x)}</li>" for x in ART85_RGLCAP)
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>Licitaciones TI publicadas el 24-11-2026 por debajo de 70.000 €</title>
<style>{CSS}</style>
</head>
<body>
<h1>Licitaciones de desarrollo web, software e IA publicadas el 24-11-2026 (menos de 70.000 €)</h1>
<p class="meta">Generado el {generated}. Origen de los datos: Ministerio de Hacienda, Plataforma de Contratación del
Sector Público (datos abiertos de sindicación, ficheros de noviembre de 2026: licitaciones de perfiles del
contratante y de plataformas agregadas, sin contratos menores). Los pliegos (PCAP/PPT) se descargaron a mano
desde la plataforma de cada licitación.</p>

<h3>Criterios usados</h3>
<ul>
  <li><b>Fecha:</b> primera publicación del anuncio de licitación en el perfil del contratante el 24-11-2026.</li>
  <li><b>Importe:</b> presupuesto base de licitación <b>sin IVA</b> inferior a 70.000 €. Se dan los dos importes,
  y algunas superan los 70.000 € con IVA (se indica en su ficha).</li>
  <li><b>Temática:</b> CPV informáticos (familias 72 y 48) más palabras clave en el título y el objeto, con una
  revisión manual de cada candidata. Entran las licencias y suscripciones de software; se excluyen el hardware y
  las telecomunicaciones.</li>
  <li><b>Cómo leer las fichas:</b> cada dato lleva debajo, en gris, el documento, apartado y página de donde
  sale. Todos los datos se encontraron en los pliegos; cuando un dato viene del anuncio oficial y no del pliego
  (sobre todo la fecha de cierre, porque muchos pliegos solo dan una regla), la fuente lo indica.</li>
</ul>

<h3>Resumen: {len(cards)} licitaciones, ordenadas por fecha de cierre</h3>
{render_summary(cards)}

{cards_html}

<section class="annex">
  <h2>Anexo: baja temeraria según el art. 85 del RGLCAP</h2>
  <p>Varios pliegos no fijan umbrales propios y remiten al artículo 85 del Reglamento General de la Ley de
  Contratos de las Administraciones Públicas (RD 1098/2001). Resumen de la norma (no de los pliegos): una
  oferta se presume anormal cuando, según el número de licitadores, queda por debajo de estos umbrales.</p>
  <ul>{art85}</ul>
</section>

{render_borderline(borderline)}
</body>
</html>"""


# ---------------------------------------------------------------- PDF

def find_edge():
    for candidate in [shutil.which("msedge"), *EDGE_CANDIDATES]:
        if candidate and Path(candidate).exists():
            return candidate
    return None


def print_pdf(html_path, pdf_path):
    """Print the HTML to PDF with Edge in headless mode (no window, no new dependency)."""
    edge = find_edge()
    if not edge:
        print("Microsoft Edge not found: open the HTML in a browser and use Print > Save as PDF.")
        return False
    # A throwaway profile, so Edge does not hand the job to a window that is already open.
    with tempfile.TemporaryDirectory() as profile:
        cmd = [
            edge,
            "--headless",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--user-data-dir={profile}",
            f"--print-to-pdf={pdf_path}",
            html_path.as_uri(),  # file:///C:/Users/%C3%81lvaro/...: the accent is URL-encoded
        ]
        subprocess.run(cmd, check=False, timeout=120,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return pdf_path.exists()


# ---------------------------------------------------------------- main

def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-pdf", action="store_true", help="skip the PDF step")
    args = parser.parse_args()

    cards = load_cards()
    check_cards_match_selection(cards)
    borderline = read_csv(OUT / "borderline.csv")

    csv_path = OUT / "resultado.csv"
    html_path = OUT / "resultado.html"
    pdf_path = OUT / "resultado.pdf"

    write_csv(cards, csv_path)
    html_path.write_text(render_html(cards, borderline), encoding="utf-8")
    print(f"{len(cards)} tenders and {len(borderline)} borderline cases")
    print(f"CSV : {csv_path}")
    print(f"HTML: {html_path}")

    if not args.no_pdf:
        if pdf_path.exists():
            pdf_path.unlink()  # so a stale PDF never passes for a new one
        if print_pdf(html_path, pdf_path):
            print(f"PDF : {pdf_path}")
        else:
            print("PDF was not created (see message above).")


if __name__ == "__main__":
    main()
