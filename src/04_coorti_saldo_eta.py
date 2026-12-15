"""PASSO 4: rapporti tra coorti e saldo migratorio per età ricavato per differenza

Input:  data/ref/comuni.csv, data/clean/popolazione.csv, data/clean/bilancio.csv,
        data/raw/istat_mortalita/datiprovincialicompleti{2002..2025}.zip (tavole ISTAT)
Output: data/clean/rapporti_coorti.csv   RC(t) = P(5-9, t) / P(0-4, t-5), t = 2007-2026
        data/clean/saldo_eta.csv         saldo per età, anno di flusso t = 2002-2025
        data/clean/aggiustamento.csv     aggiustamento statistico / saldo migratorio registrato, 2019-2024
        data/clean/acquisizioni.csv      acquisizioni di cittadinanza / stranieri residenti, 2002-2025

Scelte (docs/decisioni.md, 2026-12-15):
  - saldo per età con i rapporti di sopravvivenza delle tavole di mortalità provinciali
    (provincia di Torino per Torino e cintura, provincia di Milano per Milano), per anno e sesso:
      età a = 1..99:   S(a,t)   = P(a, t+1) - s(a-1,t) * P(a-1, t)
      nati nell'anno:  S(0,t)   = P(0, t+1) - (L0/l0) * Nati(t)
      100 e oltre:     S(100,t) = P(100, t+1) - s(99,t) * P(99, t) - T(101)/T(100) * P(100, t)
    eta = età compiuta al 1/1/(t+1); pop_media = (base + osservati) / 2, dove base è P(a-1, t)
    (Nati per a = 0; P(99) + P(100+) per a = 100);
  - saldo per età solo per Torino, cintura e Milano: per l'Italia i trasferimenti tra comuni si
    annullano, per il Nord-ovest non compaiono gli scambi interni all'area, quindi i loro profili
    non sono confrontabili con quelli di un comune;
  - dal 2019 il saldo residuo contiene anche l'aggiustamento statistico, che non si ripartisce
    per età: lo segnala la colonna aggiustamento_presente, e rapporto_aggiustamento ne dà il peso;
  - saldo per età solo sul totale delle cittadinanze; rapporti tra coorti anche per italiani e
    stranieri, accanto al tasso di acquisizione della cittadinanza.
Territori: unità di analisi (aggr_mappano = Mappano + Borgaro, Caselle, Leini, Settimo), più gli
aggregati cintura, resto_cm (resto della Città metropolitana), nord_ovest e italia. Torino e Milano sono le unità 001272 e 015146.

Uso: .venv\\Scripts\\python.exe src/04_coorti_saldo_eta.py
"""

import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data/clean"

ANNI_2020_2021 = {2020, 2021}
ANNO_CAMBIO_FONTE = 2019        # 1/1/2019: da ricostruzione a censimento permanente
ANNI_AGGIUSTAMENTO = range(2019, 2025)
ANNO_STIMA_POP = 2026
ANNO_BILANCIO_PROVVISORIO = 2025
SOGLIA_AGGIUSTAMENTO = 0.25
RC_ESTREMI = (0.8, 1.3)
ETA_MAX = 100
ANNI_FLUSSO = range(2002, 2026)
RAW_TVM = ROOT / "data/raw/istat_mortalita"
PROVINCE_TVM = {"torino": 1, "milano": 15}   # codici provincia nelle tavole di mortalità
COD_MILANO = "015146"


def carica():
    comuni = pd.read_csv(ROOT / "data/ref/comuni.csv", dtype=str, keep_default_na=False)
    unita = dict(zip(comuni.cod_istat, comuni.unita_analisi))
    cintura = set(comuni.loc[comuni.area == "cintura", "unita_analisi"])
    pop = pd.read_csv(CLEAN / "popolazione.csv", dtype={"territorio": str})
    bil = pd.read_csv(CLEAN / "bilancio.csv", dtype={"territorio": str})
    return comuni, unita, cintura, pop, bil


