"""Étape 1 – Téléchargement des 4 tables PatentsView (release finale 31/12/2024, Zenodo).

Source publique : https://zenodo.org/records/15058362 (CC-BY-4.0).
- La taille attendue vient de l'API Zenodo ; un fichier déjà complet est ignoré.
- Reprise possible : un téléchargement interrompu repart là où il s'est arrêté.
- Une fois un fichier terminé, on vérifie la taille et le checksum MD5 publié par Zenodo.
- On affiche ensuite l'en-tête (colonnes) de chaque TSV, sans décompresser sur le disque.

Usage : python -I scripts/01_download.py
"""
import hashlib
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

RECORD = "15058362"
FILES = [
    "g_patent.tsv.zip",
    "g_assignee_disambiguated.tsv.zip",
    "g_cpc_current.tsv.zip",
    "g_us_patent_citation.tsv.zip",
]
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
CHUNK = 1024 * 1024


def get_manifest():
    with urllib.request.urlopen(f"https://zenodo.org/api/records/{RECORD}", timeout=60) as r:
        record = json.load(r)
    return {f["key"]: f for f in record["files"]}


def md5_of(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        while block := f.read(CHUNK):
            h.update(block)
    return h.hexdigest()


def download(entry, dest):
    size = entry["size"]
    url = entry["links"]["self"]
    done = dest.stat().st_size if dest.exists() else 0
    if done == size:
        print(f"  déjà complet ({size/1e6:.0f} Mo)")
        return
    if done > size:
        dest.unlink()
        done = 0
    req = urllib.request.Request(url, headers={"Range": f"bytes={done}-"} if done else {})
    with urllib.request.urlopen(req, timeout=60) as r, open(dest, "ab" if done else "wb") as out:
        got = done
        last = -1
        while block := r.read(CHUNK):
            out.write(block)
            got += len(block)
            pct = int(got * 100 / size)
            if pct != last and pct % 5 == 0:
                print(f"  {pct:3d}%  {got/1e6:,.0f} / {size/1e6:,.0f} Mo", flush=True)
                last = pct


def check(entry, dest):
    if dest.stat().st_size != entry["size"]:
        sys.exit(f"ERREUR taille: {dest.name}")
    expected = entry["checksum"].split(":", 1)[1]
    if md5_of(dest) != expected:
        sys.exit(f"ERREUR checksum MD5: {dest.name}")
    print("  taille et MD5 OK")


def show_header(dest):
    with zipfile.ZipFile(dest) as z:
        name = z.namelist()[0]
        with z.open(name) as f:
            header = f.readline().decode("utf-8").rstrip("\n")
    print(f"  {name}: {header.split(chr(9))}")


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    manifest = get_manifest()
    total = sum(manifest[n]["size"] for n in FILES)
    print(f"{len(FILES)} fichiers, {total/1e9:.2f} Go au total -> {RAW_DIR}")
    for name in FILES:
        entry = manifest[name]
        dest = RAW_DIR / name
        print(f"\n{name} ({entry['size']/1e6:,.0f} Mo)")
        download(entry, dest)
        check(entry, dest)
    print("\nEn-têtes réels des fichiers :")
    for name in FILES:
        print(name)
        show_header(RAW_DIR / name)


if __name__ == "__main__":
    main()
