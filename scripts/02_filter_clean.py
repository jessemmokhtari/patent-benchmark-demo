"""Étape 2 – Filtrer et nettoyer les données PatentsView (pas de pandas : csv + zipfile).

Règles (validées) :
- déposants : seules les variantes marquées d'un nom canonique dans data/reference/assignee_name_mapping.csv ;
- brevets : patent_type = utility, withdrawn = 0, date d'octroi entre 2015-01-01 et 2024-12-31 ;
- CPC : niveau section / classe / sous-classe (ex. H01L), sans le groupe ; doublons supprimés ;
- citations : seulement celles dont le brevet CITÉ est dans notre ensemble (= citations reçues).

Entrées  : data/raw/*.tsv.zip     Sorties : data/processed/*.csv + filter_summary.txt

Usage : python -I scripts/02_filter_clean.py
"""
import csv
import datetime as dt
import io
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
MAPPING = ROOT / "data" / "reference" / "assignee_name_mapping.csv"

DATE_MIN = dt.date(2015, 1, 1)
DATE_MAX = dt.date(2024, 12, 31)
KEPT_TYPE = "utility"

summary = []
T0 = time.time()


def log(msg):
    line = f"[{time.time() - T0:6.0f}s] {msg}"
    print(line, flush=True)
    summary.append(line)


def open_tsv(name):
    z = zipfile.ZipFile(RAW / f"{name}.tsv.zip")
    return z.open(z.namelist()[0])


def dict_reader(name):
    return csv.DictReader(io.TextIOWrapper(open_tsv(name), encoding="utf-8", newline=""), delimiter="\t")


def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def load_mapping():
    with open(MAPPING, encoding="utf-8", newline="") as f:
        return {r["disambig_assignee_organization"]: r["canonical_name"]
                for r in csv.DictReader(f) if r["canonical_name"] != "(exclu)"}


def step_assignees(mapping):
    """Déposants des 4 entreprises (toutes années, on filtre la période ensuite via g_patent)."""
    rows, n = {}, 0
    for r in dict_reader("g_assignee_disambiguated"):
        n += 1
        canon = mapping.get(r["disambig_assignee_organization"])
        if canon:
            key = (r["patent_id"], r["assignee_id"])
            rows.setdefault(key, (r["patent_id"], r["assignee_id"], r["assignee_sequence"],
                                  r["disambig_assignee_organization"], canon))
    log(f"g_assignee_disambiguated : {n:,} lignes lues, {len(rows):,} liens brevet-déposant retenus")
    return list(rows.values())


def step_patents(candidate_ids):
    kept, n, bad_date, wrong_type, withdrawn, out_period, dupes = {}, 0, 0, 0, 0, 0, 0
    for r in dict_reader("g_patent"):
        n += 1
        pid = r["patent_id"]
        if pid not in candidate_ids:
            continue
        if r["patent_type"] != KEPT_TYPE:
            wrong_type += 1
            continue
        if r["withdrawn"] != "0":
            withdrawn += 1
            continue
        try:
            d = dt.date.fromisoformat(r["patent_date"])
        except ValueError:
            bad_date += 1
            continue
        if not (DATE_MIN <= d <= DATE_MAX):
            out_period += 1
            continue
        if pid in kept:
            dupes += 1
            continue
        kept[pid] = (pid, r["patent_type"], d.isoformat(), r["patent_title"].strip())
    log(f"g_patent : {n:,} lignes lues ; candidats écartés : {wrong_type:,} hors type '{KEPT_TYPE}', "
        f"{withdrawn:,} retirés, {out_period:,} hors période, {bad_date:,} date invalide, {dupes:,} doublons")
    log(f"g_patent : {len(kept):,} brevets retenus ({DATE_MIN} -> {DATE_MAX})")
    return kept


def step_cpc(patent_ids):
    """Lecture rapide en octets (fichier de 3,2 Go) : patent_id est le 1er champ."""
    agg, n = {}, 0
    with open_tsv("g_cpc_current") as f:
        f.readline()
        for line in f:
            n += 1
            parts = line.split(b"\t")
            pid = parts[0].strip(b'"').decode()
            if pid not in patent_ids:
                continue
            key = (pid, parts[2].strip(b'"').decode(), parts[3].strip(b'"').decode(), parts[4].strip(b'"').decode())
            inventional = parts[6].strip().strip(b'"') == b"inventional"
            agg[key] = agg.get(key, False) or inventional
            if n % 20_000_000 == 0:
                log(f"  cpc : {n:,} lignes parcourues")
    log(f"g_cpc_current : {n:,} lignes lues, {len(agg):,} lignes (brevet, section, classe, sous-classe) distinctes")
    return [(*k, 1 if v else 0) for k, v in agg.items()]


def step_citations(patent_ids):
    """Citations REÇUES : le brevet cité (3e champ) est dans notre ensemble. Lecture rapide en octets."""
    rows, n = set(), 0
    with open_tsv("g_us_patent_citation") as f:
        f.readline()
        for line in f:
            n += 1
            parts = line.split(b"\t", 3)
            cited = parts[2].strip(b'"').decode()
            if cited in patent_ids:
                rows.add((parts[0].strip(b'"').decode(), cited))
            if n % 25_000_000 == 0:
                log(f"  citations : {n:,} lignes parcourues, {len(rows):,} retenues")
    log(f"g_us_patent_citation : {n:,} lignes lues, {len(rows):,} citations reçues distinctes retenues")
    return sorted(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    mapping = load_mapping()
    log(f"Table de correspondance : {len(mapping)} variantes retenues -> "
        f"{sorted(set(mapping.values()))}")

    assignees = step_assignees(mapping)
    patents = step_patents({a[0] for a in assignees})
    patent_ids = set(patents)

    assignees = [a for a in assignees if a[0] in patent_ids]
    write_csv(OUT / "patent.csv", ["patent_id", "patent_type", "patent_date", "patent_title"], patents.values())
    write_csv(OUT / "patent_assignee.csv",
              ["patent_id", "assignee_id", "assignee_sequence", "raw_name", "canonical_name"], assignees)
    dim = {(a[1], a[3], a[4]) for a in assignees}
    write_csv(OUT / "assignee.csv", ["assignee_id", "raw_name", "canonical_name"], sorted(dim))
    log(f"Écrit patent.csv ({len(patents):,}), patent_assignee.csv ({len(assignees):,}), assignee.csv ({len(dim):,})")

    cpc = step_cpc(patent_ids)
    write_csv(OUT / "patent_cpc.csv",
              ["patent_id", "cpc_section", "cpc_class", "cpc_subclass", "has_inventional"], cpc)

    cit = step_citations(patent_ids)
    write_csv(OUT / "citation.csv", ["citing_patent_id", "cited_patent_id"], cit)

    # Contrôles rapides, repris dans docs/data_quality_report.md
    by_company = {}
    for pid, _, _, _, canon in assignees:
        by_company.setdefault(canon, set()).add(pid)
    log("Brevets distincts par entreprise (échantillon public, 2015-2024, utility) : "
        + ", ".join(f"{k}={len(v):,}" for k, v in sorted(by_company.items())))
    multi = sum(1 for pid in patent_ids if sum(pid in v for v in by_company.values()) > 1)
    log(f"Brevets rattachés à plusieurs entreprises du benchmark : {multi:,}")
    no_cpc = patent_ids - {c[0] for c in cpc}
    log(f"Brevets sans CPC : {len(no_cpc):,}")
    (OUT / "filter_summary.txt").write_text("\n".join(summary) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
