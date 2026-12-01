"""Build a CSV with every tender first published on a given date, from the PLACSP open-data ZIPs.

The ZIPs are downloaded by hand (robots.txt forbids automated access) and read here without
extracting them. XML paths follow the official syndication specification (v. 17/09/2024);
see NOTES.md for the section and page of each one.

Usage:
    python src/parse_feed.py                 # defaults: 2026-11-24, both ZIPs in data/raw/
    python src/parse_feed.py --date 2026-11-25
"""
import argparse
import csv
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "out"

# Source label -> ZIP file (monthly package, November 2026)
SOURCES = {
    "placsp": RAW / "licitacionesPerfilesContratanteCompleto3_202611.zip",
    "agregadas": RAW / "PlataformasAgregadasSinMenores_202611.zip",
}

NS = {
    "a": "http://www.w3.org/2005/Atom",
    "at": "http://purl.org/atompub/tombstones/1.0",
    "cbc": "urn:dgpe:names:draft:codice:schema:xsd:CommonBasicComponents-2",
    "cac": "urn:dgpe:names:draft:codice:schema:xsd:CommonAggregateComponents-2",
    "cbcx": "urn:dgpe:names:draft:codice-place-ext:schema:xsd:CommonBasicComponents-2",
    "cacx": "urn:dgpe:names:draft:codice-place-ext:schema:xsd:CommonAggregateComponents-2",
}

PP = "cac:ProcurementProject"
# Human-facing columns first. `id_feed` (entry/id) looks like a URL but is only an identifier:
# opening it in a browser fails, so it goes at the end with the other technical columns.
COLUMNS = [
    "fuente", "expediente", "enlace", "estado", "organo", "objeto", "tipo_contrato", "procedimiento",
    "cpv", "importe_sin_iva", "importe_con_iva", "valor_estimado",
    "num_lotes", "importes_lotes", "cpv_lotes", "fecha_publicacion",
    "fin_plazo_fecha", "fin_plazo_hora", "pcap_url", "ppt_url", "baja_feed", "updated", "id_feed",
]


def txt(node, path):
    """Stripped text of the first element matching path under node, or '' if missing."""
    el = node.find(path, NS)
    return el.text.strip() if el is not None and el.text else ""


def first_cn_date(cfs):
    """Publication date of the tender: earliest contract notice (DOC_CN) in 'Perfil del contratante'.

    The notice is republished in the profile every time it is corrected, so we take the earliest
    date. If there is no DOC_CN in the profile, fall back to the earliest DOC_CN in any medium.
    """
    perfil, other = [], []
    for vni in cfs.findall("cacx:ValidNoticeInfo", NS):
        if txt(vni, "cbcx:NoticeTypeCode") != "DOC_CN":
            continue
        for aps in vni.findall("cacx:AdditionalPublicationStatus", NS):
            dates = [d.text.strip() for d in aps.findall(
                "cacx:AdditionalPublicationDocumentReference/cbc:IssueDate", NS) if d.text]
            if txt(aps, "cbcx:PublicationMediaName").lower() == "perfil del contratante":
                perfil += dates
            else:
                other += dates
    if perfil:
        return min(perfil)
    return min(other) if other else ""


def lot_info(cfs):
    """Lots of the tender (spec §4.11): count, budget without VAT of each lot, and their CPV codes.

    Each lot has its own cac:ProcurementProject inside cac:ProcurementProjectLot. Some tenders
    only put their CPV codes inside the lots, so ignoring lots hides them from the filter.
    """
    lots = cfs.findall("cac:ProcurementProjectLot", NS)
    amounts = [txt(lot, f"{PP}/cac:BudgetAmount/cbc:TaxExclusiveAmount") for lot in lots]
    cpvs = []
    for lot in lots:
        for c in lot.findall(f"{PP}/cac:RequiredCommodityClassification/cbc:ItemClassificationCode", NS):
            if c.text and c.text.strip() not in cpvs:
                cpvs.append(c.text.strip())
    return {
        "num_lotes": str(len(lots)) if lots else "",
        "importes_lotes": ";".join(amounts),  # same order as the lots; '' where a lot has no amount
        "cpv_lotes": ";".join(cpvs),
    }


