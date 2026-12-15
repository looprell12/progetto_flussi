"""PASSO 2: popolazione residente al 1° gennaio per comune, sesso, età singola e cittadinanza
-> data/clean/popolazione.csv

Fonti (demo.istat.it, scaricate in data/raw/istat_popolazione/ se assenti, mai modificate):
  RIC     ricostruzione intercensuaria 2002-2019: comune/ripartizione, sesso, età, cittadinanza
  POSAS   popolazione residente 2019-2026, base censimento permanente: totale, senza cittadinanza
  STRASA  popolazione straniera residente 2019-2026
Dal 2019 gli italiani si ricavano per differenza: POSAS - STRASA, cella per cella.
Il 2019 è in entrambe le serie: si usa una sola fonte, scelta in FONTE_2019 dopo il confronto
che lo script stampa. Finché FONTE_2019 è None lo script si ferma senza scrivere l'output.

Uso: .venv\\Scripts\\python.exe src/02_popolazione.py
"""

import io
import re
import sys
import zipfile
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/istat_popolazione"
CLEAN = ROOT / "data/clean"
BASE = "https://demo.istat.it/data"

ANNI_POSAS = range(2019, 2027)
FONTE_2019 = "posas_strasa"  # scelta del 2026-12-15: le due fonti coincidono in ogni cella
ANNI_STIMA = {2026}  # anni che ISTAT diffonde come stima provvisoria: fonte = "posas_strasa_stima"
ETA_MAX = 100      # 100 = 100 anni e oltre, in tutte le fonti

RIC_COMUNI = "PopolazioneEta-Territorio-Comuni.zip"
RIC_RIPART = "PopolazioneEta-Territorio-Italia-Ripartizioni.zip"
RIPARTIZIONI = {"Nord-ovest": "nord_ovest"}
CITT_RIC = {"Tutte le cittadinanze": "totale", "Cittadinanza italiana": "italiana",
            "Cittadinanza straniera": "straniera"}
SESSO = {"Maschi": "M", "Femmine": "F", "Totale": "T"}


def file_da_scaricare():
    f = {RIC_COMUNI: f"{BASE}/ricostruzione/{RIC_COMUNI}",
         RIC_RIPART: f"{BASE}/ricostruzione/{RIC_RIPART}"}
    for a in ANNI_POSAS:
        for d, pre in [("posas", "POSAS"), ("strasa", "STRASA")]:
            for liv in ["Comuni", "Ripartizioni"]:
                nome = f"{pre}_{a}_it_{liv}.zip"
                f[nome] = f"{BASE}/{d}/{nome}"
    return f


def scarica():
    RAW.mkdir(parents=True, exist_ok=True)
    for nome, url in file_da_scaricare().items():
        dest = RAW / nome
        if dest.exists():
            continue
        r = requests.get(url, timeout=600)
        if r.status_code != 200:
            sys.exit(f"Download fallito ({r.status_code}): {url}\nScaricalo a mano e salvalo in {dest}")
        dest.write_bytes(r.content)
        print(f"scaricato {nome}")


# ---------- ricostruzione 2002-2019 ----------

def parse_ric(testo, codici=None):
    """File RIC 'vista per territorio': blocchi per anno x cittadinanza, sezioni per sesso.
    Restituisce righe (territorio, anno, cittadinanza, sesso, eta, popolazione)."""
    righe = []
    anno = citt = sesso = None
    for l in testo.splitlines():
        m = re.match(r'"(.+?) - Anno: (\d{4})', l)
        if m:
            citt, anno = CITT_RIC[m.group(1)], int(m.group(2))
            continue
        m = re.match(r"Codice [a-z]+;[A-Za-z]+;(Totale|Maschi|Femmine)$", l)
        if m:
            sesso = SESSO[m.group(1)]
            continue
        campi = l.split(";")
        if len(campi) < ETA_MAX + 3 or l.startswith("Territorio"):
            continue
        cod = campi[0] if campi[0] else "italia"  # la riga ';Totale;...' è l'Italia (o la provincia)
        if codici is not None and cod not in codici:
            continue
        valori = [int(v) for v in campi[2:ETA_MAX + 3]]
        righe += [(cod, anno, citt, sesso, e, v) for e, v in enumerate(valori)]
    return pd.DataFrame(righe, columns=["territorio", "anno", "cittadinanza", "sesso", "eta",
                                        "popolazione"])


