"""PASSO 7: approfondimenti prima del README

Input:  data/clean/componenti_bambini.csv, saldo_eta.csv, bilancio.csv, popolazione.csv,
        profili_eta.csv, data/ref/comuni.csv
Output (data/clean/):
  approfondimenti_scarto_periodi.csv  1. scarto Torino - Italia e cintura - Torino: 2008-2018,
                                         2018-2019, 2019-2025 (e 2019-2020 per confronto)
  approfondimenti_scarto_annuale.csv  1b. variazioni annuali dello scarto Torino - Italia
  approfondimenti_scarto_annuale_sintesi.csv  media e dev. std 2009-2018, rango del 2018-2019
  approfondimenti_volumi.csv          2. saldo 0-5 e 25-44 di Torino, cintura e resto_cm, per anno
  approfondimenti_correzioni.csv      3. verifica della mortalità stimata (2008-2018) e
                                         aggiustamento / saldo registrato (2019-2024)
  approfondimenti_w_torino_milano.csv 4. donne 15-49: ricambio generazionale + saldo migratorio
  approfondimenti_h1_profili.csv      5. segno del saldo a 0-4 e 30-39 anni, dai profili del passo 5
  approfondimenti_h1_volumi_eta.csv   5b. saldo per periodo a 0-14, 20-34, 35-49 (e 30-44) anni

Letture e limiti (docs/decisioni.md, 2026-12-15):
  - le correzioni statistiche ci sono in entrambi i periodi, ma sono visibili solo dal 2019
    (aggiustamento); nel 2002-2018 sono dentro i flussi ricostruiti. Il calo della perdita di
    bambini di Torino tra 2008-2018 e 2019-2024 non è quindi attribuibile a comportamenti;
  - sopra il 25% di aggiustamento / saldo registrato i volumi non si interpretano;
  - resto_cm è eterogeneo: un saldo piccolo non esclude arrivi da Torino;
  - ricambio generazionale delle donne 15-49 = sopravvissute che entrano a 15 anni ed escono a 50,
    senza spostamenti; le entrate a 15 anni risentono degli spostamenti di famiglie negli anni
    precedenti; f dipende dalla struttura per età dentro i 15-49, che può differire tra città.

Uso: .venv\\Scripts\\python.exe src/07_approfondimenti.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data/clean"

AREE = {"001272": "Torino", "cintura": "Cintura", "resto_cm": "Resto CM", "015146": "Milano"}
MAPPANO = ["001316", "001028", "001063", "001130", "001265"]
SOGLIA = 0.25
ANNI_AGG = range(2019, 2025)
FINESTRA = 6
PERIODI_VOL = {"2008-2018": range(2008, 2019), "2019-2024": range(2019, 2025),
               "2019-2024 senza 2020-2021": [2019, 2022, 2023, 2024],
               "2008-2024": range(2008, 2025),
               "2008-2024 senza 2020-2021": [a for a in range(2008, 2025) if a not in (2020, 2021)]}


def area_map(comuni):
    a = {c: c for c in comuni.cod_istat}
    a.update({c: "cintura" for c in comuni.loc[comuni.area == "cintura", "cod_istat"]})
    return a


def bilancio_aree(bil, comuni):
    am = area_map(comuni)
    b = bil.assign(territorio=bil.territorio.map(lambda t: am.get(t, t)))
    b = b[b.territorio.isin(AREE)]
    w = b.pivot_table(index=["territorio", "anno"], columns="voce", values="valore", aggfunc="sum")
    w["saldo_registrato"] = (w.iscritti_interno - w.cancellati_interno
                             + w.iscritti_estero - w.cancellati_estero)
    w["rapporto_aggiustamento"] = w.aggiustamento / w.saldo_registrato
    return w


# ---------- 1. scarto per periodi ----------

CONFRONTI_PERIODI = [("001272", "italia", "torino_meno_italia"),
                     ("cintura", "001272", "cintura_meno_torino")]


def log_componenti(comp):
    tot = comp[comp.cittadinanza == "totale"].set_index(["territorio", "anno"])
    return np.log(tot[["C", "W", "f", "R"]])


def scarto_periodi(comp):
    """Scarto area - riferimento per sottoperiodi, punti log x 100."""
    ln = log_componenti(comp)
    pezzi = {"2008-2018": (2008, 2018), "2018-2019 (cambio di fonte)": (2018, 2019),
             "2019-2025": (2019, 2025), "2008-2025": (2008, 2025),
             "2019-2020 (confronto)": (2019, 2020)}
    righe = []
    for area, rif, nome_conf in CONFRONTI_PERIODI:
        for nome, (a, b) in pezzi.items():
            da = ln.loc[area].loc[b] - ln.loc[area].loc[a]
            dr = ln.loc[rif].loc[b] - ln.loc[rif].loc[a]
            for c in ["C", "W", "f", "R"]:
                righe.append({"confronto": nome_conf, "periodo": nome,
                              "componente": "scarto_totale" if c == "C" else c,
                              "area": 100 * da[c], "riferimento": 100 * dr[c],
                              "contributo": 100 * (da[c] - dr[c])})
    return pd.DataFrame(righe)


def scarto_annuale(comp):
    """Variazioni annuali dello scarto Torino - Italia (t-1 -> t), 2009-2025, e sintesi:
    media e deviazione standard campionaria delle variazioni 2009-2018 (prima del cambio di
    fonte), valore e rango del passaggio 2018 -> 2019 (1 = il più negativo del 2009-2025)."""
    ln = log_componenti(comp)
    d = 100 * (ln.loc["001272"].diff() - ln.loc["italia"].diff())
    d = d.loc[2009:2025].rename(columns={"C": "scarto_totale"})
    lungo = d.reset_index().melt(id_vars="anno", var_name="componente", value_name="contributo")
    base = d.loc[2009:2018]
    sint = pd.DataFrame({"media_2009_2018": base.mean(), "dev_std_2009_2018": base.std(ddof=1),
                         "valore_2018_2019": d.loc[2019],
                         "rango_2018_2019": d.rank().loc[2019].astype(int),
                         "anni_serie": len(d)})
    sint["scarti_std_2018_2019"] = (sint.valore_2018_2019 - sint.media_2009_2018) \
        / sint.dev_std_2009_2018
    return lungo, sint.rename_axis("componente").reset_index()


# ---------- 2. volumi ----------

def volumi(sal, bw):
    s = sal[sal.territorio.isin(["001272", "cintura", "resto_cm"]) & sal.anno.between(2008, 2024)]
    s = s.assign(gruppo=np.select([s.eta <= 5, s.eta.between(25, 44)],
                                  ["bambini_0_5", "adulti_25_44"], ""))
    s = s[s.gruppo != ""]
    v = s.groupby(["anno", "gruppo", "territorio"]).saldo_residuo.sum().unstack("territorio")
    v = v.rename(columns={"001272": "torino"}).reset_index()
    ra = bw.rapporto_aggiustamento.unstack("territorio")
    def oltre(a, terr):
        return a in ANNI_AGG and abs(ra.loc[a, terr]) > SOGLIA
    v["non_interpretabile"] = v.anno.map(
        lambda a: any(oltre(a, t) for t in ["001272", "cintura", "resto_cm"]))
    perdita = -v.torino
    for t in ["cintura", "resto_cm"]:
        v[f"rapporto_{t}"] = (v[t] / perdita).where(perdita > 0)
    v["rapporto_cintura_piu_resto"] = ((v.cintura + v.resto_cm) / perdita).where(perdita > 0)
    return v


# ---------- 3. correzioni ----------

def correzioni(sal, bw):
    s = sal[sal.territorio.isin(["001272", "cintura", "resto_cm"])]
    g = s.groupby(["territorio", "anno"])
    somma = g.saldo_residuo.sum()
    morti_attesi = g.base.sum() - g.attesi.sum()
    b = bw.loc[["001272", "cintura", "resto_cm"]]
    reg = b.saldo_registrato + b.variazioni_territoriali.fillna(0) + b.aggiustamento.fillna(0)
    out = pd.DataFrame({"saldo_per_differenza": somma, "saldo_bilancio": reg,
                        "morti_osservati": b.morti, "morti_attesi": morti_attesi,
                        "aggiustamento": b.aggiustamento, "saldo_registrato": b.saldo_registrato,
                        "rapporto_aggiustamento": b.rapporto_aggiustamento}).dropna(
        subset=["saldo_per_differenza"]).reset_index()
    out["residuo"] = out.saldo_per_differenza - out.saldo_bilancio
    out["oltre_soglia"] = out.rapporto_aggiustamento.abs() > SOGLIA
    return out


# ---------- 4. donne 15-49, Torino e Milano ----------

def donne_15_49(pop, sal, comp):
    righe, ctrl = [], []
    for terr in ["001272", "015146"]:
        D = pop[(pop.territorio == terr) & (pop.sesso == "F") & pop.eta.between(15, 49)] \
            .groupby("anno").popolazione.sum()
        s = sal[(sal.territorio == terr) & (sal.sesso == "F") & sal.eta.between(15, 49)] \
            .groupby("anno")[["attesi", "saldo_residuo", "osservati"]].sum()
        anni = range(2002, 2024)
        ric = pd.Series({y: s.attesi[y] - D[y] for y in anni})
        mig = pd.Series({y: s.saldo_residuo[y] for y in anni})
        dD = pd.Series({y: D[y + 1] - D[y] for y in anni})
        ctrl.append(np.allclose(ric + mig, dD))
        # W(2025) - W(2008) = (1/6) somma_j [D(2019+j) - D(2002+j)] = somma_y peso(y) * ΔD(y)
        peso = pd.Series({y: (min(5, y - 2002) - max(0, y - 2018) + 1) / FINESTRA for y in anni})
        Wt = comp[(comp.territorio == terr) & (comp.cittadinanza == "totale")].set_index("anno").W
        dW = Wt[2025] - Wt[2008]
        ric_W, mig_W = (peso * ric).sum(), (peso * mig).sum()
        mig_W_agg = (peso * mig)[[y for y in anni if y in ANNI_AGG]].sum()
        mig_W_2021 = (peso * mig)[[2020, 2021]].sum()
        quota_agg = 100 * mig_W_agg / mig_W
        ctrl.append(np.isclose(ric_W + mig_W, dW))
        dlnW = 100 * np.log(Wt[2025] / Wt[2008])
        righe.append({"territorio": terr, "W_2008": Wt[2008], "W_2025": Wt[2025], "delta_W": dW,
                      "ricambio_generazionale": ric_W, "saldo_migratorio": mig_W,
                      "saldo_migratorio_anni_aggiustamento": mig_W_agg,
                      "saldo_migratorio_2020_2021": mig_W_2021,
                      "quota_saldo_anni_aggiustamento_pct": quota_agg,
                      "delta_ln_W": dlnW,
                      "ricambio_generazionale_log": dlnW * ric_W / dW,
                      "saldo_migratorio_log": dlnW * mig_W / dW})
    t = pd.DataFrame(righe).set_index("territorio")
    diff = t.loc["001272"] - t.loc["015146"]
    t.loc["torino_meno_milano"] = diff
    t.loc["torino_meno_milano", ["W_2008", "W_2025", "quota_saldo_anni_aggiustamento_pct"]] = np.nan
    return t.reset_index(), all(ctrl)


# ---------- 5. H1 dai profili ----------

def h1_profili(prof):
    p = prof[prof.classe_eta.isin([0, 30, 35])].copy()
    p["classe"] = p.classe_eta.map({0: "0-4", 30: "30-34", 35: "35-39"})
    unite = (p[p.classe_eta.isin([30, 35])].groupby(["territorio", "periodo"])[["saldo", "pop_media"]]
             .sum().reset_index().assign(classe="30-39"))
    unite["tasso_per_1000"] = 1000 * unite.saldo / unite.pop_media
    out = pd.concat([p[["territorio", "periodo", "classe", "tasso_per_1000"]],
                     unite[["territorio", "periodo", "classe", "tasso_per_1000"]]])
    out["segno"] = np.sign(out.tasso_per_1000).map({-1: "negativo", 0: "zero", 1: "positivo"})
    return out


GRUPPI_ETA = {"0-14": [0, 5, 10], "20-34": [20, 25, 30], "35-49": [35, 40, 45],
              "30-44": [30, 35, 40]}


def h1_volumi_eta(prof):
    """Saldo migratorio per periodo (somma degli anni) in grandi classi di età, dai profili:
    bambini 0-14, giovani adulti 20-34, età prevalente dei genitori di bambini 0-14 (35-49).
    30-44 come classe alternativa per i genitori."""
    righe = []
    for g, classi in GRUPPI_ETA.items():
        d = prof[prof.classe_eta.isin(classi)].groupby(["territorio", "periodo"])[
            ["saldo", "pop_media"]].sum().reset_index()
        d["gruppo"] = g
        d["anni"] = prof.groupby(["territorio", "periodo"]).anni.first().values
        d["tasso_per_1000"] = 1000 * d.saldo / d.pop_media
        righe.append(d)
    return pd.concat(righe)[["territorio", "periodo", "gruppo", "saldo", "pop_media",
                             "tasso_per_1000", "anni"]]


def main():
    comuni = pd.read_csv(ROOT / "data/ref/comuni.csv", dtype=str, keep_default_na=False)
    comp = pd.read_csv(CLEAN / "componenti_bambini.csv", dtype={"territorio": str})
    sal = pd.read_csv(CLEAN / "saldo_eta.csv", dtype={"territorio": str})
    bil = pd.read_csv(CLEAN / "bilancio.csv", dtype={"territorio": str})
    pop = pd.read_csv(CLEAN / "popolazione.csv", dtype={"territorio": str})
    prof = pd.read_csv(CLEAN / "profili_eta.csv", dtype={"territorio": str})
    pd.set_option("display.width", 250)

    ok = True
    def check(cond, msg):
        nonlocal ok
        ok &= bool(cond)
        print(f"  {'OK  ' if cond else 'FAIL'} {msg}")

    print("[controlli preliminari]")
    m = comuni.set_index("cod_istat").loc[MAPPANO]
    check(m.area.nunique() == 1 and m.unita_analisi.nunique() == 1,
          f"Mappano e i 4 comuni d'origine nella stessa area ({m.area.iloc[0]}) e unità "
          f"({m.unita_analisi.iloc[0]})")
    bw = bilancio_aree(bil, comuni)

    # 1
    sp = scarto_periodi(comp)
    for conf, d in sp.groupby("confronto", sort=False):
        print(f"\n[1. scarto {conf} per periodo, punti log x 100]")
        piv = d.pivot(index="periodo", columns="componente", values="contributo")
        print(piv[["scarto_totale", "W", "f", "R"]].to_string(float_format=lambda x: f"{x:+.2f}"))
        somma = piv.loc[["2008-2018", "2018-2019 (cambio di fonte)", "2019-2025"]].sum()
        check(np.allclose(somma, piv.loc["2008-2025"]),
              f"{conf}: 2008-2018 + 2018-2019 + 2019-2025 = 2008-2025, per ogni componente")
        check(np.allclose(piv[["W", "f", "R"]].sum(axis=1), piv.scarto_totale),
              f"{conf}: W + f + R = scarto totale in ogni periodo")
    sa, ss = scarto_annuale(comp)
    print("\n[1b. variazioni annuali dello scarto Torino - Italia, punti log x 100]")
    print(sa.pivot(index="anno", columns="componente", values="contributo")
          [["scarto_totale", "W", "f", "R"]].to_string(float_format=lambda x: f"{x:+.2f}"))
    print(ss.to_string(index=False, float_format=lambda x: f"{x:+.2f}"))
    piv = sp[sp.confronto == "torino_meno_italia"].pivot(index="periodo", columns="componente",
                                                         values="contributo")
    check(np.allclose(sa[sa.anno.between(2009, 2025)].groupby("componente").contributo.sum(),
                      piv.loc["2008-2025"]),
          "somma delle variazioni annuali 2009-2025 = scarto 2008-2025, per ogni componente")
    r = comp[(comp.cittadinanza == "totale") & comp.territorio.isin(["001272", "italia"])
             & comp.anno.between(2017, 2021)].pivot(index="anno", columns="territorio", values="R")
    print("       R intorno al cambio di fonte:")
    print(r.to_string(float_format=lambda x: f"{x:.4f}"))

    # 2
    print("\n[2. R e volumi: Torino, cintura, resto della Città metropolitana]")
    rr = comp[(comp.cittadinanza == "totale") & comp.territorio.isin(["001272", "cintura", "resto_cm"])]
    print(rr.pivot(index="anno", columns="territorio", values="R")
          .loc[[2008, 2013, 2018, 2019, 2022, 2025]].to_string(float_format=lambda x: f"{x:.3f}"))
    vol = volumi(sal, bw)
    for g in ["bambini_0_5", "adulti_25_44"]:
        print(f"  {g}:")
        print(vol[vol.gruppo == g].drop(columns="gruppo").to_string(
            index=False, float_format=lambda x: f"{x:.2f}"))
    print("  somme per periodo:")
    for g in ["bambini_0_5", "adulti_25_44"]:
        for p, anni in PERIODI_VOL.items():
            d = vol[(vol.gruppo == g) & vol.anno.isin(anni)]
            to, ci, re_ = d.torino.sum(), d.cintura.sum(), d.resto_cm.sum()
            rap = (lambda x: f"{x / -to:.2f}" if to < 0 else "n.c.")
            nint = d.non_interpretabile.sum()
            print(f"    {g:13s} {p:26s}: Torino {to:+9,.0f} | cintura {ci:+9,.0f} (rapporto {rap(ci)}) | "
                  f"resto_cm {re_:+9,.0f} (rapporto {rap(re_)}) | cintura+resto rapporto "
                  f"{rap(ci + re_)} | anni non interpretabili {nint}")

    # 3
    print("\n[3a. verifica della mortalità stimata, 2008-2018]")
    cor = correzioni(sal, bw)
    v = cor[cor.anno.between(2008, 2018)]
    check(np.allclose(v.residuo, v.morti_attesi - v.morti_osservati),
          "saldo per differenza - saldo registrato = morti attesi - morti osservati, ogni area e anno")
    t = v.groupby("territorio")[["saldo_per_differenza", "saldo_bilancio", "morti_attesi",
                                 "morti_osservati", "residuo"]].sum()
    t["residuo_pct_morti"] = 100 * t.residuo / t.morti_osservati
    print(t.to_string(float_format=lambda x: f"{x:,.1f}"))
    print("\n[3b. aggiustamento / saldo registrato, 2019-2024 (oltre il 25%: volumi non interpretabili)]")
    a = cor[cor.anno.isin(ANNI_AGG)].pivot(index="anno", columns="territorio",
                                           values="rapporto_aggiustamento")
    print(a.to_string(float_format=lambda x: f"{x:+.2f}"))
    print("\n[3c. 'altri motivi' nel bilancio: voci disponibili per fonte]")
    altri = bil[bil.voce.str.contains("altri_motivi")].groupby("fonte").anno.agg(["min", "max"])
    tutte = bil.groupby("fonte").voce.unique().map(lambda x: ", ".join(sorted(x)))
    for f_, voci in tutte.items():
        print(f"       {f_}: {voci}")
    print("       voci 'altri motivi' presenti solo in: "
          + (", ".join(f"{i} ({r['min']}-{r['max']})" for i, r in altri.iterrows()) or "nessuna fonte"))

    # 4
    print("\n[4. donne 15-49, Torino e Milano, 2008 -> 2025 (media della finestra)]")
    w, ok4 = donne_15_49(pop, sal, comp)
    check(ok4, "ricambio generazionale + saldo migratorio = variazione osservata delle donne 15-49 "
          "(per anno e per la media della finestra)")
    print(w.set_index("territorio").T.to_string(float_format=lambda x: f"{x:,.2f}"))

    # 5
    print("\n[5. H1 dai profili: segno del saldo a 0-4 e 30-39 anni (tasso per 1.000)]")
    h1 = h1_profili(prof)
    print(h1.pivot_table(index=["periodo", "classe"], columns="territorio", values="tasso_per_1000")
          [list(AREE)].rename(columns=AREE).to_string(float_format=lambda x: f"{x:+.1f}"))
    for p in sorted(h1.periodo.unique()):
        d = h1[h1.periodo == p].set_index(["territorio", "classe"]).tasso_per_1000
        to_neg = d[("001272", "0-4")] < 0 and d[("001272", "30-39")] < 0
        ci_pos = d[("cintura", "0-4")] > 0 and d[("cintura", "30-39")] > 0
        print(f"       {p}: Torino negativo insieme a 0-4 e 30-39: {'sì' if to_neg else 'no'}; "
              f"cintura positiva insieme a 0-4 e 30-39: {'sì' if ci_pos else 'no'}")

    print("\n[5b. saldo migratorio per periodo in grandi classi di età (somma degli anni)]")
    hv = h1_volumi_eta(prof)
    print(hv.pivot_table(index=["periodo", "gruppo"], columns="territorio", values="saldo")
          [list(AREE)].rename(columns=AREE).to_string(float_format=lambda x: f"{x:+,.0f}"))
    chk = prof[prof.classe_eta <= 45].groupby(["territorio", "periodo"]).saldo.sum()
    hv3 = hv[hv.gruppo.isin(["0-14", "35-49"])].groupby(["territorio", "periodo"]).saldo.sum()
    c15 = prof[prof.classe_eta == 15].groupby(["territorio", "periodo"]).saldo.sum()
    c2034 = hv[hv.gruppo == "20-34"].set_index(["territorio", "periodo"]).saldo
    check(np.allclose(chk, hv3 + c15 + c2034), "0-14 + 15-19 + 20-34 + 35-49 = somma delle classi 0-49")

    if not ok:
        sys.exit("\nSTOP: almeno un controllo non è passato, output non scritti.")
    sa.to_csv(CLEAN / "approfondimenti_scarto_annuale.csv", index=False)
    ss.to_csv(CLEAN / "approfondimenti_scarto_annuale_sintesi.csv", index=False)
    hv.to_csv(CLEAN / "approfondimenti_h1_volumi_eta.csv", index=False)
    sp.to_csv(CLEAN / "approfondimenti_scarto_periodi.csv", index=False)
    vol.to_csv(CLEAN / "approfondimenti_volumi.csv", index=False)
    cor.to_csv(CLEAN / "approfondimenti_correzioni.csv", index=False)
    w.to_csv(CLEAN / "approfondimenti_w_torino_milano.csv", index=False)
    h1.to_csv(CLEAN / "approfondimenti_h1_profili.csv", index=False)
    print("\nscritti: approfondimenti_scarto_periodi.csv, approfondimenti_volumi.csv, "
          "approfondimenti_correzioni.csv, approfondimenti_w_torino_milano.csv, "
          "approfondimenti_h1_profili.csv, approfondimenti_scarto_annuale.csv, "
          "approfondimenti_scarto_annuale_sintesi.csv, approfondimenti_h1_volumi_eta.csv")


if __name__ == "__main__":
    main()