def to_row(source, entry, cfs, pub_date):
    """Flatten one <entry> into a CSV row (amounts kept as the original text)."""
    budget = f"{PP}/cac:BudgetAmount"
    deadline = "cac:TenderingProcess/cac:TenderSubmissionDeadlinePeriod"
    link = entry.find("a:link", NS)
    return {
        **lot_info(cfs),
        "fuente": source,
        "id_feed": txt(entry, "a:id"),
        "expediente": txt(cfs, "cbc:ContractFolderID"),
        "estado": txt(cfs, "cbcx:ContractFolderStatusCode"),
        "organo": txt(cfs, "cacx:LocatedContractingParty/cac:Party/cac:PartyName/cbc:Name"),
        "objeto": txt(cfs, f"{PP}/cbc:Name") or txt(entry, "a:title"),
        "tipo_contrato": txt(cfs, f"{PP}/cbc:TypeCode"),
        "procedimiento": txt(cfs, "cac:TenderingProcess/cbc:ProcedureCode"),
        "cpv": ";".join(c.text.strip() for c in cfs.findall(
            f"{PP}/cac:RequiredCommodityClassification/cbc:ItemClassificationCode", NS) if c.text),
        "importe_sin_iva": txt(cfs, f"{budget}/cbc:TaxExclusiveAmount"),
        "importe_con_iva": txt(cfs, f"{budget}/cbc:TotalAmount"),
        "valor_estimado": txt(cfs, f"{budget}/cbc:EstimatedOverallContractAmount"),
        "fecha_publicacion": pub_date,
        "fin_plazo_fecha": txt(cfs, f"{deadline}/cbc:EndDate"),
        "fin_plazo_hora": txt(cfs, f"{deadline}/cbc:EndTime"),
        "pcap_url": txt(cfs, "cac:LegalDocumentReference/cac:Attachment/cac:ExternalReference/cbc:URI"),
        "ppt_url": txt(cfs, "cac:TechnicalDocumentReference/cac:Attachment/cac:ExternalReference/cbc:URI"),
        "enlace": link.get("href", "") if link is not None else "",
        "updated": txt(entry, "a:updated"),
        "baja_feed": "",
    }


def parse_zip(source, zip_path, date):
    """Return {id_feed: row} with the newest version of each tender first published on `date`,
    plus {id_feed: (when, type)} for every deleted-entry found in the ZIP."""
    rows, deleted = {}, {}
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            root = ET.fromstring(z.read(name))
            for de in root.findall("at:deleted-entry", NS):
                comment = de.find("at:comment", NS)
                kind = comment.get("type", "") if comment is not None else ""
                ref, when = de.get("ref", ""), de.get("when", "")
                if ref not in deleted or when > deleted[ref][0]:
                    deleted[ref] = (when, kind)
            for entry in root.findall("a:entry", NS):
                cfs = entry.find("cacx:ContractFolderStatus", NS)
                if cfs is None:
                    continue
                pub_date = first_cn_date(cfs)
                if pub_date != date:
                    continue
                row = to_row(source, entry, cfs, pub_date)
                old = rows.get(row["id_feed"])
                if old is None or row["updated"] > old["updated"]:
                    rows[row["id_feed"]] = row
    return rows, deleted


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--date", default="2026-11-24", help="publication date, YYYY-MM-DD")
    args = parser.parse_args()

    all_rows = []
    for source, zip_path in SOURCES.items():
        if not zip_path.exists():
            raise SystemExit(f"Missing {zip_path}. Download it by hand (see NOTES.md).")
        rows, deleted = parse_zip(source, zip_path, args.date)
        # Mark tenders withdrawn from the feed after their latest version (ANULADA / CERRADA).
        # Timestamps share the same format and time zone, so comparing the strings is enough.
        for row in rows.values():
            when, kind = deleted.get(row["id_feed"], ("", ""))
            if when and when > row["updated"]:
                row["baja_feed"] = f"{kind} {when}"
        print(f"{source}: {len(rows)} tenders first published on {args.date} "
              f"({sum(1 for r in rows.values() if r['baja_feed'])} later withdrawn from the feed)")
        all_rows += sorted(rows.values(), key=lambda r: (r["organo"], r["expediente"]))

    OUT.mkdir(parents=True, exist_ok=True)
    out_file = OUT / f"all_{args.date}.csv"
    # utf-8-sig adds a BOM so Excel shows accents correctly
    with open(out_file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"total: {len(all_rows)} rows -> {out_file.relative_to(ROOT)}")
    with_lots = [r for r in all_rows if r["num_lotes"]]
    extra_cpv = sum(1 for r in with_lots
                    if set(r["cpv_lotes"].split(";")) - set(r["cpv"].split(";")) - {""})
    print(f"with lots: {len(with_lots)} (of them, {extra_cpv} have CPV codes that appear only inside the lots)")


if __name__ == "__main__":
    main()
