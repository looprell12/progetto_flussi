"""PASSO 8: mappa dei rapporti tra coorti

Input:  data/raw/istat_confini/Limiti01012025_g.zip (ISTAT, confini generalizzati al 1/1/2025)
        data/clean/popolazione.csv, data/clean/rapporti_coorti.csv, data/ref/comuni.csv
Output: data/clean/mappa_coorti.csv, figures/mappa_coorti.png

Rapporto tra coorti RC = bambini di 5-9 anni / bambini di 0-4 anni cinque anni prima,
per unità di analisi (Torino e 36 unità della cintura), totale delle cittadinanze.
  - pannello 1, flussi 2008-2017: [P(5-9,2013) + P(5-9,2018)] / [P(0-4,2008) + P(0-4,2013)]
    (solo ricostruzione, senza cambio di fonte e senza 2020-2021)
  - pannello 2, flussi 2019-2023: P(5-9,2024) / P(0-4,2019)
    (serie da censimento; contiene il 2020-2021 e gli anni con l'aggiustamento statistico)
Sotto 1 l'unità perde bambini per saldo migratorio (e, poco, per mortalità), sopra 1 ne guadagna.
Un rapporto tra coorti non si ripete senza il 2020-2021: la coorte attraversa quegli anni.

Uso: .venv\\Scripts\\python.exe src/08_mappa_coorti.py
"""

import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, Normalize

ROOT = Path(__file__).resolve().parents[1]
ZIP = ROOT / "data/raw/istat_confini/Limiti01012025_g.zip"
LAYER = "Com01012025_g/Com01012025_g_WGS84.shp"
SOGLIA_DENOM = 200

PANNELLI = {
    "2008-2017": {"num": [2013, 2018], "den": [2008, 2013],
                  "titolo": "Flussi 2008-2017\n(ricostruzione intercensuaria)"},
    "2019-2023": {"num": [2024], "den": [2019],
                  "titolo": "Flussi 2019-2023\n(censimento; contiene 2020-2021 e aggiustamento)"},
}
# scala divergente della skill dataviz: rosso <-> grigio neutro <-> blu
CMAP = LinearSegmentedColormap.from_list("div", ["#ec4647", "#efefef", "#257de0"])
GRIGIO_CONTESTO, BORDO = "#f4f4f4", "#ffffff"
TESTO, TESTO2 = "#191919", "#666666"


