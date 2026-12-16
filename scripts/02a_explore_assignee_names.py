"""Étape 2a – Explorer les variantes de noms de déposants (avant de définir la table de correspondance).

Lit g_assignee_disambiguated (sans le décompresser sur disque), garde les organisations dont le nom
ressemble aux 4 entreprises ou à leurs prédécesseurs connus, et compte les brevets distincts par variante.
Sortie : data/processed/assignee_name_candidates.csv (à relire avant de figer la table de correspondance).

Usage : python -I scripts/02a_explore_assignee_names.py
"""
import csv
import io
import re
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "raw" / "g_assignee_disambiguated.tsv.zip"
OUT = ROOT / "data" / "processed" / "assignee_name_candidates.csv"

# Motifs volontairement larges : on veut VOIR les variantes, pas encore décider.
PATTERN = re.compile(
    r"nxp|freescale|philips semicond|infineon|qimonda|st\s?microelectronics|stmicro|sgs[- ]thomson|"
    r"texas instrument|^\s*ti\b|burr[- ]brown",
    re.IGNORECASE,
)


def main():
    patents = defaultdict(set)
    ids = defaultdict(set)
    rows = 0
    with zipfile.ZipFile(SRC) as z, z.open(z.namelist()[0]) as raw:
        reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", newline=""), delimiter="\t")
        for row in reader:
            rows += 1
            name = row["disambig_assignee_organization"]
            if name and PATTERN.search(name):
                patents[name].add(row["patent_id"])
                ids[name].add(row["assignee_id"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["disambig_assignee_organization", "nb_patents_all_years", "nb_assignee_ids"])
        for name in sorted(patents, key=lambda n: -len(patents[n])):
            w.writerow([name, len(patents[name]), len(ids[name])])
    print(f"{rows:,} lignes lues, {len(patents)} variantes retenues -> {OUT}")


if __name__ == "__main__":
    main()