K_RIC = ["anno", "cittadinanza", "sesso", "eta"]


def resto_cm(df, codici, col_cod, chiavi, valori):
    """Area 'resto_cm': comuni della provincia 001 (Città metropolitana di Torino) esclusi i
    comuni selezionati. Dal 2002 nessun comune è entrato o uscito dalla provincia."""
    r = df[df[col_cod].str.fullmatch(r"001\d{3}") & ~df[col_cod].isin(codici)]
    return r.groupby(chiavi, as_index=False)[valori].sum().assign(**{col_cod: "resto_cm"})


def leggi_ric(codici):
    z = zipfile.ZipFile(RAW / RIC_COMUNI)
    parti = []
    for prov in ["Torino", "Milano"]:
        testo = z.read(f"PopolazioneEta-Territorio-ComuniProvincia_{prov}.csv").decode("latin1")
        if prov == "Torino":
            tutti = parse_ric(testo)
            # la riga ';Totale;' del file provinciale è il totale della provincia
            prov_tot = tutti[tutti.territorio == "italia"].assign(territorio="provincia_001")
            parti += [tutti[tutti.territorio.isin(codici)],
                      resto_cm(tutti, codici, "territorio", K_RIC, "popolazione"), prov_tot]
        else:
            parti.append(parse_ric(testo, codici))
    com = pd.concat(parti)
    zr = zipfile.ZipFile(RAW / RIC_RIPART)
    rip = parse_ric(zr.read(zr.namelist()[0]).decode("latin1"))
    rip["territorio"] = rip.territorio.replace({"1": "nord_ovest"})
    return com, rip


# ---------- POSAS e STRASA 2019-2026 ----------

def leggi_istat_annuale(nome, col_m, col_f):
    z = zipfile.ZipFile(RAW / nome)
    raw = z.read(z.namelist()[0])
    # i file fino al 2025 sono in latin1, quelli del 2026 in UTF-8 con BOM
    enc = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "latin1"
    titolo = raw.decode(enc).splitlines()[0]
    df = pd.read_csv(io.BytesIO(raw), sep=";", skiprows=1, dtype=str, encoding=enc,
                     keep_default_na=False)
    df = df.rename(columns={df.columns[0]: "cod", df.columns[1]: "nome", df.columns[2]: "eta"})
    df = df[df.eta.str.fullmatch(r"\d+")]       # toglie le note a piè di file
    df["eta"] = df.eta.astype(int)
    df = df[df.eta != 999]                        # 999 = totale per età
    out = df[["cod", "nome", "eta"]].copy()
    out["M"] = df[col_m].astype(int)
    out["F"] = df[col_f].astype(int)
    return out, titolo


def leggi_posas_strasa(codici):
    parti, titoli = [], {}
    for a in ANNI_POSAS:
        for liv in ["Comuni", "Ripartizioni"]:
            tot, t1 = leggi_istat_annuale(f"POSAS_{a}_it_{liv}.zip", "Totale maschi", "Totale femmine")
            stra, t2 = leggi_istat_annuale(f"STRASA_{a}_it_{liv}.zip", "Maschi", "Femmine")
            titoli[(a, "POSAS")], titoli[(a, "STRASA")] = t1, t2
            if liv == "Comuni":
                tot = pd.concat([tot[tot.cod.isin(codici)],
                                 resto_cm(tot, codici, "cod", ["eta"], ["M", "F"])])
                stra = pd.concat([stra[stra.cod.isin(codici)],
                                  resto_cm(stra, codici, "cod", ["eta"], ["M", "F"])])
            else:
                # Italia = somma delle cinque ripartizioni (i file non hanno la riga Italia)
                def con_italia(d):
                    it = d.groupby("eta", as_index=False)[["M", "F"]].sum().assign(cod="italia")
                    d = d[d.nome == "Nord-ovest"].assign(cod="nord_ovest")
                    return pd.concat([d, it])
                tot, stra = con_italia(tot), con_italia(stra)
            m = tot.merge(stra, on=["cod", "eta"], how="left", suffixes=("_tot", "_str"),
                          validate="one_to_one")
            for s in ["M", "F"]:
                m[f"{s}_str"] = m[f"{s}_str"].fillna(0).astype(int)  # comune senza stranieri
                m[f"{s}_ita"] = m[f"{s}_tot"] - m[f"{s}_str"]
            lungo = m.melt(id_vars=["cod", "eta"],
                           value_vars=["M_ita", "F_ita", "M_str", "F_str"],
                           var_name="sc", value_name="popolazione")
            lungo["sesso"] = lungo.sc.str[0]
            lungo["cittadinanza"] = lungo.sc.str[2:].map({"ita": "italiana", "str": "straniera"})
            lungo["anno"] = a
            parti.append(lungo.rename(columns={"cod": "territorio"}).drop(columns="sc"))
    return pd.concat(parti, ignore_index=True), titoli