def main():
    comuni = pd.read_csv(ROOT / "data/ref/comuni.csv", dtype=str, keep_default_na=False)
    pop = pd.read_csv(ROOT / "data/clean/popolazione.csv", dtype={"territorio": str})
    rc = pd.read_csv(ROOT / "data/clean/rapporti_coorti.csv", dtype={"territorio": str})
    ok = True

    def check(cond, msg):
        nonlocal ok
        ok &= bool(cond)
        print(f"  {'OK  ' if cond else 'FAIL'} {msg}")

    perim = comuni[comuni.area.isin(["torino", "cintura"])]
    unita = dict(zip(perim.cod_istat, perim.unita_analisi))

    print("[geometrie]")
    if not ZIP.exists():
        sys.exit(f"STOP: manca {ZIP.relative_to(ROOT)}. Scaricalo da https://www.istat.it/storage/"
                 f"cartografia/confini_amministrativi/generalizzati/2025/{ZIP.name}")
    g = gpd.read_file(f"zip://{ZIP}!{LAYER}")
    g = g[g.COD_PROV == 1].copy()
    g["cod"] = g.PRO_COM_T
    check(len(g) == 312, f"comuni della provincia 001 nel file dei confini: {len(g)} (attesi 312)")
    mancano = set(perim.cod_istat) - set(g.cod)
    check(not mancano, f"tutti i {len(perim)} codici di Torino e cintura nel file dei confini"
          + (f" (mancano {sorted(mancano)})" if mancano else ""))
    g["unita"] = g.cod.map(unita)
    g["valida"] = g.geometry.is_valid
    check(g.valida.all(), "geometrie valide")
    u = g[g.unita.notna()].dissolve(by="unita").reset_index()[["unita", "geometry"]]
    contesto = g[g.unita.isna()]
    check(len(u) == 37, f"unità mappate: {len(u)} (attese 37: Torino + 36 della cintura)")
    m = u[u.unita == "aggr_mappano"].geometry.iloc[0]
    check(m.geom_type == "Polygon", f"aggr_mappano è un solo poligono ({m.geom_type})")

    print("\n[rapporti tra coorti]")
    p = pop[pop.territorio.isin(unita)].assign(unita=lambda d: d.territorio.map(unita))
    p04 = p[p.eta.between(0, 4)].groupby(["unita", "anno"]).popolazione.sum()
    p59 = p[p.eta.between(5, 9)].groupby(["unita", "anno"]).popolazione.sum()
    righe = []
    for nome, d in PANNELLI.items():
        for un in u.unita:
            num = sum(p59[(un, a)] for a in d["num"])
            den = sum(p04[(un, a)] for a in d["den"])
            righe.append({"unita": un, "periodo_flussi": nome, "p_5_9": num, "p_0_4_prima": den,
                          "rapporto": num / den, "denominatore_piccolo": den < SOGLIA_DENOM,
                          "anni_2020_2021": nome == "2019-2023",
                          "aggiustamento_presente": nome == "2019-2023"})
    t = pd.DataFrame(righe)
    nomi = perim.groupby("unita_analisi").comune.first()
    nomi["aggr_mappano"] = "Mappano + 4 comuni d'origine"
    t.insert(1, "nome", t.unita.map(nomi))

    # confronto con rapporti_coorti.csv per le singole finestre
    rt = rc[rc.cittadinanza == "totale"].set_index(["territorio", "anno"]).rapporto
    diff = [abs(p59[(un, a)] / p04[(un, a - 5)] - rt[(un, a)])
            for un in u.unita for a in [2013, 2018, 2024]]
    check(max(diff) < 1e-9, "RC(2013), RC(2018), RC(2024) per unità = rapporti_coorti.csv")
    piccoli = t[t.denominatore_piccolo]
    print(f"       unità con meno di {SOGLIA_DENOM} bambini di 0-4 anni al denominatore: "
          + (", ".join(f"{r.nome} ({r.periodo_flussi}: {r.p_0_4_prima:.0f})"
                       for r in piccoli.itertuples()) or "nessuna"))
    pv = t.pivot(index="nome", columns="periodo_flussi", values="rapporto").sort_values("2008-2017")
    print(pv.to_string(float_format=lambda x: f"{x:.3f}"))

    if not ok:
        sys.exit("\nSTOP: almeno un controllo non è passato, output non scritti.")

    # ---------- figura ----------
    # scala simmetrica fissata sulle unità con denominatore stabile; le altre possono uscirne
    stabili = t[~t.denominatore_piccolo]
    amp = np.ceil(max(abs(stabili.rapporto - 1)) * 40) / 40
    norm = Normalize(1 - amp, 1 + amp)
    fuori = t[(t.rapporto - 1).abs() > amp]
    print(f"       scala da {1 - amp:.3f} a {1 + amp:.3f}; fuori scala (colore del limite): "
          + ", ".join(f"{r.nome} {r.periodo_flussi} {r.rapporto:.3f}" for r in fuori.itertuples()))
    check(fuori.denominatore_piccolo.all(), "solo unità con denominatore piccolo fuori scala")
    if not ok:
        sys.exit("\nSTOP: unità stabili fuori scala, output non scritti.")
    fig, axes = plt.subplots(1, 2, figsize=(13, 7.6))
    fig.subplots_adjust(top=0.84, wspace=0.05)
    xmin, ymin, xmax, ymax = u.total_bounds
    pad = 4000
    plt.rcParams["hatch.color"] = "#9a9a9a"
    plt.rcParams["hatch.linewidth"] = 0.6
    for ax, (nome, d) in zip(axes, PANNELLI.items()):
        dati = u.merge(t[t.periodo_flussi == nome], on="unita")
        contesto.plot(ax=ax, color=GRIGIO_CONTESTO, edgecolor="#dddddd", linewidth=0.4)
        dati.plot(ax=ax, column="rapporto", cmap=CMAP, norm=norm, edgecolor=BORDO, linewidth=0.8)
        dati[dati.denominatore_piccolo].plot(ax=ax, facecolor="none", hatch="////",
                                             edgecolor="#9a9a9a", linewidth=0)
        dati[dati.unita == "001272"].boundary.plot(ax=ax, color=TESTO, linewidth=1.8)
        # etichette: Torino, il valore più basso e i due più alti tra le unità stabili
        st = dati[~dati.denominatore_piccolo & (dati.unita != "001272")]
        scelte = [st.nsmallest(1, "rapporto").iloc[0], st.nlargest(1, "rapporto").iloc[0]]
        for cand in st.sort_values("rapporto", ascending=False).itertuples():
            if all(cand.geometry.distance(s.geometry) > 0 for s in scelte):
                scelte.append(st.loc[cand.Index])
                break
        torino = dati[dati.unita == "001272"].iloc[0]
        ct = torino.geometry.centroid
        for r in [torino] + scelte:
            pt = r.geometry.representative_point()
            nome_breve = "Torino" if r.unita == "001272" else (
                "Mappano + 4" if r.unita == "aggr_mappano" else r.nome)
            testo = f"{nome_breve}\n{r.rapporto:.2f}".replace(".", ",")
            box = dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.9)
            if r.unita == "001272":
                ax.annotate(testo, (pt.x, pt.y), ha="center", va="center", fontsize=8.5,
                            color=TESTO, bbox=box)
                continue
            v = np.array([pt.x - ct.x, pt.y - ct.y])
            v = v / np.linalg.norm(v) * 11000
            ax.annotate(testo, (pt.x, pt.y), xytext=(pt.x + v[0], pt.y + v[1]),
                        ha="center", va="center", fontsize=8.5, color=TESTO, bbox=box,
                        arrowprops=dict(arrowstyle="-", color=TESTO2, linewidth=0.7))
        ax.set_xlim(xmin - pad, xmax + pad)
        ax.set_ylim(ymin - pad, ymax + pad)
        ax.set_axis_off()
        ax.set_title(d["titolo"], fontsize=11, color=TESTO, loc="left")
    sm = plt.cm.ScalarMappable(cmap=CMAP, norm=norm)
    cb = fig.colorbar(sm, ax=axes, orientation="horizontal", fraction=0.04, pad=0.03, shrink=0.5,
                      extend="both")
    cb.set_label("Bambini di 5-9 anni / bambini di 0-4 anni cinque anni prima "
                 "(sotto 1: perde bambini, sopra 1: ne guadagna)", color=TESTO2, fontsize=9)
    cb.outline.set_visible(False)
    cb.ax.tick_params(colors=TESTO2, labelsize=8.5)
    fig.suptitle("Rapporti tra coorti: Torino e i comuni della cintura", x=0.06, y=0.97, ha="left",
                 fontsize=14, color=TESTO)
    fig.text(0.06, 0.0, f"Tratteggio: meno di {SOGLIA_DENOM} bambini di 0-4 anni al denominatore, "
             "rapporto poco stabile (può uscire dalla scala). Grigio chiaro: altri comuni della "
             "Città metropolitana, non calcolati.\nMappano e i 4 comuni d'origine uniti in una sola "
             "unità. Fonte: ISTAT, popolazione "
             "al 1° gennaio e confini 2025; elaborazione src/08_mappa_coorti.py",
             fontsize=8, color=TESTO2)
    out = ROOT / "figures/mappa_coorti.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    t.to_csv(ROOT / "data/clean/mappa_coorti.csv", index=False)
    print(f"\nscritti: data/clean/mappa_coorti.csv ({len(t)} righe), {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
