"""Étape 3 – Charger les CSV nettoyés dans SQL Server avec BULK INSERT (sans pyodbc ni pandas).

Pourquoi sans pyodbc : aucun pilote Python n'est installé et la stratégie de contrôle d'application de cette
machine peut bloquer les DLL. On génère donc du T-SQL (BULK INSERT) et on l'exécute avec l'outil `sqlcmd`.

Ce que fait le script :
 1. vérifie les 7 fichiers CSV de data/processed/ et compte leurs lignes ;
 2. (sauf --skip-create) exécute sql/01_create_tables.sql puis sql/02_views_star_schema.sql ;
 3. copie les CSV dans un dossier lisible par le service SQL Server (le service ne lit PAS C:\\Users\\...)
    et lui donne le droit de lecture (icacls) ;
 4. exécute les BULK INSERT dans l'ordre des clés étrangères, dans une transaction ;
 5. compare les nombres de lignes SQL aux nombres de lignes des CSV ;
 6. (avec --checks) exécute sql/03_quality_checks.sql.

Authentification Windows (-E). Données publiques USPTO ; la table interne est SIMULÉE.

Usage :
  python -I scripts/03_load_sqlserver.py --print-only     # affiche le T-SQL généré, sans rien exécuter
  python -I scripts/03_load_sqlserver.py                  # tout (instance .\\SQLEXPRESS)
  python -I scripts/03_load_sqlserver.py --instance MSSQLSERVER --server . --skip-create --checks
"""
import argparse
import csv
import glob
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
SQL_DIR = ROOT / "sql"
DB = "patent_demo"

# (fichier CSV, table cible) dans l'ordre de chargement (respect des clés étrangères)
LOAD_ORDER = [
    ("patent.csv", "dbo.patent"),
    ("assignee.csv", "dbo.assignee"),
    ("patent_assignee.csv", "stg.patent_assignee"),   # puis INSERT ... SELECT vers dbo.patent_assignee
    ("patent_cpc.csv", "dbo.patent_cpc"),
    ("citation.csv", "dbo.citation"),
    ("evaluation_interne_SIMULEE.csv", "interne.evaluation_interne_SIMULEE"),  # SIMULÉ
]

# Tables vérifiées après chargement : (libellé SQL, table, fichier CSV de référence)
CHECKS = [
    ("dbo.patent", "dbo.patent", "patent.csv"),
    ("dbo.assignee", "dbo.assignee", "assignee.csv"),
    ("dbo.patent_assignee", "dbo.patent_assignee", "patent_assignee.csv"),
    ("dbo.patent_cpc", "dbo.patent_cpc", "patent_cpc.csv"),
    ("dbo.citation", "dbo.citation", "citation.csv"),
    ("interne.evaluation_interne_SIMULEE", "interne.evaluation_interne_SIMULEE", "evaluation_interne_SIMULEE.csv"),
]


def count_rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return sum(1 for _ in csv.reader(f)) - 1  # sans l'en-tête


def build_load_sql(stage_dir):
    def bulk(csv_name, table):
        path = str(stage_dir / csv_name)
        return (f"BULK INSERT {table}\n"
                f"FROM '{path}'\n"
                f"WITH (FORMAT = 'CSV', FIELDQUOTE = '\"', FIRSTROW = 2, FIELDTERMINATOR = ',',\n"
                f"      ROWTERMINATOR = '0x0d0a', CODEPAGE = '65001', TABLOCK, CHECK_CONSTRAINTS);\n")

    parts = [
        f"USE {DB};",
        "SET NOCOUNT ON;",
        "SET XACT_ABORT ON;",
        "BEGIN TRANSACTION;",
        "-- Vidage (ordre inverse des clés étrangères) : le script est rejouable",
        "DELETE FROM dbo.citation;",
        "DELETE FROM dbo.patent_cpc;",
        "DELETE FROM dbo.patent_assignee;",
        "DELETE FROM dbo.assignee;",
        "DELETE FROM dbo.patent;",
        "DELETE FROM stg.patent_assignee;",
        "DELETE FROM interne.evaluation_interne_SIMULEE;",
        "",
    ]
    for csv_name, table in LOAD_ORDER:
        parts.append(f"-- {csv_name} -> {table}")
        parts.append(bulk(csv_name, table))
        if table == "stg.patent_assignee":
            parts.append("-- On ne garde que les 3 colonnes du lien (les noms vivent dans dbo.assignee)\n"
                         "INSERT INTO dbo.patent_assignee (patent_id, assignee_id, assignee_sequence)\n"
                         "SELECT patent_id, assignee_id, assignee_sequence FROM stg.patent_assignee;\n"
                         "DELETE FROM stg.patent_assignee;\n")
    parts.append("COMMIT TRANSACTION;")
    parts.append("PRINT N'Chargement terminé.';")
    return "\n".join(parts) + "\n"


def find_sqlcmd():
    found = shutil.which("sqlcmd")
    if found:
        return found
    patterns = [r"C:\Program Files\Microsoft SQL Server\Client SDK\ODBC\*\Tools\Binn\sqlcmd.exe",
                r"C:\Program Files\Microsoft SQL Server\*\Tools\Binn\sqlcmd.exe",
                r"C:\Program Files (x86)\Microsoft SQL Server\*\Tools\Binn\sqlcmd.exe"]
    for p in patterns:
        hits = sorted(glob.glob(p), reverse=True)
        if hits:
            return hits[0]
    return None


