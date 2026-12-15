"""PASSO 9: numeri del README e controllo del README

Input:  data/clean/*.csv prodotti dai passi 4-8
Output: data/clean/numeri_readme.csv (chiave, valore come compare nel testo, file e script d'origine)
Controllo (se README.md esiste):
  - ogni numero del README è in numeri_readme.csv, oppure è un anno, un'età, un codice o un
    numero strutturale dell'elenco CONSENTITI qui sotto;
  - ogni file citato nel README esiste;
  - lunghezza tra 1.200 e 2.200 parole;
  - nessuna parola dell'elenco CAUSALI (le conclusioni parlano di associazioni).

Formato: italiano, punto per le migliaia e virgola per i decimali. Il controllo confronta i
valori senza segno, perché nel testo il segno può essere espresso a parole ("perde 7.334").

Uso: .venv\\Scripts\\python.exe src/09_numeri_readme.py
"""

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data/clean"
README = ROOT / "README.md"

# numeri che non vengono da una tabella: anni, età, codici, numero di comuni o unità del
# perimetro, soglie e unità di misura fissate nel progetto, numerazione dei passi
CONSENTITI = (
    {str(a) for a in range(2002, 2027)}
    | {"0", "4", "5", "9", "14", "15", "20", "25", "29", "30", "34", "35", "39", "44", "45", "49",
       "50", "64", "100"}                                    # età e classi
    | {"001272", "015146", "001", "015"}                     # codici ISTAT
    | {"1", "2", "3", "4", "6", "7", "8", "9"}               # passi, componenti, finestra di 6 anni
    | {"36", "37", "40", "41", "271", "312"}                 # comuni e unità del perimetro
    | {"200", "1.000"}                                       # soglia della mappa, tasso per 1.000
    | {f"{i:02d}" for i in range(1, 10)}                     # numerazione degli script
)
CAUSALI = ["causa", "causato", "provoca", "spinge", "determina", "effetto di", "perché le famiglie"]


def fmt(x, dec=1, segno=True):
    s = f"{abs(x):,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if segno and round(x, dec) != 0:
        s = ("+" if x > 0 else "−") + s
    return s