def per_unita(df, unita, cintura, chiavi, valore):
    """Somma per unità di analisi e aggiunge l'aggregato 'cintura'."""
    df = df.assign(territorio=df.territorio.map(lambda t: unita.get(t, t)))
    u = df.groupby(["territorio"] + chiavi, as_index=False)[valore].sum()
    c = (u[u.territorio.isin(cintura)].groupby(chiavi, as_index=False)[valore].sum()
         .assign(territorio="cintura"))
    return pd.concat([u, c], ignore_index=True)


# ---------- acquisizioni di cittadinanza e aggiustamento ----------

def tabella_acquisizioni(bil, unita, cintura, livello):
    b = bil[(bil.cittadinanza == "straniera")
            & bil.voce.isin(["acquisizioni_cittadinanza", "pop_inizio"])]
    if livello == "unita":
        b = per_unita(b, unita, cintura, ["anno", "voce"], "valore")
    w = b.pivot_table(index=["anno", "territorio"], columns="voce", values="valore",
                      aggfunc="sum").reset_index()
    w["acquisizioni"] = -w.acquisizioni_cittadinanza  # nel bilancio è negativo per gli stranieri
    w = w.rename(columns={"pop_inizio": "pop_straniera_inizio"})
    w["tasso"] = w.acquisizioni / w.pop_straniera_inizio
    return w[["anno", "territorio", "acquisizioni", "pop_straniera_inizio", "tasso"]]


def tabella_aggiustamento(bil, unita, cintura, livello):
    voci = ["aggiustamento", "iscritti_interno", "cancellati_interno", "iscritti_estero",
            "cancellati_estero"]
    b = bil[bil.voce.isin(voci) & bil.anno.isin(ANNI_AGGIUSTAMENTO)]
    if livello == "unita":
        b = per_unita(b, unita, cintura, ["anno", "voce"], "valore")
    w = b.pivot_table(index=["anno", "territorio"], columns="voce", values="valore",
                      aggfunc="sum").reset_index()
    w["saldo_registrato"] = (w.iscritti_interno - w.cancellati_interno
                             + w.iscritti_estero - w.cancellati_estero)
    w["rapporto_aggiustamento"] = w.aggiustamento / w.saldo_registrato.replace(0, np.nan)
    return w[["anno", "territorio", "aggiustamento", "saldo_registrato", "rapporto_aggiustamento"]]


# ---------- A) rapporti tra coorti ----------

def rapporti_coorti(pop, unita, cintura, acq_u):
    p = pop.copy()
    p["classe"] = np.select([p.eta <= 4, p.eta <= 9], ["p_0_4", "p_5_9"], "altro")
    p = p[p.classe != "altro"]
    p = per_unita(p, unita, cintura, ["anno", "cittadinanza", "classe"], "popolazione")
    tot = p.groupby(["territorio", "anno", "classe"], as_index=False).popolazione.sum()
    p = pd.concat([p, tot.assign(cittadinanza="totale")])
    w = p.pivot_table(index=["territorio", "cittadinanza", "anno"], columns="classe",
                      values="popolazione").reset_index()
    prima = w[["territorio", "cittadinanza", "anno", "p_0_4"]].assign(anno=w.anno + 5)
    rc = w[["territorio", "cittadinanza", "anno", "p_5_9"]].merge(
        prima.rename(columns={"p_0_4": "p_0_4_prima"}), on=["territorio", "cittadinanza", "anno"])
    rc["rapporto"] = rc.p_5_9 / rc.p_0_4_prima
    # tasso medio annuo di acquisizione negli anni di flusso della finestra (t-5 .. t-1)
    tassi = []
    for t in sorted(rc.anno.unique()):
        f = acq_u[acq_u.anno.between(t - 5, t - 1)].groupby("territorio").agg(
            acquisizioni=("acquisizioni", "sum"), pop=("pop_straniera_inizio", "sum"),
            anni_acquisizioni=("anno", "nunique")).reset_index()
        f["tasso_acquisizioni_finestra"] = f.acquisizioni / f["pop"]
        tassi.append(f.assign(anno=t)[["territorio", "anno", "tasso_acquisizioni_finestra",
                                       "anni_acquisizioni"]])
    rc = rc.merge(pd.concat(tassi), on=["territorio", "anno"], how="left")
    # segnali: finestra 1/1/(t-5) - 1/1/t, cioè anni di flusso t-5 .. t-1
    rc["finestra_2020_2021"] = rc.anno.apply(lambda t: any(t - 5 <= a <= t - 1 for a in ANNI_2020_2021))
    rc["cambio_fonte"] = (rc.anno - 5 < ANNO_CAMBIO_FONTE) & (rc.anno >= ANNO_CAMBIO_FONTE)
    rc["stima_2026"] = rc.anno == ANNO_STIMA_POP
    return rc[["anno", "territorio", "cittadinanza", "p_0_4_prima", "p_5_9", "rapporto",
               "tasso_acquisizioni_finestra", "anni_acquisizioni", "finestra_2020_2021",
               "cambio_fonte", "stima_2026"]]