# ---------- confronto 2019 ----------

def confronto_2019(ric, pos, comuni):
    area = dict(zip(comuni.cod_istat, comuni.area))
    def aggrega(d):
        d = d[d.anno == 2019].copy()
        d["gruppo"] = d.territorio.map(lambda t: area.get(t, t))
        d["classe"] = pd.cut(d.eta, [-1, 5, 24, 44, ETA_MAX], labels=["0-5", "6-24", "25-44", "45+"])
        return d
    r, p = aggrega(ric), aggrega(pos)
    righe = []
    for classe in [None, "0-5", "25-44"]:
        for citt in ["italiana", "straniera"]:
            rr = r[(r.cittadinanza == citt) & ((r.classe == classe) if classe else True)]
            pp = p[(p.cittadinanza == citt) & ((p.classe == classe) if classe else True)]
            a = rr.groupby("gruppo").popolazione.sum()
            b = pp.groupby("gruppo").popolazione.sum()
            for g in ["torino", "cintura", "milano", "nord_ovest", "italia"]:
                righe.append((classe or "tutte", citt, g, a[g], b[g], b[g] - a[g],
                              100 * (b[g] - a[g]) / a[g]))
    t = pd.DataFrame(righe, columns=["eta", "cittadinanza", "area", "ric_2019", "posas_strasa_2019",
                                     "diff", "diff_pct"])
    print("\n[confronto 1/1/2019: RIC contro POSAS/STRASA]")
    print(t.to_string(index=False, float_format=lambda x: f"{x:.2f}"))

    # differenza massima a livello di singolo comune, per età singola e per totale
    rc = ric[(ric.anno == 2019) & ric.territorio.isin(comuni.cod_istat)]
    pc = pos[(pos.anno == 2019) & pos.territorio.isin(comuni.cod_istat)]
    k = ["territorio", "sesso", "eta", "cittadinanza"]
    c = rc.merge(pc, on=k, suffixes=("_ric", "_pos"))
    c["d"] = c.popolazione_pos - c.popolazione_ric
    print(f"\n       celle comune x sesso x età x cittadinanza: {len(c)}; identiche: "
          f"{(c.d == 0).sum()}; differenza assoluta massima: {c.d.abs().max()}")
    tc = c.groupby("territorio")[["popolazione_ric", "popolazione_pos"]].sum()
    tc["pct"] = 100 * (tc.popolazione_pos - tc.popolazione_ric) / tc.popolazione_ric
    print(f"       per comune, differenza % sul totale: min {tc.pct.min():.2f}, max {tc.pct.max():.2f}")
    return t


