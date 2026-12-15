"""PASSO 6: scomposizione del calo dei bambini di 0-5 anni e scarto di Torino

Input:  data/clean/popolazione.csv, data/clean/bilancio.csv, data/clean/saldo_eta.csv,
        data/ref/comuni.csv; titoli e note di POSAS 2025 e P2 2025 (data/raw/)
Output: data/clean/componenti_bambini.csv   C, B, W, f, R per territorio, anno, cittadinanza
        data/clean/scarto_torino.csv        contributi allo scarto di Torino, per confronto e periodo
        data/clean/h1_volumi.csv            saldo 0-5 e 25-44 di Torino e della cintura, per anno
        figures/bambini_0_5.png             bambini 0-5, indice 2008 = 100, serie 2002-2025

Identità (docs/decisioni.md, 2026-12-15): i bambini di 0-5 anni al 1/1/t sono nati negli anni
t-6..t-1, quindi
    C(t) = 6 · W(t) · f(t) · R(t)
    B = somma dei nati t-6..t-1            W = media delle donne 15-49 al 1/1 di t-6..t-1
    f = B / somma delle donne-anno         R = C / B
    Δln C = Δln W + Δln f + Δln R
Lo scarto di Torino rispetto a X è Δln C(Torino) - Δln C(X), somma delle differenze per
componente, costruito come somma di variazioni annuali (così si possono togliere il 2020-2021).
Lettura: R = spostamenti dei bambini dopo la nascita (più la loro mortalità) e, dal 2019,
aggiustamento statistico; W = invecchiamento + spostamenti delle donne adulte; f = nascite per
donna di 15-49 anni, che dipende anche dalla struttura per età dentro i 15-49.

Uso: .venv\\Scripts\\python.exe src/06_scomposizione.py
"""

import sys
import zipfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data/clean"
FIG = ROOT / "figures"

TERRITORI = {"001272": "Torino", "cintura": "Cintura", "resto_cm": "Resto CM", "015146": "Milano",
             "nord_ovest": "Nord-ovest", "italia": "Italia"}
CONFRONTI = ["italia", "nord_ovest", "015146"]
ANNI_SERIE = range(2002, 2026)
ANNI_SCOMP = range(2008, 2026)            # t con finestra di nascite completa (dal 2002)
FINESTRA = 6
PERIODI = {"2008-2025": range(2008, 2025),            # passi annuali t -> t+1
           "2008-2019": range(2008, 2019),
           "2019-2025": range(2019, 2025),
           "2008-2025 senza 2020-2021": [t for t in range(2008, 2025) if t not in (2020, 2021)]}
ANNI_AGGIUSTAMENTO = range(2019, 2025)
R_LIMITI = (0.85, 1.15)
COMPONENTI = ["W", "f", "R"]

SURFACE, TEXT, TEXT2, GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"
COLORI = {"001272": "#257de0", "cintura": "#f47230", "015146": "#00b894",
          "nord_ovest": "#8c8c8c", "italia": "#4d4d4d"}
TRATTI = {"nord_ovest": (0, (4, 3)), "italia": "-"}


def area_map(comuni):
    a = {c: c for c in comuni.cod_istat}
    a.update({c: "cintura" for c in comuni.loc[comuni.area == "cintura", "cod_istat"]})
    return a


def serie_base(pop, bil, comuni):
    """C, donne 15-49 e nati per territorio, anno e cittadinanza (più il totale)."""
    am = area_map(comuni)
    pop = pop.assign(territorio=pop.territorio.map(lambda t: am.get(t, t)))
    bil = bil.assign(territorio=bil.territorio.map(lambda t: am.get(t, t)))
    pop = pop[pop.territorio.isin(TERRITORI)]
    bil = bil[bil.territorio.isin(TERRITORI)]
    k = ["territorio", "anno", "cittadinanza"]
    C = pop[pop.eta <= 5].groupby(k).popolazione.sum().rename("C")
    D = pop[(pop.sesso == "F") & pop.eta.between(15, 49)].groupby(k).popolazione.sum().rename("donne")
    N = bil[bil.voce == "nati"].groupby(k).valore.sum().rename("nati")
    s = pd.concat([C, D, N], axis=1).reset_index()
    tot = s.groupby(["territorio", "anno"], as_index=False)[["C", "donne", "nati"]].sum(min_count=1)
    return pd.concat([s, tot.assign(cittadinanza="totale")], ignore_index=True)