# ---------- B) saldo per età ----------

def leggi_tavole():
    """Tavole di mortalità provinciali complete ISTAT. Restituisce, per (provincia, anno, sesso),
    il vettore delle probabilità di sopravvivenza usate nel saldo, indicizzato per età al
    1/1/(t+1): sopr[0] = L0/l0 (nati nell'anno), sopr[a] = Px(a-1) per a = 1..99,
    sopr[100] = T(101)/T(100) (classe aperta, applicata a chi aveva già 100 anni e oltre)."""
    tav = {}
    for a in ANNI_FLUSSO:
        f = RAW_TVM / f"datiprovincialicompleti{a}.zip"
        if not f.exists():
            sys.exit(f"STOP: manca {f.relative_to(ROOT)}. Scaricalo da "
                     f"https://demo.istat.it/data/tvm/{f.name}")
        z = zipfile.ZipFile(f)
        righe = [l.split(",") for l in z.read(z.namelist()[0]).decode("latin1").splitlines()]
        for r in righe:
            if not r[0].isdigit() or int(r[0]) not in PROVINCE_TVM.values() \
                    or r[2] not in ("Maschi", "Femmine"):
                continue
            tav.setdefault((int(r[0]), a, r[2][0]), []).append(
                (int(r[3]), float(r[4]), float(r[7]), float(r[8])))
    sopr = {}
    for k, v in tav.items():
        d = pd.DataFrame(v, columns=["x", "lx", "Lx", "Px"]).set_index("x").sort_index()
        T = d.Lx[::-1].cumsum()[::-1]
        s = np.empty(ETA_MAX + 1)
        s[0] = d.Lx[0] / d.lx[0]
        s[1:ETA_MAX] = d.Px.loc[0:ETA_MAX - 2].to_numpy()
        s[ETA_MAX] = T[ETA_MAX + 1] / T[ETA_MAX]
        sopr[k] = s
    return sopr


