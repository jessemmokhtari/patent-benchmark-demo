"""Étape 7 bis – Maquette de RENDU des 4 pages du tableau de bord (hors Power BI).

Lit data/render/patents.tsv et cpc.tsv (exportés depuis SQL Server, vues bi.*) et écrit
docs/mockup/dashboard_mockup.html : 4 pages 1280x720 en HTML/SVG, stdlib uniquement.
Ce n'est PAS un export Power BI : chaque page porte la mention « maquette de rendu ».
"""
import csv, html, io, sys
from collections import defaultdict, Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "mockup"
OUT.mkdir(parents=True, exist_ok=True)
COL = {"Texas Instruments": "#0072B2", "Infineon": "#E69F00", "STMicroelectronics": "#009E73", "NXP": "#CC79A7"}
ORDER = ["Texas Instruments", "Infineon", "STMicroelectronics", "NXP"]
TITLE = "Démo – benchmark de brevets (données publiques USPTO)"
FOOT = ("Données publiques USPTO – échantillon de démonstration. Brevets américains utility accordés 2015–2024. "
        "Chiffres valables dans cet échantillon uniquement.")
TAG = "Maquette de rendu générée à partir des données SQL Server – ce n'est pas une capture Power BI"


def read_tsv(p):
    lines = p.read_text(encoding="utf-8-sig").splitlines()
    i = next(k for k, l in enumerate(lines) if l.startswith(("patent_id\t")))
    return list(csv.DictReader(io.StringIO("\n".join(lines[i:])), delimiter="\t", quoting=csv.QUOTE_NONE))


P = read_tsv(ROOT / "data/render/patents.tsv")
C = read_tsv(ROOT / "data/render/cpc.tsv")
for r in P:
    r["annee"] = int(r["annee"]); r["cit"] = int(r["cit"]); r["score"] = int(r["score"]) if r["score"] else None
YEARS = sorted({r["annee"] for r in P})
fmt = lambda n: f"{n:,}".replace(",", " ")
pct = lambda x: f"{x*100:.2f} %".replace(".", ",")
dec = lambda x: f"{x:.2f}".replace(".", ",")
esc = html.escape


# ---------- petits composants SVG ----------
def kpi(x, y, w, label, value, sim=False):
    col = "#B45309" if sim else "#1f2937"
    return (f'<g><rect x="{x}" y="{y}" width="{w}" height="78" rx="6" fill="#fff" stroke="#e5e7eb"/>'
            f'<text x="{x+12}" y="{y+24}" font-size="12" fill="#6b7280">{esc(label)}</text>'
            f'<text x="{x+12}" y="{y+60}" font-size="30" font-weight="600" fill="{col}">{esc(value)}</text></g>')


def panel(x, y, w, h, title, inner):
    return (f'<g><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#fff" stroke="#e5e7eb"/>'
            f'<text x="{x+12}" y="{y+22}" font-size="13" font-weight="600" fill="#111827">{esc(title)}</text>{inner}</g>')


def legend(x, y, names):
    s, cx = "", x
    for n in names:
        s += f'<rect x="{cx}" y="{y-9}" width="10" height="10" fill="{COL[n]}"/><text x="{cx+14}" y="{y}" font-size="11" fill="#374151">{esc(n)}</text>'
        cx += 22 + 6.6 * len(n)
    return s


def hbars(x, y, w, h, items, color=lambda k: COL.get(k, "#2563eb")):
    num = lambda v: float(str(v).replace(',', '.')) if not isinstance(v, (int, float)) else v
    mx = max(num(v) for _, v in items) or 1
    rh = h / len(items)
    s = ""
    for i, (k, v) in enumerate(items):
        yy = y + i * rh
        bw = (w - 150) * num(v) / mx
        s += (f'<text x="{x}" y="{yy+rh*0.62}" font-size="11" fill="#374151">{esc(k)}</text>'
              f'<rect x="{x+130}" y="{yy+rh*0.18}" width="{bw:.1f}" height="{rh*0.55:.1f}" fill="{color(k)}"/>'
              f'<text x="{x+134+bw:.1f}" y="{yy+rh*0.62}" font-size="11" fill="#111827">{fmt(v) if isinstance(v,int) else v}</text>')
    return s


def axes(x, y, w, h, ymax, ticks=4, fmtf=fmt):
    s = ""
    for i in range(ticks + 1):
        v = ymax * i / ticks
        yy = y + h - h * i / ticks
        s += (f'<line x1="{x}" y1="{yy:.1f}" x2="{x+w}" y2="{yy:.1f}" stroke="#eef0f3"/>'
              f'<text x="{x-6}" y="{yy+4:.1f}" font-size="10" text-anchor="end" fill="#6b7280">{fmtf(round(v) if ymax>10 else round(v,2))}</text>')
    return s