def run_sqlcmd(sqlcmd, server, args, label):
    cmd = [sqlcmd, "-S", server, "-E", "-C", "-b", "-f", "65001", *args]
    print(f"\n>>> {label}")
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.stdout.strip():
        print(res.stdout.rstrip())
    if res.returncode != 0:
        print(res.stderr.rstrip(), file=sys.stderr)
        sys.exit(f"ÉCHEC : {label} (code {res.returncode})")
    return res.stdout


def stage_files(stage_dir, instance):
    stage_dir.mkdir(parents=True, exist_ok=True)
    for csv_name, _ in LOAD_ORDER:
        shutil.copy2(PROC / csv_name, stage_dir / csv_name)
    account = "NT SERVICE\\MSSQLSERVER" if instance.upper() == "MSSQLSERVER" else f"NT SERVICE\\MSSQL${instance}"
    res = subprocess.run(["icacls", str(stage_dir), "/grant", f"{account}:(OI)(CI)R"],
                         capture_output=True, text=True, errors="replace")
    if res.returncode != 0:
        sys.exit(f"Impossible de donner la lecture à {account} sur {stage_dir} :\n{res.stdout}{res.stderr}")
    print(f"CSV copiés dans {stage_dir} (lecture accordée à {account})")


def main():
    # La console Windows (cp1252) ne sait pas afficher tous les caractères renvoyés par sqlcmd.
    sys.stdout.reconfigure(errors="replace")
    sys.stderr.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--instance", default="SQLEXPRESS", help="nom d'instance (défaut : SQLEXPRESS)")
    ap.add_argument("--server", default=None, help="serveur pour sqlcmd (défaut : .\\<instance>)")
    ap.add_argument("--stage-dir", default=r"C:\ProgramData\patent_demo_load",
                    help="dossier lisible par le service SQL Server")
    ap.add_argument("--skip-create", action="store_true", help="ne pas rejouer 01 et 02 (tables et vues déjà créées)")
    ap.add_argument("--checks", action="store_true", help="exécuter sql/03_quality_checks.sql à la fin")
    ap.add_argument("--print-only", action="store_true", help="afficher le T-SQL de chargement et s'arrêter")
    a = ap.parse_args()
    server = a.server or f".\\{a.instance}"
    stage_dir = Path(a.stage_dir)

    expected = {}
    for csv_name, _ in LOAD_ORDER:
        if not (PROC / csv_name).exists():
            sys.exit(f"Fichier manquant : {PROC / csv_name} (lancer d'abord 02_filter_clean.py et 04_simulate_internal_eval.py)")
    for label, _, csv_name in CHECKS:
        expected[label] = count_rows(PROC / csv_name)

    load_sql = build_load_sql(stage_dir)
    if a.print_only:
        print(load_sql)
        print("-- Lignes attendues :", expected)
        return

    sqlcmd = find_sqlcmd()
    if not sqlcmd:
        sys.exit("sqlcmd introuvable. Installer les outils en ligne de commande SQL Server, ou lancer\n"
                 "  python -I scripts/03_load_sqlserver.py --print-only\n"
                 "et exécuter le T-SQL affiché dans SSMS (après avoir copié les CSV dans un dossier lisible par le service).")
    print(f"sqlcmd : {sqlcmd}\nserveur : {server}")

    if not a.skip_create:
        run_sqlcmd(sqlcmd, server, ["-i", str(SQL_DIR / "01_create_tables.sql")], "01_create_tables.sql")
        run_sqlcmd(sqlcmd, server, ["-i", str(SQL_DIR / "02_views_star_schema.sql")], "02_views_star_schema.sql")

    stage_files(stage_dir, a.instance)
    load_file = stage_dir / "load_generated.sql"
    load_file.write_text(load_sql, encoding="utf-8-sig")
    run_sqlcmd(sqlcmd, server, ["-i", str(load_file)], "BULK INSERT")

    union = " UNION ALL ".join(f"SELECT '{label}', COUNT(*) FROM {table}" for label, table, _ in CHECKS)
    out = run_sqlcmd(sqlcmd, server, ["-d", DB, "-h", "-1", "-W", "-s", ",", "-Q", f"SET NOCOUNT ON; {union}"],
                     "Comptage des lignes chargées")
    got = {}
    for line in out.splitlines():
        if "," in line:
            name, n = line.rsplit(",", 1)
            if n.strip().isdigit():
                got[name.strip()] = int(n)
    print("\nContrôle des comptes (SQL vs CSV) :")
    ok = True
    for label, _, _ in CHECKS:
        status = "OK" if got.get(label) == expected[label] else "ECART"
        ok &= status == "OK"
        print(f"  {label:40s} SQL={got.get(label)}  CSV={expected[label]}  {status}")
    if not ok:
        sys.exit("ÉCART entre SQL et CSV : voir ci-dessus.")

    if a.checks:
        run_sqlcmd(sqlcmd, server, ["-d", DB, "-W", "-i", str(SQL_DIR / "03_quality_checks.sql")], "03_quality_checks.sql")
    print("\nTerminé.")


if __name__ == "__main__":
    main()