def saldo_eta(pop, bil, unita, cintura, agg_u, sopr):
    p = per_unita(pop, unita, cintura, ["anno", "sesso", "eta"], "popolazione")
    nati = per_unita(bil[bil.voce == "nati"], unita, cintura, ["anno", "sesso"], "valore")
    # solo Torino, cintura e Milano: per Nord-ovest e Italia il saldo per età non si calcola
    p = p[~p.territorio.isin(["nord_ovest", "italia"])]
    w = p.pivot_table(index=["territorio", "sesso", "anno"], columns="eta", values="popolazione")
    righe = []
    for (terr, sesso, t), Pt in w.iterrows():
        if (terr, sesso, t + 1) not in w.index:
            continue
        Pt1 = w.loc[(terr, sesso, t + 1)].to_numpy()
        Pt = Pt.to_numpy()
        n = nati[(nati.territorio == terr) & (nati.sesso == sesso) & (nati.anno == t)].valore
        # base = chi può arrivare all'età a al 1/1/(t+1), prima della mortalità
        base = np.empty(ETA_MAX + 1)
        base[0] = n.iloc[0]
        base[1:ETA_MAX] = Pt[0:ETA_MAX - 1]
        base[ETA_MAX] = Pt[ETA_MAX - 1] + Pt[ETA_MAX]
        s = sopr[(PROVINCE_TVM["milano" if terr == COD_MILANO else "torino"], t, sesso)]
        attesi = s * base
        attesi[ETA_MAX] = s[ETA_MAX - 1] * Pt[ETA_MAX - 1] + s[ETA_MAX] * Pt[ETA_MAX]
        righe.append(pd.DataFrame({"anno": t, "territorio": terr, "sesso": sesso,
                                   "eta": np.arange(ETA_MAX + 1), "base": base.astype(int),
                                   "sopravvivenza": s, "attesi": attesi,
                                   "osservati": Pt1.astype(int)}))
    s = pd.concat(righe, ignore_index=True)
    s["saldo_residuo"] = s.osservati - s.attesi
    s["pop_media"] = (s.base + s.osservati) / 2
    s["anni_2020_2021"] = s.anno.isin(ANNI_2020_2021)
    s["cambio_fonte"] = s.anno + 1 == ANNO_CAMBIO_FONTE   # flussi 2018: da RIC (2018) a POSAS (2019)
    s["aggiustamento_presente"] = s.anno.isin(ANNI_AGGIUSTAMENTO)
    s["provvisorio"] = s.anno == ANNO_BILANCIO_PROVVISORIO
    s = s.merge(agg_u[["anno", "territorio", "rapporto_aggiustamento"]], on=["anno", "territorio"],
                how="left")
    return s