def componenti(base):
    righe = []
    for (terr, citt), g in base.groupby(["territorio", "cittadinanza"]):
        g = g.set_index("anno")
        for t in ANNI_SCOMP:
            fin = range(t - FINESTRA, t)
            B = g.nati.reindex(fin).sum(min_count=FINESTRA)
            donne_anno = g.donne.reindex(fin).sum(min_count=FINESTRA)
            C = g.C.get(t, np.nan)
            righe.append({"territorio": terr, "cittadinanza": citt, "anno": t, "C": C, "B": B,
                          "W": donne_anno / FINESTRA, "f": B / donne_anno, "R": C / B})
    return pd.DataFrame(righe)


def scarto(comp):
    tot = comp[comp.cittadinanza == "totale"].set_index(["territorio", "anno"]).sort_index()
    lnv = np.log(tot[["C"] + COMPONENTI])
    d = lnv.groupby(level="territorio").diff().dropna()       # Δln tra t-1 e t, indicizzato a t
    d = d.rename(index=lambda a: a - 1, level="anno")         # indicizzato all'anno di partenza
    righe = []
    for conf in CONFRONTI:
        for p, passi in PERIODI.items():
            dt = d.xs("001272", level="territorio").loc[list(passi)].sum()
            dx = d.xs(conf, level="territorio").loc[list(passi)].sum()
            sc = dt.C - dx.C
            for comp_ in COMPONENTI + ["C"]:
                righe.append({"confronto": conf, "periodo": p,
                              "componente": "scarto_totale" if comp_ == "C" else comp_,
                              "torino": 100 * dt[comp_], "confronto_valore": 100 * dx[comp_],
                              "contributo": 100 * (dt[comp_] - dx[comp_]),
                              "quota_scarto": (dt[comp_] - dx[comp_]) / sc})
    return pd.DataFrame(righe), d


def volumi_h1(sal):
    s = sal[sal.territorio.isin(["001272", "cintura"]) & sal.anno.between(2008, 2024)].copy()
    s["gruppo"] = np.select([s.eta <= 5, s.eta.between(25, 44)], ["bambini_0_5", "adulti_25_44"], "")
    s = s[s.gruppo != ""]
    w = s.pivot_table(index="anno", columns=["gruppo", "territorio"], values="saldo_residuo",
                      aggfunc="sum")
    out = pd.DataFrame(index=w.index)
    for g in ["bambini_0_5", "adulti_25_44"]:
        out[f"{g}_torino"] = w[(g, "001272")]
        out[f"{g}_cintura"] = w[(g, "cintura")]
        perdita = -out[f"{g}_torino"]
        out[f"{g}_rapporto"] = (out[f"{g}_cintura"] / perdita).where(perdita > 0)
    out["aggiustamento_presente"] = out.index.isin(ANNI_AGGIUSTAMENTO)
    out["anni_2020_2021"] = out.index.isin([2020, 2021])
    return out.reset_index()


