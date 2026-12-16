"""Étape 8 – Exporter les données pour Tableau Public (qui ne se connecte pas à SQL Server).

Deux fichiers, qui reproduisent les vues SQL du schéma bi (mêmes colonnes, même grain) :
  tableau/data/patents.csv      une ligne par brevet   (= bi.fact_patent + année + date)
  tableau/data/patent_cpc.csv   une ligne par brevet et sous-classe CPC (= bi.bridge_patent_cpc + bi.dim_cpc)

Données publiques USPTO uniquement : aucune donnée de l'évaluation SIMULÉE n'est exportée ici.
Les chiffres des deux outils (Tableau et Power BI) doivent être identiques ; les écarts éventuels sont à documenter
dans docs/tableau_to_powerbi_migration.md.

Usage : python -I scripts/05_export_for_tableau.py
"""
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
OUT = ROOT / "tableau" / "data"

SECTIONS = {  # mêmes libellés que bi.dim_cpc
    "A": "A - Besoins courants de la vie",
    "B": "B - Techniques industrielles, transports",
    "C": "C - Chimie, métallurgie",
    "D": "D - Textiles, papier",
    "E": "E - Constructions fixes",
    "F": "F - Mécanique, éclairage, chauffage, armement",
    "G": "G - Physique",
    "H": "H - Électricité",
    "Y": "Y - Nouvelles technologies transversales",
}


def read(name):
    with open(PROC / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    patents = read("patent.csv")
    entreprise = {}
    for r in read("patent_assignee.csv"):
        entreprise.setdefault(r["patent_id"], set()).add(r["canonical_name"])
    multi = [p for p, s in entreprise.items() if len(s) > 1]
    if multi:
        raise SystemExit(f"{len(multi)} brevets rattachés à plusieurs entreprises : le grain « un brevet = une ligne » ne tient plus.")

    cites = Counter(r["cited_patent_id"] for r in read("citation.csv"))
    cpc_rows = read("patent_cpc.csv")
    n_cpc = Counter(r["patent_id"] for r in cpc_rows)

    with open(OUT / "patents.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["patent_id", "patent_date", "annee", "entreprise", "patent_title",
                    "nb_citations_recues", "nb_sous_classes_cpc"])
        for p in patents:
            pid = p["patent_id"]
            w.writerow([pid, p["patent_date"], int(p["patent_date"][:4]), next(iter(entreprise[pid])),
                        p["patent_title"], cites.get(pid, 0), n_cpc.get(pid, 0)])

    with open(OUT / "patent_cpc.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["patent_id", "cpc_subclass", "cpc_class", "cpc_section", "cpc_section_libelle"])
        for r in cpc_rows:
            w.writerow([r["patent_id"], r["cpc_subclass"], r["cpc_class"], r["cpc_section"],
                        SECTIONS.get(r["cpc_section"], "Autre")])

    print(f"patents.csv : {len(patents):,} lignes | patent_cpc.csv : {len(cpc_rows):,} lignes -> {OUT}")


if __name__ == "__main__":
    main()