def costruisci():
    righe = []

    def add(chiave, x, dec, file, script, segno=True, descr=""):
        righe.append({"chiave": chiave, "valore": fmt(x, dec, segno), "valore_numerico": x,
                      "file": f"data/clean/{file}", "script": f"src/{script}",
                      "descrizione": descr})

    # --- componenti e bambini ---
    comp = pd.read_csv(CLEAN / "componenti_bambini.csv", dtype={"territorio": str})
    tot = comp[comp.cittadinanza == "totale"].set_index(["territorio", "anno"])
    for terr, nome in [("001272", "torino"), ("italia", "italia"), ("015146", "milano"),
                       ("nord_ovest", "nord_ovest"), ("cintura", "cintura"),
                       ("resto_cm", "resto_cm")]:
        c0, c1 = tot.loc[(terr, 2008), "C"], tot.loc[(terr, 2025), "C"]
        add(f"C_{nome}_2008", c0, 0, "componenti_bambini.csv", "06_scomposizione.py", False)
        add(f"C_{nome}_2025", c1, 0, "componenti_bambini.csv", "06_scomposizione.py", False)
        add(f"var_pct_C_{nome}_2008_2025", 100 * (c1 / c0 - 1), 1, "componenti_bambini.csv",
            "06_scomposizione.py", descr="variazione % dei bambini 0-5, 1/1/2008 -> 1/1/2025")
    for terr, nome in [("cintura", "cintura"), ("resto_cm", "resto_cm")]:
        d = 100 * np.log(tot.loc[terr].loc[2025, ["C", "W", "f", "R"]]
                         / tot.loc[terr].loc[2008, ["C", "W", "f", "R"]])
        for comp_, x in d.items():
            add(f"dlnC_{nome}_2008-2025_{'scarto_totale' if comp_ == 'C' else comp_}", x, 1,
                "componenti_bambini.csv", "06_scomposizione.py",
                descr="variazione 1/1/2008 -> 1/1/2025, punti log x 100")
    for terr, nome in [("001272", "torino"), ("cintura", "cintura"), ("resto_cm", "resto_cm")]:
        r = tot.loc[terr].loc[2008:2025, "R"]
        add(f"R_{nome}_min", r.min(), 3, "componenti_bambini.csv", "06_scomposizione.py", False)
        add(f"R_{nome}_max", r.max(), 3, "componenti_bambini.csv", "06_scomposizione.py", False)

    # --- scarto di Torino ---
    sc = pd.read_csv(CLEAN / "scarto_torino.csv", dtype={"confronto": str})
    nomi = {"italia": "italia", "nord_ovest": "nord_ovest", "015146": "milano"}
    for r in sc.itertuples():
        per = r.periodo.replace(" senza 2020-2021", "_senza_2020_2021")
        add(f"scarto_{nomi[r.confronto]}_{per}_{r.componente}", r.contributo, 1,
            "scarto_torino.csv", "06_scomposizione.py", descr="punti log x 100")
        if r.confronto == "italia":
            add(f"dlnC_torino_{per}_{r.componente}", r.torino, 1, "scarto_torino.csv",
                "06_scomposizione.py", descr="Torino, punti log x 100")
        add(f"dlnC_{nomi[r.confronto]}_{per}_{r.componente}", r.confronto_valore, 1,
            "scarto_torino.csv", "06_scomposizione.py", descr="area di confronto, punti log x 100")
    sp = pd.read_csv(CLEAN / "approfondimenti_scarto_periodi.csv")
    pref = {"torino_meno_italia": "scarto_italia_periodo", "cintura_meno_torino": "cintura_torino"}
    for r in sp.itertuples():
        per = r.periodo.split(" ")[0]
        add(f"{pref[r.confronto]}_{per}_{r.componente}", r.contributo, 1,
            "approfondimenti_scarto_periodi.csv", "07_approfondimenti.py", descr="punti log x 100")
    ss = pd.read_csv(CLEAN / "approfondimenti_scarto_annuale_sintesi.csv")
    for r in ss.itertuples():
        f_, s_ = "approfondimenti_scarto_annuale_sintesi.csv", "07_approfondimenti.py"
        add(f"annuale_{r.componente}_media_2009_2018", r.media_2009_2018, 2, f_, s_)
        add(f"annuale_{r.componente}_dev_std_2009_2018", r.dev_std_2009_2018, 2, f_, s_, False)
        add(f"annuale_{r.componente}_2018_2019", r.valore_2018_2019, 2, f_, s_)
        add(f"annuale_{r.componente}_rango_2018_2019", r.rango_2018_2019, 0, f_, s_, False,
            "1 = variazione annuale più negativa del 2009-2025")
        add(f"annuale_{r.componente}_anni_serie", r.anni_serie, 0, f_, s_, False)

    # --- donne 15-49: ricambio generazionale e saldo ---
    w = pd.read_csv(CLEAN / "approfondimenti_w_torino_milano.csv", dtype={"territorio": str})
    for r in w.itertuples():
        n = {"001272": "torino", "015146": "milano"}.get(r.territorio, r.territorio)
        for col in ["delta_ln_W", "ricambio_generazionale_log", "saldo_migratorio_log"]:
            add(f"W_{n}_{col}", getattr(r, col), 1, "approfondimenti_w_torino_milano.csv",
                "07_approfondimenti.py", descr="punti log x 100")
        if n != "torino_meno_milano":
            add(f"W_{n}_quota_saldo_anni_aggiustamento_pct", r.quota_saldo_anni_aggiustamento_pct,
                0, "approfondimenti_w_torino_milano.csv", "07_approfondimenti.py", False,
                "% del saldo delle donne 15-49 che cade negli anni 2019-2024")
            add(f"W_{n}_2008", r.W_2008, 0, "approfondimenti_w_torino_milano.csv",
                "07_approfondimenti.py", False)
            add(f"W_{n}_2025", r.W_2025, 0, "approfondimenti_w_torino_milano.csv",
                "07_approfondimenti.py", False)

    # --- volumi ---
    v = pd.read_csv(CLEAN / "approfondimenti_volumi.csv")
    periodi = {"2008_2018": range(2008, 2019), "2019_2024": range(2019, 2025),
               "2019_2024_senza_2020_2021": [2019, 2022, 2023, 2024]}
    for g in ["bambini_0_5", "adulti_25_44"]:
        for p, anni in periodi.items():
            d = v[(v.gruppo == g) & v.anno.isin(anni)]
            s = d[["torino", "cintura", "resto_cm"]].sum()
            for t in s.index:
                add(f"vol_{g}_{p}_{t}", s[t], 0, "approfondimenti_volumi.csv",
                    "07_approfondimenti.py")
            add(f"vol_{g}_{p}_anni_non_interpretabili", d.non_interpretabile.sum(), 0,
                "approfondimenti_volumi.csv", "07_approfondimenti.py", False)
            if g == "bambini_0_5":
                for t in ["cintura", "resto_cm"]:
                    add(f"rapporto_{p}_{t}", s[t] / -s.torino, 2, "approfondimenti_volumi.csv",
                        "07_approfondimenti.py", False, "guadagno / perdita di Torino")
                add(f"rapporto_{p}_cintura_piu_resto", (s.cintura + s.resto_cm) / -s.torino, 2,
                    "approfondimenti_volumi.csv", "07_approfondimenti.py", False)

    # --- correzioni: mortalità stimata e aggiustamento ---
    c = pd.read_csv(CLEAN / "approfondimenti_correzioni.csv", dtype={"territorio": str})
    n3 = {"001272": "torino", "cintura": "cintura", "resto_cm": "resto_cm"}
    m = c[c.anno.between(2008, 2018)].groupby("territorio")[["residuo", "morti_osservati"]].sum()
    for t, r in m.iterrows():
        add(f"mortalita_{n3[t]}_pct", 100 * r.residuo / r.morti_osservati, 1,
            "approfondimenti_correzioni.csv", "07_approfondimenti.py",
            descr="(morti attesi - osservati) / osservati, 2008-2018")
    for r in c[c.anno.between(2019, 2024)].itertuples():
        add(f"aggiustamento_{n3[r.territorio]}_{r.anno}_pct", 100 * r.rapporto_aggiustamento, 0,
            "approfondimenti_correzioni.csv", "07_approfondimenti.py",
            descr="aggiustamento / saldo registrato, %")

    # --- profili per età ---
    h = pd.read_csv(CLEAN / "approfondimenti_h1_profili.csv", dtype={"territorio": str})
    n4 = {"001272": "torino", "cintura": "cintura", "resto_cm": "resto_cm", "015146": "milano"}
    for r in h.itertuples():
        per = r.periodo.replace(" senza 2020-2021", "_senza_2020_2021").replace("-", "_")
        add(f"profilo_{n4[r.territorio]}_{per}_{r.classe}", r.tasso_per_1000, 1,
            "approfondimenti_h1_profili.csv", "07_approfondimenti.py", descr="per 1.000")

    hv = pd.read_csv(CLEAN / "approfondimenti_h1_volumi_eta.csv", dtype={"territorio": str})
    for r in hv.itertuples():
        per = r.periodo.replace(" senza 2020-2021", "_senza_2020_2021").replace("-", "_")
        add(f"vol_eta_{n4[r.territorio]}_{per}_{r.gruppo}", r.saldo, 0,
            "approfondimenti_h1_volumi_eta.csv", "07_approfondimenti.py",
            descr="saldo migratorio, somma degli anni del periodo")

    # --- mappa ---
    mp = pd.read_csv(CLEAN / "mappa_coorti.csv", dtype={"unita": str})
    for r in mp.itertuples():
        add(f"mappa_{r.unita}_{r.periodo_flussi}", r.rapporto, 2, "mappa_coorti.csv",
            "08_mappa_coorti.py", False, r.nome)
    cint = mp[(mp.unita != "001272")]
    for p, d in cint.groupby("periodo_flussi"):
        add(f"mappa_unita_sopra_1_{p}", (d.rapporto > 1).sum(), 0, "mappa_coorti.csv",
            "08_mappa_coorti.py", False, "unità della cintura con RC > 1 (su 36)")

    return pd.DataFrame(righe)