def main():
    scarica()
    comuni = pd.read_csv(ROOT / "data/ref/comuni.csv", dtype=str, keep_default_na=False)
    codici = set(comuni.cod_istat)

    ric_com, ric_rip = leggi_ric(codici)
    ric_all = pd.concat([ric_com, ric_rip[ric_rip.territorio.isin(["nord_ovest", "italia"])]])
    pos, titoli = leggi_posas_strasa(codici)

    print("[controlli sulla ricostruzione]")
    ok = True
    def check(cond, msg):
        nonlocal ok
        ok &= bool(cond)
        print(f"  {'OK  ' if cond else 'FAIL'} {msg}")

    k = ["territorio", "anno", "cittadinanza", "eta"]
    w = ric_all.pivot_table(index=k, columns="sesso", values="popolazione", aggfunc="sum")
    check((w["M"] + w["F"] == w["T"]).all(),"RIC: maschi + femmine = totale in ogni cella")
    w = ric_all[ric_all.sesso != "T"].pivot_table(index=["territorio", "anno", "sesso", "eta"],
                                                  columns="cittadinanza", values="popolazione")
    check((w.italiana + w.straniera == w.totale).all(), "RIC: italiani + stranieri = totale in ogni cella")
    rr = ric_rip[(ric_rip.sesso == "T") & (ric_rip.cittadinanza == "totale")]
    s = rr[rr.territorio != "italia"].groupby(["anno", "eta"]).popolazione.sum()
    i = rr[rr.territorio == "italia"].set_index(["anno", "eta"]).popolazione
    check(s.equals(i.loc[s.index]), "RIC: Italia = somma delle 5 ripartizioni, ogni anno ed età")
    prov = ric_all[ric_all.territorio == "provincia_001"].set_index(K_RIC).popolazione
    to = ric_all[ric_all.territorio.str.fullmatch(r"001\d{3}") | (ric_all.territorio == "resto_cm")]
    to = to.groupby(K_RIC).popolazione.sum()
    check(to.reindex(prov.index).equals(prov),
          "RIC: resto_cm + Torino + 40 comuni = totale della provincia 001, in ogni cella")
    ric_all = ric_all[ric_all.territorio != "provincia_001"]
    mp = ric_com[(ric_com.territorio == "001316") & (ric_com.sesso == "T")
                 & (ric_com.cittadinanza == "totale")].groupby("anno").popolazione.sum()
    print(f"       Mappano in RIC: zero fino al {mp[mp == 0].index.max()}, "
          f"primo anno con residenti {mp[mp > 0].index.min()} ({mp[mp > 0].iloc[0]} abitanti)")

    print("\n[controlli su POSAS/STRASA]")
    neg = pos[pos.popolazione < 0]
    check(neg.empty, f"nessun valore negativo di italiani (POSAS - STRASA): {len(neg)} celle negative")
    if not neg.empty:
        print(neg.groupby(["anno", "territorio"]).size().to_string())
    stime = sorted({a for (a, f), t in titoli.items() if "stima" in t.lower()})
    check(set(stime) == ANNI_STIMA, f"anni marcati come 'stima' nel titolo dei file: {stime} "
          f"(attesi {sorted(ANNI_STIMA)})")
    for a in stime:
        print(f"         {a}: {titoli[(a, 'POSAS')]}")

    ric = ric_all[(ric_all.sesso != "T") & (ric_all.cittadinanza != "totale")]
    confronto_2019(ric, pos, comuni)
    k = ["territorio", "sesso", "eta", "cittadinanza"]
    r19 = ric[(ric.anno == 2019) & (ric.territorio == "resto_cm")].set_index(k).popolazione
    p19 = pos[(pos.anno == 2019) & (pos.territorio == "resto_cm")].set_index(k).popolazione
    check(r19.sort_index().equals(p19.sort_index()),
          f"resto_cm: RIC 2019 = POSAS/STRASA 2019 in tutte le {len(r19)} celle")

    if FONTE_2019 is None:
        sys.exit("\nSTOP: scegliere la fonte del 2019 (FONTE_2019 = 'ric' o 'posas_strasa'). "
                 "data/clean/popolazione.csv non scritto.")

    ric = ric[ric.anno <= 2019].assign(fonte="ric")
    pos = pos.assign(fonte=pos.anno.map(lambda a: "posas_strasa_stima" if a in ANNI_STIMA
                                        else "posas_strasa"))
    if FONTE_2019 == "ric":
        pos = pos[pos.anno > 2019]
    else:
        ric = ric[ric.anno < 2019]
    out = pd.concat([ric, pos], ignore_index=True)
    out = out[["anno", "territorio", "sesso", "eta", "cittadinanza", "popolazione", "fonte"]]

    print("\n[controlli sull'output]")
    terr = sorted(codici) + ["resto_cm", "nord_ovest", "italia"]
    attese = len(terr) * len(range(2002, 2027)) * 2 * (ETA_MAX + 1) * 2
    check(len(out) == attese and not out.duplicated(["anno", "territorio", "sesso", "eta",
                                                       "cittadinanza"]).any(),
          f"righe {len(out)} = attese {attese} (territori x anni 2002-2026 x sesso x età x cittadinanza)")
    check(out.popolazione.notna().all(), "nessun valore mancante")
    if not ok:
        sys.exit("\nSTOP: almeno un controllo non è passato, output non scritto.")
    CLEAN.mkdir(parents=True, exist_ok=True)
    out.sort_values(["territorio", "anno", "cittadinanza", "sesso", "eta"]).to_csv(
        CLEAN / "popolazione.csv", index=False)
    print(f"\nscritto data/clean/popolazione.csv ({len(out)} righe)")


if __name__ == "__main__":
    main()
