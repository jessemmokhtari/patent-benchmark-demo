"""Étape 3 bis – Générer l'évaluation interne SIMULÉE (démonstration de la méthode de croisement).

*** TOUTES LES DONNÉES PRODUITES ICI SONT SIMULÉES. ***
Ce ne sont PAS des évaluations réelles, et elles ne décrivent aucune évaluation NXP ni d'aucune entreprise.
Elles servent uniquement à montrer comment croiser des données internes avec des indicateurs externes.

Entrées  : data/processed/patent.csv, data/processed/citation.csv
Sorties  : data/processed/evaluation_interne_SIMULEE.csv        (chargée dans le schéma SQL « interne »)
           data/processed/evaluation_interne_SIMULEE_resume.txt (ce qui a été injecté, pour contrôler 03_quality_checks.sql)

Règle de simulation (reproductible : graine fixe SEED) :
1. Couverture : 60 % des brevets publics sont « évalués » (tirage aléatoire).
2. Score (1 à 5) : s = 3 + 0,6 * z(log(1 + citations reçues)) + bruit N(0 ; 0,9), arrondi puis borné à [1 ; 5].
   Le score est donc PLAUSIBLEMENT mais FAIBLEMENT corrélé aux citations (corrélation observée ~0,5).
3. Catégorie : score >= 4 -> « stratégique » ; score = 3 -> « à surveiller » ; score <= 2 -> « à abandonner » ;
   dans 10 % des cas la catégorie est décalée d'un cran (décision humaine qui s'écarte du score).
4. Date de revue : tirage uniforme entre 2024-01-01 et 2026-06-30.
5. Défauts réalistes injectés volontairement (traités à l'étape 4) :
   - brevets absents : ~2 % de lignes en plus, sur des identifiants introuvables dans l'échantillon public ;
   - doublons : ~3 % des lignes dupliquées, avec une revue plus récente et un score parfois modifié de ±1 ;
   - identifiants mal formatés : ~4 % des lignes (espaces, préfixe « US »/« us », séparateurs de milliers).

Usage : python -I scripts/04_simulate_internal_eval.py
"""
import csv
import datetime as dt
import math
import random
import statistics
from collections import Counter
from pathlib import Path

SEED = 20261216
COVERAGE = 0.60
ABSENT_RATE = 0.02
DUPLICATE_RATE = 0.03
MALFORMED_RATE = 0.04
CATEGORY_SHIFT_RATE = 0.10
REVIEW_START = dt.date(2024, 1, 1)
REVIEW_END = dt.date(2026, 6, 30)

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"

CATEGORIES = ["à abandonner", "à surveiller", "stratégique"]  # ordre croissant d'intérêt


def category_from_score(score, rng):
    base = 2 if score >= 4 else 1 if score == 3 else 0
    if rng.random() < CATEGORY_SHIFT_RATE:
        base = min(2, max(0, base + rng.choice([-1, 1])))
    return CATEGORIES[base]


def malform(patent_id, rng):
    """Dégrade un identifiant de façon réaliste (récupérable par la vue SQL de normalisation)."""
    variants = [lambda p: " " + p, lambda p: p + " ", lambda p: "US" + p, lambda p: "us" + p]
    if patent_id.isdigit():
        variants += [lambda p: f"{int(p):,}", lambda p: "US" + f"{int(p):,}"]
    return rng.choice(variants)(patent_id)


def random_date(rng):
    return REVIEW_START + dt.timedelta(days=rng.randint(0, (REVIEW_END - REVIEW_START).days))


def main():
    rng = random.Random(SEED)

    with open(PROC / "patent.csv", encoding="utf-8", newline="") as f:
        patent_ids = sorted(r["patent_id"] for r in csv.DictReader(f))
    cites = Counter()
    with open(PROC / "citation.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            cites[r["cited_patent_id"]] += 1

    # 1. couverture
    evaluated = [p for p in patent_ids if rng.random() < COVERAGE]

    # 2. score lié (faiblement) aux citations reçues
    logs = [math.log1p(cites[p]) for p in evaluated]
    mu, sd = statistics.mean(logs), statistics.pstdev(logs)
    rows = []
    for p, lg in zip(evaluated, logs):
        s = 3 + 0.6 * (lg - mu) / sd + rng.gauss(0, 0.9)
        score = min(5, max(1, round(s)))
        rows.append({"patent_id": p, "score": score,
                     "categorie": category_from_score(score, rng), "date": random_date(rng)})
    base_rows = list(rows)

    # 5a. doublons : revue plus récente, score parfois ±1
    n_dup = round(len(base_rows) * DUPLICATE_RATE)
    for r in rng.sample(base_rows, n_dup):
        score = min(5, max(1, r["score"] + rng.choice([-1, 0, 0, 1])))
        later = r["date"] + dt.timedelta(days=rng.randint(1, 180))
        rows.append({"patent_id": r["patent_id"], "score": score,
                     "categorie": category_from_score(score, rng), "date": min(later, REVIEW_END)})

    # 5b. brevets absents des données publiques
    known = set(patent_ids)
    n_absent = round(len(base_rows) * ABSENT_RATE)
    absent_ids = set()
    while len(absent_ids) < n_absent:
        cand = str(rng.randint(9_000_000, 11_900_000))
        if cand not in known:
            absent_ids.add(cand)
    for p in sorted(absent_ids):
        score = min(5, max(1, round(3 + rng.gauss(0, 1.0))))
        rows.append({"patent_id": p, "score": score,
                     "categorie": category_from_score(score, rng), "date": random_date(rng)})

    # 5c. identifiants mal formatés (appliqué sur une part des lignes)
    n_malformed = 0
    for r in rows:
        if rng.random() < MALFORMED_RATE:
            r["patent_id"] = malform(r["patent_id"], rng)
            n_malformed += 1

    rng.shuffle(rows)

    out = PROC / "evaluation_interne_SIMULEE.csv"
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["patent_id", "score_evaluation_simule", "categorie_simulee", "date_revue_simulee"])
        for r in rows:
            w.writerow([r["patent_id"], r["score"], r["categorie"], r["date"].isoformat()])

    corr = statistics.correlation([r["score"] for r in base_rows],
                                  [math.log1p(cites[r["patent_id"]]) for r in base_rows])
    cats = Counter(r["categorie"] for r in rows)
    resume = [
        "DONNÉES SIMULÉES - démonstration de la méthode de croisement, aucune évaluation réelle.",
        f"Graine aléatoire : {SEED}",
        f"Brevets publics dans l'échantillon : {len(patent_ids):,}",
        f"Brevets publics évalués (SIMULÉ, avant défauts) : {len(base_rows):,} ({len(base_rows) / len(patent_ids):.1%})",
        f"Lignes en doublon injectées : {n_dup:,}",
        f"Brevets absents des données publiques injectés : {n_absent:,}",
        f"Lignes avec identifiant mal formaté injectées : {n_malformed:,}",
        f"Lignes totales écrites : {len(rows):,}",
        f"Corrélation score simulé / log(1+citations reçues) : {corr:.2f}",
        "Répartition des catégories (lignes) : " + ", ".join(f"{k}={v:,}" for k, v in sorted(cats.items())),
    ]
    (PROC / "evaluation_interne_SIMULEE_resume.txt").write_text("\n".join(resume) + "\n", encoding="utf-8")
    print("\n".join(resume))
    print(f"-> {out}")


if __name__ == "__main__":
    main()