def controlla_2025():
    z = zipfile.ZipFile(ROOT / "data/raw/istat_popolazione/POSAS_2025_it_Comuni.zip")
    raw = z.read(z.namelist()[0])
    titolo = raw.decode("utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "latin1").splitlines()[0]
    z = zipfile.ZipFile(ROOT / "data/raw/istat_bilancio/P2_2025_it_Comuni.zip")
    righe = z.read(z.namelist()[0])[3:].decode("utf-8", errors="replace").splitlines()
    nota = next((l for l in righe if l.startswith('"Note')), "")
    return titolo, nota


def figura(base):
    s = base[base.cittadinanza == "totale"].pivot(index="anno", columns="territorio", values="C")
    s = s.loc[list(ANNI_SERIE)]
    idx = 100 * s / s.loc[2008]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "text.color": TEXT,
                         "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT2})
    fig, ax = plt.subplots(figsize=(9, 5), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    ax.axvspan(ANNI_SERIE.start - 0.5, 2008, color="#f2f2f2", lw=0, zorder=0)
    ax.axvline(2008, color="#999999", lw=0.8, zorder=1)
    ax.axvline(2019, color="#bbbbbb", lw=0.8, ls=":", zorder=1)
    ax.axhline(100, color="#cccccc", lw=0.6, zorder=1)
    ax.grid(axis="y", color=GRID, lw=0.6, zorder=0)
    ordine = ["italia", "nord_ovest", "015146", "cintura", "001272"]
    for terr in ordine:
        ax.plot(idx.index, idx[terr], color=COLORI[terr], lw=2.4 if terr == "001272" else 2,
                ls=TRATTI.get(terr, "-"), zorder=3 + ordine.index(terr), label=TERRITORI[terr])
    # etichette dirette a fine linea, distanziate se troppo vicine
    fine = idx.iloc[-1].loc[ordine].sort_values()
    pos, ultimo = {}, -np.inf
    for terr, v in fine.items():
        y = max(v, ultimo + 1.8)
        pos[terr], ultimo = y, y
    for terr, y in pos.items():
        ax.text(ANNI_SERIE.stop - 1 + 0.35, y, f"{TERRITORI[terr]} {idx[terr].iloc[-1]:.0f}",
                color=TEXT, va="center", fontsize=8.5)
    ymin, ymax = ax.get_ylim()
    ymax = ymax + 4                      # spazio per le annotazioni sopra le linee
    ax.set_ylim(ymin, ymax)
    ax.text(2008.2, ymax, "inizio periodo\ndi analisi (2008)", va="top", fontsize=7.5, color=TEXT2)
    ax.text(2019.2, ymax, "cambio di fonte\n(2019)", va="top", fontsize=7.5, color=TEXT2)
    ax.text(ANNI_SERIE.start - 0.3, ymax, "prima del periodo\ndi analisi", va="top", fontsize=7.5,
            color=TEXT2)
    ax.set_xlim(ANNI_SERIE.start - 0.5, ANNI_SERIE.stop - 1 + 3.2)
    ax.set_xticks(range(2002, 2026, 2))
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#bbbbbb")
    ax.tick_params(length=0)
    ax.set_ylabel("bambini di 0-5 anni residenti al 1° gennaio, indice 2008 = 100")
    fig.suptitle("Bambini di 0-5 anni, 2002-2025", x=0.01, y=0.98, ha="left", fontsize=13,
                 fontweight="bold", color=TEXT)
    ax.legend(loc="lower left", frameon=False, fontsize=8.5, ncol=5)
    fig.text(0.01, 0.01, "Fonti: ISTAT, ricostruzione 2002-2018, censimento permanente dal 2019. "
             "Cintura: 40 comuni delle zone omogenee 2-4.\nElaborazione: src/06_scomposizione.py, "
             "dati in data/clean/componenti_bambini.csv.", fontsize=7.5, color=TEXT2, va="bottom")
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    FIG.mkdir(exist_ok=True)
    fig.savefig(FIG / "bambini_0_5.png", dpi=200, facecolor=SURFACE)
    plt.close(fig)


def main():
    comuni = pd.read_csv(ROOT / "data/ref/comuni.csv", dtype=str, keep_default_na=False)
    pop = pd.read_csv(CLEAN / "popolazione.csv", dtype={"territorio": str})
    bil = pd.read_csv(CLEAN / "bilancio.csv", dtype={"territorio": str})
    sal = pd.read_csv(CLEAN / "saldo_eta.csv", dtype={"territorio": str})

    ok = True
    def check(cond, msg):
        nonlocal ok
        ok &= bool(cond)
        print(f"  {'OK  ' if cond else 'FAIL'} {msg}")

    print("[2025 definitivo]")
    titolo, nota = controlla_2025()
    check("stima" not in titolo.lower(), f"titolo POSAS 2025 senza 'stima': {titolo}")
    check("censita al 1" in nota and "definitivo" in nota,
          "nota P2 2025: la popolazione censita al 1° gennaio è definitiva")

    base = serie_base(pop, bil, comuni)
    comp = componenti(base)

    print("\n[controlli sulle componenti]")
    tot = comp[comp.cittadinanza == "totale"]
    check(tot[["C", "B", "W", "f", "R"]].notna().all().all() and len(tot) == len(TERRITORI) * len(ANNI_SCOMP),
          f"componenti complete: {len(TERRITORI)} territori x {len(ANNI_SCOMP)} anni")
    check(np.allclose(tot.C, FINESTRA * tot.W * tot.f * tot.R), "identità C = 6·W·f·R")
    am = area_map(comuni)
    c_pop = (pop.assign(t=pop.territorio.map(lambda t: am.get(t, t)))
             .query("eta <= 5").groupby(["t", "anno"]).popolazione.sum())
    c_ok = all(c_pop[(r.territorio, r.anno)] == r.C for r in tot.itertuples())
    check(c_ok, "C uguale alla somma 0-5 di popolazione.csv")
    n_bil = (bil[bil.voce == "nati"].assign(t=bil.territorio.map(lambda t: am.get(t, t)))
             .groupby(["t", "anno"]).valore.sum())
    b_ok = all(n_bil.loc[r.territorio].loc[r.anno - FINESTRA:r.anno - 1].sum() == r.B
               for r in tot.itertuples())
    check(b_ok, "B uguale alla somma dei nati di bilancio.csv nella finestra t-6..t-1")
    fuori = tot[~tot.R.between(*R_LIMITI)]
    print(f"       R fuori da {R_LIMITI}: "
          + ("nessuno" if fuori.empty else
             "; ".join(f"{TERRITORI[r.territorio]} {r.anno}: R={r.R:.3f}, nati {r.B:.0f}"
                       for r in fuori.itertuples())))

    print("\n[componenti, totale cittadinanze]")
    for col, fmt in [("C", "{:,.0f}"), ("R", "{:.3f}"), ("f", "{:.4f}"), ("W", "{:,.0f}")]:
        t = tot.pivot(index="anno", columns="territorio", values=col)[list(TERRITORI)]
        t.columns = [TERRITORI[c] for c in t.columns]
        print(f"  {col}:")
        print(t.loc[[2008, 2013, 2019, 2025]].to_string(float_format=lambda x: fmt.format(x)))

    sc, d = scarto(comp)
    print("\n[controlli sullo scarto]")
    lnC = np.log(tot.set_index(["territorio", "anno"]).C)
    for p in ["2008-2025", "2008-2019", "2019-2025"]:
        a, b = int(p[:4]), int(p[5:9])
        for terr in ["001272"] + CONFRONTI:
            somma = d.xs(terr, level="territorio").loc[list(PERIODI[p])].C.sum()
            if not np.isclose(somma, lnC[(terr, b)] - lnC[(terr, a)]):
                check(False, f"{p} {terr}: somma annuale diversa dalla variazione del periodo")
    check(True, "variazioni annuali = variazione del periodo (2008-2025, 2008-2019, 2019-2025)")
    piv = sc.pivot_table(index=["confronto", "periodo"], columns="componente", values="contributo")
    check(np.allclose(piv[COMPONENTI].sum(axis=1), piv.scarto_totale),
          "in ogni confronto e periodo W + f + R = scarto totale")

    print("\n[scarto di Torino, punti log x 100 (contributi; quota sullo scarto)]")
    for conf in CONFRONTI:
        print(f"  Torino - {TERRITORI[conf]}:")
        t = sc[sc.confronto == conf].pivot(index="periodo", columns="componente",
                                           values=["contributo", "quota_scarto"])
        t = t.loc[list(PERIODI)]
        righe = []
        for p, r in t.iterrows():
            righe.append(f"    {p:28s} scarto {r[('contributo', 'scarto_totale')]:+6.1f} | "
                         + " | ".join(f"{c} {r[('contributo', c)]:+6.1f} "
                                      f"({100 * r[('quota_scarto', c)]:+.0f}%)" for c in COMPONENTI))
        print("\n".join(righe))

    print("\n[volumi H1: saldo per anno di flusso, Torino e cintura]")
    h1 = volumi_h1(sal)
    print(h1.to_string(index=False, float_format=lambda x: f"{x:.2f}"))
    for p, anni in [("2008-2018", range(2008, 2019)), ("2019-2024", range(2019, 2025)),
                    ("2008-2024", range(2008, 2025))]:
        g = h1[h1.anno.isin(anni)]
        txt = []
        for gr in ["bambini_0_5", "adulti_25_44"]:
            to, ci = g[f"{gr}_torino"].sum(), g[f"{gr}_cintura"].sum()
            r = ci / -to if to < 0 else np.nan
            txt.append(f"{gr}: Torino {to:+,.0f}, cintura {ci:+,.0f}, rapporto {r:.2f}")
        print(f"       {p}: " + "; ".join(txt))

    print("\n[descrittiva per cittadinanza (R contiene i passaggi di cittadinanza)]")
    cc = comp[comp.cittadinanza != "totale"]
    t = cc[cc.anno.isin([2008, 2025]) & cc.territorio.isin(["001272", "cintura", "italia"])]
    print(t.pivot_table(index=["territorio", "cittadinanza"], columns="anno",
                        values=["C", "f", "R"]).to_string(float_format=lambda x: f"{x:,.3f}"))

    if not ok:
        sys.exit("\nSTOP: almeno un controllo non è passato, output non scritti.")
    comp.to_csv(CLEAN / "componenti_bambini.csv", index=False)
    sc.to_csv(CLEAN / "scarto_torino.csv", index=False)
    h1.to_csv(CLEAN / "h1_volumi.csv", index=False)
    figura(base)
    print(f"\nscritti: componenti_bambini.csv ({len(comp)}), scarto_torino.csv ({len(sc)}), "
          f"h1_volumi.csv ({len(h1)}), figures/bambini_0_5.png")


if __name__ == "__main__":
    main()