def numeri_testo(testo):
    t = re.sub(r"```.*?```", " ", testo, flags=re.S)  # blocchi di codice
    t = re.sub(r"`[^`]*`", " ", t)                   # codice in linea e nomi di file
    t = re.sub(r"\]\([^)]*\)", "]", t)               # destinazioni dei link e immagini
    t = re.sub(r"<!--.*?-->", " ", t, flags=re.S)
    t = re.sub(r"\b[A-Za-z_]+\d+[A-Za-z_\d]*\b", " ", t)  # H1, P2, TVM2025 ecc.
    return re.findall(r"(?<![\w,.])\d{1,3}(?:\.\d{3})+(?:,\d+)?|(?<![\w,.])\d+(?:,\d+)?", t)


def main():
    num = costruisci()
    dup = num.chiave.duplicated()
    if dup.any():
        sys.exit(f"STOP: chiavi duplicate {num.chiave[dup].tolist()}")
    num.to_csv(CLEAN / "numeri_readme.csv", index=False)
    print(f"scritto data/clean/numeri_readme.csv ({len(num)} numeri)")
    if not README.exists():
        print("README.md non ancora scritto: nessun controllo sul testo")
        return

    testo = README.read_text(encoding="utf-8")
    validi = set(num.valore.str.lstrip("+−")) | CONSENTITI
    trovati = numeri_testo(testo)
    orfani = sorted({n for n in trovati if n not in validi})
    ok = True
    print(f"\n[controllo README] {len(trovati)} numeri nel testo, {len(set(trovati))} distinti")
    if orfani:
        ok = False
        print(f"  FAIL numeri non presenti in numeri_readme.csv né tra i consentiti: {orfani}")
    else:
        print("  OK   ogni numero è in numeri_readme.csv o tra i consentiti")
    file_citati = set(re.findall(r"(?:data/clean|data/ref|src|figures|docs)/[\w.\-]+\.\w+", testo))
    mancanti = sorted(f for f in file_citati if not (ROOT / f).exists())
    ok &= not mancanti
    print(f"  {'OK  ' if not mancanti else 'FAIL'} {len(file_citati)} file citati, "
          f"mancanti: {mancanti or 'nessuno'}")
    parole = len(re.findall(r"[A-Za-zÀ-ÿ]+", re.sub(r"\]\([^)]*\)", "]", testo)))
    ok &= 1200 <= parole <= 2200
    print(f"  {'OK  ' if 1200 <= parole <= 2200 else 'FAIL'} {parole} parole (attese 1.200-2.200)")
    causali = [w for w in CAUSALI if re.search(rf"\b{w}\b", testo, re.I)]
    ok &= not causali
    print(f"  {'OK  ' if not causali else 'FAIL'} parole causali: {causali or 'nessuna'}")
    if not ok:
        sys.exit("\nSTOP: il README non supera il controllo.")


if __name__ == "__main__":
    main()
