"""PASSO 5: profili empirici dei tassi di saldo migratorio per età (Torino, cintura, resto della
Città metropolitana, Milano)

Input:  data/clean/saldo_eta.csv (passo 4, rapporti di sopravvivenza), data/clean/bilancio.csv,
        data/ref/comuni.csv
Output: data/clean/profili_eta.csv
        figures/profili_eta.png

Scelte (docs/decisioni.md, 2026-12-15):
  - tasso per 1.000 = somma dei saldi / somma della popolazione media x 1.000, cioè un tasso medio
    annuo; somme su sessi, età della classe e anni del periodo;
  - classi di 5 anni per età compiuta al 1/1/(t+1), da 0-4 (la classe 0-4 comprende i nati
    nell'anno) a 60-64; si mostrano fino a 64 anni, il commento resta su 0-49;
  - periodi di flusso 2012-2018 e 2019-2024, più 2019-2024 senza 2020-2021 (regola di CLAUDE.md);
    il 2012-2018 contiene l'anno di flusso 2018, che va dalla ricostruzione (1/1/2018) al
    censimento permanente (1/1/2019): colonna contiene_cambio_fonte;
  - nessun modello di Rogers-Castro: solo chiave di lettura (bambini contro 30-39enni).

Uso: .venv\\Scripts\\python.exe src/05_profili_eta.py
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data/clean"
FIG = ROOT / "figures"

TERRITORI = {"001272": "Torino", "cintura": "Cintura (40 comuni)",
             "resto_cm": "Resto Città metropolitana (271 comuni)", "015146": "Milano"}
PERIODI = {"2012-2018": range(2012, 2019),
           "2019-2024": range(2019, 2025),
           "2019-2024 senza 2020-2021": [a for a in range(2019, 2025) if a not in (2020, 2021)]}
ANNO_FLUSSO_CAMBIO_FONTE = 2018
ETA_MOSTRATA = 64
ETA_COMMENTO = 49

# palette di riferimento (skill dataviz), superficie chiara
SURFACE, TEXT, TEXT2, GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"
SERIE = {"2012-2018": "#257de0", "2019-2024": "#f47230", "2019-2024 senza 2020-2021": "#f47230"}
TRATTO = {"2012-2018": "-", "2019-2024": "-", "2019-2024 senza 2020-2021": (0, (4, 3))}


def rapporto_aggiustamento(bil, comuni):
    area = dict(zip(comuni.cod_istat, comuni.area))
    b = bil[bil.voce.isin(["aggiustamento", "iscritti_interno", "cancellati_interno",
                           "iscritti_estero", "cancellati_estero"])].copy()
    b["territorio"] = b.territorio.map(lambda t: "cintura" if area.get(t) == "cintura" else t)
    righe = []
    for p, anni in PERIODI.items():
        w = b[b.anno.isin(anni)].groupby(["territorio", "voce"]).valore.sum().unstack()
        reg = w.iscritti_interno - w.cancellati_interno + w.iscritti_estero - w.cancellati_estero
        r = w["aggiustamento"] / reg if "aggiustamento" in w else pd.Series(np.nan, index=w.index)
        righe.append(pd.DataFrame({"territorio": w.index, "periodo": p,
                                   "rapporto_aggiustamento_periodo": r.values}))
    return pd.concat(righe)


def main():
    comuni = pd.read_csv(ROOT / "data/ref/comuni.csv", dtype=str, keep_default_na=False)
    s = pd.read_csv(CLEAN / "saldo_eta.csv", dtype={"territorio": str})
    bil = pd.read_csv(CLEAN / "bilancio.csv", dtype={"territorio": str})
    s = s[s.territorio.isin(TERRITORI) & (s.eta <= ETA_MOSTRATA)]
    s["classe_eta"] = (s.eta // 5) * 5

    righe = []
    for p, anni in PERIODI.items():
        g = s[s.anno.isin(anni)].groupby(["territorio", "classe_eta"]).agg(
            saldo=("saldo_residuo", "sum"), pop_media=("pop_media", "sum"),
            anni=("anno", "nunique"))
        righe.append(g.reset_index().assign(periodo=p))
    prof = pd.concat(righe, ignore_index=True)
    prof["tasso_per_1000"] = 1000 * prof.saldo / prof.pop_media
    prof["classe"] = prof.classe_eta.map(lambda c: f"{c}-{c + 4}")
    prof["contiene_cambio_fonte"] = prof.periodo.map(
        lambda p: ANNO_FLUSSO_CAMBIO_FONTE in PERIODI[p])
    prof["nel_commento"] = prof.classe_eta + 4 <= ETA_COMMENTO
    prof = prof.merge(rapporto_aggiustamento(bil, comuni), on=["territorio", "periodo"], how="left")

    ok = True
    def check(cond, msg):
        nonlocal ok
        ok &= bool(cond)
        print(f"  {'OK  ' if cond else 'FAIL'} {msg}")

    print("[controlli]")
    for p, anni in PERIODI.items():
        a = prof[prof.periodo == p].groupby("territorio").saldo.sum()
        b = s[s.anno.isin(anni)].groupby("territorio").saldo_residuo.sum()
        check(np.allclose(a.sort_index(), b.sort_index()),
              f"{p}: somma dei saldi nei profili = somma in saldo_eta.csv (età 0-{ETA_MOSTRATA})")
        check((prof.loc[prof.periodo == p, "anni"] == len(anni)).all(),
              f"{p}: {len(anni)} anni di flusso in ogni territorio e classe")
    check(len(prof) == len(TERRITORI) * len(PERIODI) * 13, f"{len(prof)} righe = {len(TERRITORI)} territori x "
          f"{len(PERIODI)} periodi x 13 classi")

    print("\n[tassi di saldo per 1.000, media annua]")
    t = prof.pivot_table(index="classe_eta", columns=["territorio", "periodo"], values="tasso_per_1000")
    t.index = [f"{c}-{c + 4}" for c in t.index]
    t = t[[(k, p) for k in TERRITORI for p in PERIODI]]
    t.columns = [f"{TERRITORI[k].split(' ')[0]} {p.replace(' senza 2020-2021', ' s.20-21')}"
                 for k, p in t.columns]
    print(t.to_string(float_format=lambda x: f"{x:+.1f}"))
    print("\n[aggiustamento / saldo registrato nel periodo]")
    print(prof.drop_duplicates(["territorio", "periodo"]).pivot(
        index="periodo", columns="territorio", values="rapporto_aggiustamento_periodo")
        .to_string(float_format=lambda x: f"{x:+.2f}"))

    if not ok:
        sys.exit("\nSTOP: almeno un controllo non è passato, output non scritti.")
    prof = prof[["territorio", "periodo", "classe", "classe_eta", "saldo", "pop_media",
                 "tasso_per_1000", "anni", "contiene_cambio_fonte", "nel_commento",
                 "rapporto_aggiustamento_periodo"]]
    prof.to_csv(CLEAN / "profili_eta.csv", index=False)
    figura(prof)
    print(f"\nscritti: data/clean/profili_eta.csv ({len(prof)} righe), figures/profili_eta.png")


def figura(prof):
    FIG.mkdir(exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "text.color": TEXT,
                         "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT2})
    fig, axes = plt.subplots(1, len(TERRITORI), figsize=(15, 4.8), sharey=True, facecolor=SURFACE)
    classi = sorted(prof.classe_eta.unique())
    x = np.arange(len(classi))
    for ax, (terr, nome) in zip(axes, TERRITORI.items()):
        ax.set_facecolor(SURFACE)
        ax.axvspan(x[classi.index(50)] - 0.5, x[-1] + 0.5, color="#f2f2f2", zorder=0, lw=0)
        ax.axhline(0, color="#999999", lw=0.8, zorder=1)
        ax.grid(axis="y", color=GRID, lw=0.6, zorder=0)
        for p in PERIODI:
            d = prof[(prof.territorio == terr) & (prof.periodo == p)].sort_values("classe_eta")
            ax.plot(x, d.tasso_per_1000, color=SERIE[p], ls=TRATTO[p], lw=2, zorder=3,
                    marker="o" if "senza" not in p else None, ms=4.5,
                    markeredgecolor=SURFACE, markeredgewidth=1, label=p)
        ax.set_title(nome, loc="left", fontsize=10.5, color=TEXT, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels([f"{c}-{c + 4}" for c in classi], rotation=90)
        ax.set_xlim(x[0] - 0.5, x[-1] + 0.5)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color("#bbbbbb")
        ax.tick_params(length=0)
        ax.text(x[classi.index(50)] - 0.3, 0.98, "50-64: mostrate,\nnon commentate",
                transform=ax.get_xaxis_transform(), va="top", fontsize=7.5, color=TEXT2)
        ax.set_xlabel("età al 31 dicembre (classi di 5 anni)")
    axes[0].set_ylabel("saldo migratorio per 1.000 abitanti, media annua")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, ["2012-2018 (contiene il cambio di fonte 2018-2019)", "2019-2024",
                   "2019-2024 senza 2020-2021"], loc="upper right", ncol=3, frameon=False,
               fontsize=8.5, bbox_to_anchor=(0.99, 0.985))
    fig.suptitle("Tassi di saldo migratorio per età", x=0.01, y=0.985, ha="left",
                 fontsize=13, fontweight="bold", color=TEXT)
    fig.text(0.01, 0.01,
             "Saldo per età ricavato per differenza con i rapporti di sopravvivenza (tavole di "
             "mortalità provinciali ISTAT). Dal 2019 il saldo contiene anche l'aggiustamento "
             "statistico.\nFonti: ISTAT, ricostruzione 2002-2018, censimento permanente dal 2019. "
             "Elaborazione: src/05_profili_eta.py, dati in data/clean/profili_eta.csv.",
             fontsize=7.5, color=TEXT2, va="bottom")
    fig.tight_layout(rect=(0, 0.07, 1, 0.94))
    fig.savefig(FIG / "profili_eta.png", dpi=200, facecolor=SURFACE)
    plt.close(fig)


if __name__ == "__main__":
    main()