def stacked_cols(x, y, w, h, cats, series, data):
    tot = [sum(data[c].get(s, 0) for s in series) for c in cats]
    ymax = max(tot)
    ymax = ((ymax // 500) + 1) * 500
    s = axes(x + 36, y, w - 40, h, ymax)
    bw = (w - 50) / len(cats)
    for i, c in enumerate(cats):
        base = 0
        for n in series:
            v = data[c].get(n, 0)
            bh = h * v / ymax
            s += f'<rect x="{x+44+i*bw:.1f}" y="{y+h-h*(base+v)/ymax:.1f}" width="{bw*0.7:.1f}" height="{bh:.1f}" fill="{COL[n]}"/>'
            base += v
        s += f'<text x="{x+44+i*bw+bw*0.35:.1f}" y="{y+h+14}" font-size="10" text-anchor="middle" fill="#6b7280">{c}</text>'
    return s


def lines(x, y, w, h, cats, series, data, ymax, fmtf=fmt):
    s = axes(x + 36, y, w - 40, h, ymax, fmtf=fmtf)
    step = (w - 60) / (len(cats) - 1)
    for n in series:
        pts = [(x + 50 + i * step, y + h - h * data[c].get(n, 0) / ymax) for i, c in enumerate(cats)]
        s += f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in pts)}" fill="none" stroke="{COL[n]}" stroke-width="2.5"/>'
        s += "".join(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="3" fill="{COL[n]}"/>' for a, b in pts)
    for i, c in enumerate(cats):
        s += f'<text x="{x+50+i*step:.1f}" y="{y+h+14}" font-size="10" text-anchor="middle" fill="#6b7280">{c}</text>'
    return s


def table(x, y, colw, header, rows, rh=21, fs=11, hl=None):
    s, cx = "", x
    for j, hd in enumerate(header):
        s += f'<text x="{cx}" y="{y}" font-size="{fs}" font-weight="600" fill="#111827">{esc(hd)}</text>'
        cx += colw[j]
    s += f'<line x1="{x-4}" y1="{y+6}" x2="{x+sum(colw)}" y2="{y+6}" stroke="#d1d5db"/>'
    for i, r in enumerate(rows):
        cx = x
        for j, v in enumerate(r):
            s += f'<text x="{cx}" y="{y+rh*(i+1)+4}" font-size="{fs}" fill="#374151">{esc(str(v))}</text>'
            cx += colw[j]
    return s


def page(n, body, banner=None):
    top = 0
    ban = ""
    if banner:
        ban = (f'<rect x="0" y="0" width="1280" height="30" fill="#B45309"/>'
               f'<text x="640" y="20" font-size="14" font-weight="700" text-anchor="middle" fill="#fff">{esc(banner)}</text>')
        top = 30
    return (f'<section><svg viewBox="0 0 1280 720" width="1280" height="720" font-family="Segoe UI, Arial, sans-serif">'
            f'<rect width="1280" height="720" fill="#f6f7f9"/>{ban}'
            f'<text x="24" y="{top+34}" font-size="22" font-weight="700" fill="#1f2937">{esc(TITLE)}</text>'
            f'<text x="1256" y="{top+30}" font-size="11" text-anchor="end" fill="#9ca3af">{esc(TAG)}</text>'
            f'{body}'
            f'<text x="24" y="708" font-size="10.5" fill="#6b7280">{esc(FOOT)}</text>'
            f'<text x="1256" y="708" font-size="10.5" text-anchor="end" fill="#9ca3af">Page {n}/4</text></svg></section>')


# ---------- agrégats ----------
n_tot = len(P)
by_co = Counter(r["entreprise"] for r in P)
by_year_co = defaultdict(Counter)
cit_y = defaultdict(lambda: defaultdict(list))
for r in P:
    by_year_co[r["annee"]][r["entreprise"]] += 1
    cit_y[r["annee"]][r["entreprise"]].append(r["cit"])
cit_tot = sum(r["cit"] for r in P)
cpc_all = {r["cpc_subclass"] for r in C}
cited = sum(1 for r in P if r["cit"] > 0)
pid_co = {r["patent_id"]: r["entreprise"] for r in P}

pages = []
# ---- Page 1
b = kpi(24, 70, 300, "Brevets accordés", fmt(n_tot)) + kpi(336, 70, 300, "Citations reçues par brevet", dec(cit_tot / n_tot)) \
    + kpi(648, 70, 300, "Domaines CPC couverts", fmt(len(cpc_all))) + kpi(960, 70, 296, "Brevets cités au moins une fois", pct(cited / n_tot))
b += panel(24, 164, 500, 520, "Brevets accordés par entreprise",
           hbars(40, 190, 470, 220, [(k, by_co[k]) for k in ORDER]) +
           '<text x="40" y="450" font-size="11" fill="#6b7280">Filtres : toutes années, toutes entreprises.</text>')
dat = {y: dict(by_year_co[y]) for y in YEARS}
b += panel(540, 164, 716, 520, "Brevets accordés par année",
           stacked_cols(552, 200, 690, 400, YEARS, ORDER, dat) + legend(560, 650, ORDER))
pages.append(page(1, b))

# ---- Page 2
sec = defaultdict(set); sub = defaultdict(set)
sec_of = {}
for r in C:
    co = pid_co.get(r["patent_id"])
    if not co: continue
    sec[(r["section"], co)].add(r["patent_id"]); sub[(r["cpc_subclass"], co)].add(r["patent_id"])
secs = sorted({k[0] for k in sec}, key=lambda s: -sum(len(sec[(s, c)]) for c in ORDER))
b = kpi(24, 70, 300, "Sous-classes CPC distinctes couvertes", fmt(len(cpc_all)))
smax = max(sum(len(sec[(s, c)]) for c in ORDER) for s in secs)
inner = ""
for i, s in enumerate(secs):
    yy = 224 + i * 31; xx = 360; tot = 0
    inner += f'<text x="44" y="{yy+14}" font-size="11" fill="#374151">{esc(s[:44])}</text>'
    for c in ORDER:
        v = len(sec[(s, c)]); bw = 300 * v / smax
        inner += f'<rect x="{xx+tot:.1f}" y="{yy}" width="{bw:.1f}" height="18" fill="{COL[c]}"/>'; tot += bw
    inner += f'<text x="{xx+tot+6:.1f}" y="{yy+14}" font-size="11" fill="#111827">{fmt(sum(len(sec[(s,c)]) for c in ORDER))}</text>'
b += panel(24, 164, 740, 520, "Brevets par grand domaine technologique (CPC)", inner + legend(44, 660, ORDER))
tops = sorted({k[0] for k in sub}, key=lambda s: -sum(len(sub[(s, c)]) for c in ORDER))[:15]
rows = [[s] + [fmt(len(sub[(s, c)])) for c in ORDER] for s in tops]
b += panel(780, 164, 476, 520, "15 sous-classes CPC les plus déposées (ex. H01L)",
           table(796, 200, [80, 100, 70, 90, 60], ["Sous-classe", "T. Instr.", "Infineon", "STMicro.", "NXP"], rows, rh=25))
b += (f'<text x="360" y="100" font-size="12" fill="#374151">Un brevet compte une fois dans chacune de ses sous-classes CPC :</text>'
      f'<text x="360" y="118" font-size="12" fill="#374151">la somme des lignes dépasse le nombre de brevets distincts.</text>')
pages.append(page(2, b))

# ---- Page 3
avg = {y: {c: (sum(cit_y[y][c]) / len(cit_y[y][c]) if cit_y[y][c] else 0) for c in ORDER} for y in YEARS}
b = panel(24, 56, 620, 290, "Brevets accordés par année et par entreprise",
          lines(34, 84, 600, 216, YEARS, ORDER, dat, 1200) + legend(50, 335, ORDER))
b += panel(660, 56, 596, 290, "Citations reçues par brevet (moyenne), selon l'année d'octroi",
           lines(670, 84, 576, 216, YEARS, ORDER, avg, 4, fmtf=lambda v: str(v).replace(".", ",")) + legend(690, 335, ORDER))
rows = []
for y in YEARS:
    row = [str(y)]
    for c in ORDER:
        prev = by_year_co.get(y - 1, {}).get(c)
        row.append("–" if not prev else f"{(by_year_co[y][c]-prev)/prev*100:+.1f} %".replace(".", ",").replace("-", "−"))
    rows.append(row)
b += panel(24, 360, 620, 330, "Variation du nombre de brevets sur un an",
           table(40, 398, [70, 150, 120, 150, 110], ["Année", "Texas Instruments", "Infineon", "STMicroelectronics", "NXP"], rows, rh=24))
b += ('<g><rect x="660" y="360" width="596" height="330" rx="6" fill="#fffbeb" stroke="#f59e0b"/>'
      '<text x="676" y="386" font-size="14" font-weight="700" fill="#92400e">Lire avec prudence</text>'
      '<text x="676" y="416" font-size="12.5" fill="#374151">1. Citations : un brevet récent a eu moins de temps pour être cité ;</text>'
      '<text x="676" y="436" font-size="12.5" fill="#374151">    les années récentes sont mécaniquement sous-évaluées.</text>'
      '<text x="676" y="470" font-size="12.5" fill="#374151">2. NXP : la série est discontinue avant 2017 dans ces données</text>'
      '<text x="676" y="490" font-size="12.5" fill="#374151">    (ex-Freescale rattaché à partir de 2016). Le saut 2016 → 2017</text>'
      '<text x="676" y="510" font-size="12.5" fill="#374151">    n\'est pas une croissance du portefeuille.</text></g>')
pages.append(page(3, b))

# ---- Page 4 (SIMULÉ)
ev = [r for r in P if r["score"] is not None]
strat = sum(1 for r in ev if r["cat"] == "stratégique")
aband = [r for r in ev if r["cat"] == "à abandonner" and r["cit"] >= 5]
BAN = "Score d'évaluation simulé pour la démonstration – données SIMULÉES"
b = kpi(24, 96, 300, "Brevets publics ayant une évaluation (SIMULÉ)", pct(len(ev) / n_tot), True) \
    + kpi(336, 96, 300, "Score d'évaluation moyen (SIMULÉ)", dec(sum(r["score"] for r in ev) / len(ev)), True) \
    + kpi(648, 96, 300, "Brevets « stratégiques » (SIMULÉ)", fmt(strat), True) \
    + kpi(960, 96, 296, "« À abandonner » mais très cités (SIMULÉ)", fmt(len(aband)), True)
sc = defaultdict(list)
for r in ev: sc[r["score"]].append(r["cit"])
bars = [(f"Score {k}", dec(sum(v) / len(v))) for k, v in sorted(sc.items())]
b += panel(24, 190, 400, 230, "Citations moyennes selon le score simulé (SIMULÉ)",
           hbars(40, 220, 370, 170, bars, color=lambda k: "#B45309"))
cats = Counter(r["cat"] for r in ev)
b += panel(440, 190, 400, 230, "Répartition par catégorie simulée (SIMULÉ)",
           hbars(456, 230, 370, 150, [(k, cats[k]) for k in ("stratégique", "à surveiller", "à abandonner")], color=lambda k: "#B45309"))
# nuage : x = citations (plafonnées à 20), y = score ; décalage déterministe
pts = ""
for i, r in enumerate(ev[::6]):
    x = 880 + 340 * min(r["cit"], 20) / 20 + (i * 37 % 9 - 4)
    y = 385 - (r["score"] - 1) * 36 + (i * 53 % 13 - 6)
    pts += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="{COL[r["entreprise"]]}" fill-opacity="0.55"/>'
b += panel(856, 190, 400, 230, "Score simulé vs citations reçues (SIMULÉ)",
           f'<line x1="880" y1="392" x2="1220" y2="392" stroke="#d1d5db"/>{pts}'
           '<text x="1050" y="414" font-size="10" text-anchor="middle" fill="#6b7280">Citations reçues (plafonnées à 20)</text>'
           '<text x="866" y="388" font-size="10" fill="#6b7280">1</text><text x="866" y="244" font-size="10" fill="#6b7280">5</text>')
aband.sort(key=lambda r: -r["cit"])
rows = [[r["patent_id"], r["titre"][:62], r["entreprise"][:14], r["cit"], r["score"]] for r in aband[:7]]
b += panel(24, 434, 1232, 256, "Brevets « à abandonner » mais très cités (SIMULÉ) – exemple d'aide à la décision",
           table(40, 472, [90, 560, 150, 100, 90], ["patent_id", "Titre", "Entreprise", "Citations", "Score (SIMULÉ)"], rows, rh=25)
           + f'<text x="40" y="676" font-size="11" fill="#6b7280">7 premières lignes sur {len(aband)} (seuil : au moins 5 citations).</text>')
pages.append(page(4, b, BAN))

doc = ("<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'><title>Maquette de rendu – tableau de bord</title>"
       "<style>body{margin:0;background:#cfd3d9}section{width:1280px;height:720px;margin:0 auto 12px}</style></head><body>"
       + "".join(pages) + "</body></html>")
(OUT / "dashboard_mockup.html").write_text(doc, encoding="utf-8")
print("écrit :", OUT / "dashboard_mockup.html")
print(f"contrôle : {n_tot} brevets, {len(cpc_all)} sous-classes, évalués {len(ev)}, stratégiques {strat}, à abandonner très cités {len(aband)}")
