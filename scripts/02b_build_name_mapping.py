"""Étape 2b – Construire la table de correspondance des noms de déposants (à relire et valider).

Entrée  : data/processed/assignee_name_candidates.csv (produit par 02a)
Sortie  : data/reference/assignee_name_mapping.csv  (VERSIONNÉE dans Git : c'est la règle de référence)

Chaque variante a une décision explicite : un nom canonique (NXP, Infineon, STMicroelectronics,
Texas Instruments) ou « (exclu) », avec la raison. Les règles sont appliquées dans l'ordre :
les exclusions d'abord (faux positifs et entités distinctes), puis les inclusions.
Après relecture, on peut corriger le CSV à la main : 02_filter_clean.py lit ce fichier tel quel.

Usage : python -I scripts/02b_build_name_mapping.py
"""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "processed" / "assignee_name_candidates.csv"
OUT = ROOT / "data" / "reference" / "assignee_name_mapping.csv"

# (motif, raison) – premier motif qui correspond = décision « exclu ».
EXCLUDE = [
    (r"inxpect|inxpar|tuitionxpress|inxpo\b", "faux positif (nom sans lien avec NXP)"),
    (r"datang nxp", "coentreprise distincte (Datang NXP)"),
    (r"nxp aeronautics", "entité sans lien avec NXP Semiconductors"),
    (r"qimonda", "société distincte (scindée d'Infineon en 2006)"),
    (r"burr-brown", "filiale rachetée (2000), nom propre : exclue par prudence"),
    (r"^ti[\s\-&]", "faux positif « TI » (TI Group / TI Automotive / autres), pas Texas Instruments"),
]

# (motif, nom canonique, raison)
INCLUDE = [
    (r"nxp", "NXP", "entité NXP"),
    (r"freescale", "NXP", "Freescale, racheté par NXP fin 2015"),
    (r"philips semicond", "NXP", "Philips Semiconductors, ancêtre de NXP (2006)"),
    (r"infineon", "Infineon", "entité Infineon (y compris fautes de frappe)"),
    (r"stmicro|sgs-thomson", "STMicroelectronics", "entité STMicroelectronics (y compris SGS-Thomson, ancien nom, et fautes de frappe)"),
    (r"texas instrument", "Texas Instruments", "entité Texas Instruments"),
]


def decide(name):
    low = name.lower()
    for pattern, reason in EXCLUDE:
        if re.search(pattern, low):
            return "(exclu)", reason
    for pattern, canonical, reason in INCLUDE:
        if re.search(pattern, low):
            return canonical, reason
    return "(exclu)", "aucun motif ne correspond"


def main():
    with open(SRC, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    counts = {}
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["disambig_assignee_organization", "canonical_name", "reason", "nb_patents_all_years"])
        for r in rows:
            canonical, reason = decide(r["disambig_assignee_organization"])
            w.writerow([r["disambig_assignee_organization"], canonical, reason, r["nb_patents_all_years"]])
            counts[canonical] = counts.get(canonical, 0) + 1
    print(f"{len(rows)} variantes -> {OUT}")
    for k, v in sorted(counts.items()):
        print(f"  {k}: {v} variantes")


if __name__ == "__main__":
    main()