def main():
    comuni, unita, cintura, pop, bil = carica()
    ok = True
    def check(cond, msg):
        nonlocal ok
        ok &= bool(cond)
        print(f"  {'OK  ' if cond else 'FAIL'} {msg}")

    # acquisizioni
    acq_c = tabella_acquisizioni(bil, unita, cintura, "comune")
    acq_u = tabella_acquisizioni(bil, unita, cintura, "unita")
    print("[acquisizioni di cittadinanza]")
    anni = range(int(bil.anno.min()), int(bil.anno.max()) + 1)
    attese = pd.MultiIndex.from_product([anni, sorted(bil.territorio.unique())])
    presenti = acq_c.dropna(subset=["acquisizioni"]).set_index(["anno", "territorio"]).index
    mancanti = attese.difference(presenti)
    check(len(mancanti) == 0, f"dato presente per ogni comune/territorio e anno {anni.start}-{anni.stop - 1}"
          + ("" if len(mancanti) == 0 else f"; MANCANTI: {list(mancanti)}"))
    t = acq_u[acq_u.territorio.isin(["001272", "cintura", "015146", "nord_ovest", "italia"])]
    print(t.pivot(index="anno", columns="territorio", values="tasso")
          .to_string(float_format=lambda x: f"{100 * x:.1f}%"))

    # aggiustamento
    agg_c = tabella_aggiustamento(bil, unita, cintura, "comune")
    agg_u = tabella_aggiustamento(bil, unita, cintura, "unita")
    print(f"\n[aggiustamento / saldo migratorio registrato, 2019-2024: casi oltre il "
          f"{SOGLIA_AGGIUSTAMENTO:.0%} in valore assoluto, per comune]")
    nomi = dict(zip(comuni.cod_istat, comuni.comune)) | {"nord_ovest": "Nord-ovest", "italia": "Italia",
                                                         "resto_cm": "Resto Città metropolitana"}
    agg_c["oltre_soglia"] = agg_c.rapporto_aggiustamento.abs() > SOGLIA_AGGIUSTAMENTO
    agg_u["oltre_soglia"] = agg_u.rapporto_aggiustamento.abs() > SOGLIA_AGGIUSTAMENTO
    com = agg_c[~agg_c.territorio.isin(["nord_ovest", "italia", "resto_cm"])]
    nulli = com[com.rapporto_aggiustamento.isna()]
    print(f"       comuni: {com.oltre_soglia.sum()} casi su {com.rapporto_aggiustamento.notna().sum()} "
          f"(comune x anno), elenco completo in data/clean/aggiustamento.csv (oltre_soglia)")
    print(f"       saldo registrato nullo, rapporto non calcolabile: "
          + (", ".join(f"{nomi[t]} {a} (aggiustamento {g})" for a, t, g in
                       nulli[["anno", "territorio", "aggiustamento"]].itertuples(index=False)) or "nessuno"))
    print("       casi oltre soglia per anno: "
          + ", ".join(f"{a}: {n}/{m}" for a, n, m in com.groupby("anno").agg(
              n=("oltre_soglia", "sum"), m=("rapporto_aggiustamento", "count")).itertuples()))
    print("       territori principali (rapporto aggiustamento / saldo registrato):")
    princ = agg_u[agg_u.territorio.isin(["001272", "cintura", "015146", "nord_ovest", "italia"])]
    print(princ.pivot(index="anno", columns="territorio", values="rapporto_aggiustamento")
          .to_string(float_format=lambda x: f"{x:.2f}"))

    # A) rapporti tra coorti
    rc = rapporti_coorti(pop, unita, cintura, acq_u)
    print("\n[rapporti tra coorti]")
    n_attese = rc.territorio.nunique() * 3 * len(range(2007, 2027))
    check(len(rc) == n_attese and rc.rapporto.notna().all(),
          f"{len(rc)} righe = {rc.territorio.nunique()} territori x 3 cittadinanze x 20 anni, senza mancanti")
    fin = rc.drop_duplicates("anno").set_index("anno")[["finestra_2020_2021", "cambio_fonte", "stima_2026"]]
    check(fin.index[fin.finestra_2020_2021].tolist() == list(range(2021, 2027)),
          f"finestre con il 2020-2021: {fin.index[fin.finestra_2020_2021].tolist()}")
    print(f"       finestre a cavallo del cambio di fonte: {fin.index[fin.cambio_fonte].tolist()}")
    manc = rc[rc.anni_acquisizioni.fillna(0) < 5]
    check(manc.empty, "tasso di acquisizione calcolato su 5 anni in ogni finestra"
          + ("" if manc.empty else f" (finestre incomplete: {len(manc)})"))
    princ = rc[rc.territorio.isin(["001272", "cintura", "015146", "nord_ovest", "italia"])]
    print("       rapporto tra coorti, territori principali (righe: anno t; finestra t-5 -> t):")
    print(princ.pivot_table(index="anno", columns=["cittadinanza", "territorio"], values="rapporto")
          .to_string(float_format=lambda x: f"{x:.3f}"))
    est = rc[(rc.cittadinanza == "totale") & ~rc.rapporto.between(*RC_ESTREMI)].copy()
    est["comune"] = est.territorio.map(nomi)
    print(f"       valori estremi (totale cittadinanze, fuori da {RC_ESTREMI}): {len(est)}")
    if len(est):
        print(est[["anno", "territorio", "comune", "p_0_4_prima", "p_5_9", "rapporto"]]
              .to_string(index=False, float_format=lambda x: f"{x:.3f}"))

    # B) saldo per età
    print("\n[tavole di mortalità]")
    sopr = leggi_tavole()
    attese_k = {(p, a, x) for p in PROVINCE_TVM.values() for a in ANNI_FLUSSO for x in "MF"}
    check(set(sopr) == attese_k, f"tavole presenti per {len(sopr)} combinazioni provincia x anno x "
          f"sesso (attese {len(attese_k)}, anni {ANNI_FLUSSO.start}-{ANNI_FLUSSO.stop - 1})")
    v = np.concatenate(list(sopr.values()))
    check(((v > 0) & (v <= 1)).all() and len(v) == len(sopr) * (ETA_MAX + 1),
          f"probabilità di sopravvivenza tra 0 e 1 per ogni età 0-{ETA_MAX} "
          f"(min {v.min():.4f})")

    s = saldo_eta(pop, bil, unita, cintura, agg_u, sopr)
    print("\n[saldo per età con i rapporti di sopravvivenza: controllo sui totali]")
    voci = ["iscritti_interno", "cancellati_interno", "iscritti_estero", "cancellati_estero",
            "variazioni_territoriali", "aggiustamento", "morti"]
    b = per_unita(bil[bil.voce.isin(voci)], unita, cintura, ["anno", "sesso", "voce"], "valore")
    b = b.pivot_table(index=["territorio", "sesso", "anno"], columns="voce", values="valore",
                      aggfunc="sum").fillna(0)
    saldo_bil = (b.iscritti_interno - b.cancellati_interno + b.iscritti_estero - b.cancellati_estero
                 + b.variazioni_territoriali + b.aggiustamento)
    g = s.groupby(["territorio", "sesso", "anno"])
    c = pd.concat([g.saldo_residuo.sum().rename("somma_S"), saldo_bil.rename("saldo_bil"),
                   b.morti.rename("morti_osservati"),
                   (g.base.sum() - g.attesi.sum()).rename("morti_attesi")], axis=1, join="inner")
    scarto = c.somma_S - c.saldo_bil - (c.morti_attesi - c.morti_osservati)
    check(np.allclose(scarto, 0, atol=1e-6),
          f"somma per età dei saldi - saldo del bilancio = morti attesi - morti osservati, "
          f"in {len(c)} righe territorio x sesso x anno")
    m = c.reset_index()
    m = m[m.territorio.isin(["001272", "cintura", COD_MILANO])].groupby(["territorio", "anno"])[
        ["morti_attesi", "morti_osservati"]].sum()
    m["diff_pct"] = 100 * (m.morti_attesi - m.morti_osservati) / m.morti_osservati
    print("       morti attesi dalle tavole provinciali - morti osservati, in % dei morti osservati:")
    print(m.diff_pct.unstack("territorio").to_string(float_format=lambda x: f"{x:+.1f}"))
    tot = m.groupby(level="territorio")[["morti_attesi", "morti_osservati"]].sum()
    tot["diff_pct"] = 100 * (tot.morti_attesi - tot.morti_osservati) / tot.morti_osservati
    print("       totale 2002-2025:", ", ".join(f"{t} {r.diff_pct:+.1f}%" for t, r in tot.iterrows()))
    check(s.groupby(["territorio", "sesso"]).anno.nunique().eq(24).all(),
          "24 anni di flusso (2002-2025) per ogni territorio e sesso")
    nulli_u = set(agg_u.loc[agg_u.saldo_registrato == 0, ["anno", "territorio"]]
                  .itertuples(index=False, name=None))
    atteso = s.aggiustamento_presente & ~pd.Series(list(zip(s.anno, s.territorio))).isin(nulli_u)
    check(s.rapporto_aggiustamento.notna().eq(atteso).all(),
          "rapporto_aggiustamento presente negli anni con aggiustamento, tranne dove il saldo "
          f"registrato è zero ({sorted(nulli_u)})")

    if not ok:
        sys.exit("\nSTOP: almeno un controllo non è passato, output non scritti.")
    acq_c.to_csv(CLEAN / "acquisizioni.csv", index=False)
    agg_c.to_csv(CLEAN / "aggiustamento.csv", index=False)
    rc.sort_values(["territorio", "cittadinanza", "anno"]).to_csv(CLEAN / "rapporti_coorti.csv",
                                                                  index=False)
    s.sort_values(["territorio", "sesso", "anno", "eta"]).to_csv(CLEAN / "saldo_eta.csv", index=False)
    print(f"\nscritti: acquisizioni.csv ({len(acq_c)}), aggiustamento.csv ({len(agg_c)}), "
          f"rapporti_coorti.csv ({len(rc)}), saldo_eta.csv ({len(s)})")


if __name__ == "__main__":
    main()
