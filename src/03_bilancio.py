"""PASSO 3: bilancio demografico annuale per comune, sesso e cittadinanza -> data/clean/bilancio.csv

Fonti (demo.istat.it, scaricate in data/raw/istat_bilancio/ se assenti, mai modificate):
  RBD     bilancio ricostruito 2002-2018, per comune (tutta Italia), sesso, cittadinanza
  P2      bilancio demografico 2019-2025, tutti i residenti, per comune e ripartizione
  P3      bilancio demografico 2019-2025, stranieri, per comune e ripartizione
  Il bilancio 2025 è provvisorio: ha un formato diverso (niente aggiustamento statistico, voci
  "per altri motivi", tenute come nota_* fuori dall'equazione) e si marca con
  fonte = p2_p3_provvisorio.

Regole:
  - anno = anno dei flussi; pop_inizio al 1/1/anno, pop_fine al 31/12/anno;
  - dal 2019 italiani = P2 - P3, voce per voce;
  - aggiustamento statistico e variazioni territoriali restano voci a sé;
  - acquisizioni di cittadinanza col segno dell'effetto: + italiani, - stranieri;
  - una voce che la fonte non ha non compare (non si scrive zero).

Uso: .venv\\Scripts\\python.exe src/03_bilancio.py
"""

import io
import re
import sys
import zipfile
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/istat_bilancio"
CLEAN = ROOT / "data/clean"
BASE = "https://demo.istat.it/data"

ANNI_RBD = range(2002, 2019)
ANNI_P = range(2019, 2026)
ANNI_PROVVISORI = {2025}
RIPARTIZIONI_5 = ["Nord-ovest", "Nord-est", "Centro", "Sud", "Isole"]

VOCI = ["pop_inizio", "nati", "morti", "iscritti_interno", "cancellati_interno",
        "iscritti_estero", "cancellati_estero", "acquisizioni_cittadinanza",
        "variazioni_territoriali", "aggiustamento", "nota_iscritti_altri_motivi",
        "nota_cancellati_altri_motivi", "pop_fine"]
SEGNO = {"nati": 1, "morti": -1, "iscritti_interno": 1, "cancellati_interno": -1,
         "iscritti_estero": 1, "cancellati_estero": -1, "acquisizioni_cittadinanza": 1,
         "variazioni_territoriali": 1, "aggiustamento": 1}
# le voci nota_* (solo 2025) non entrano nell'equazione: verificato che il bilancio si chiude
# senza di esse in tutte le righe del 2025, e non si chiude se le si aggiunge

# colonne P2/P3: "<voce> - <Maschi|Femmine|Totale>[ (v)]"; si confronta in minuscolo
VOCI_P = [
    (r"popolazione censita al 1", "pop_inizio"),
    (r"nati vivi$", "nati"),
    (r"morti$", "morti"),
    (r"immigrati da altro comune$", "iscritti_interno"),
    (r"emigrati per altro comune$", "cancellati_interno"),
    (r"immigrati dall'estero$", "iscritti_estero"),
    (r"emigrati per l'estero$", "cancellati_estero"),
    (r"acquisizioni della cittadinanza italiana$", "acquisizioni_cittadinanza"),
    (r"unit.+variazioni territoriali$", "variazioni_territoriali"),
    (r"aggiustamento statistico$", "aggiustamento"),
    (r"iscritti in anagrafe per altri motivi$", "nota_iscritti_altri_motivi"),
    (r"cancellati dall'anagrafe per altri motivi$", "nota_cancellati_altri_motivi"),
    (r"popolazione (censita )?al 31 dicembre$", "pop_fine"),
]
VOCI_RBD = {"Popolazione inizio periodo": "pop_inizio", "Nati": "nati", "Morti": "morti",
            "Iscritti dall'interno": "iscritti_interno",
            "Cancellati per l'interno": "cancellati_interno",
            "Iscritti dall'estero": "iscritti_estero",
            "Cancellati per l'estero": "cancellati_estero",
            "Acquisizioni di cittadinanza italiana": "acquisizioni_cittadinanza",
            "Popolazione fine periodo": "pop_fine"}


def file_da_scaricare():
    f = {f"RBD-Dataset-{a}.csv.zip": f"{BASE}/ricostruzione/RBD-Dataset-{a}.csv.zip"
         for a in ANNI_RBD}
    for a in ANNI_P:
        for d, pre in [("p2", "P2"), ("p3", "P3")]:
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
        r = requests.get(url, timeout=300)
        if r.status_code != 200:
            sys.exit(f"Download fallito ({r.status_code}): {url}\nScaricalo a mano e salvalo in {dest}")
        dest.write_bytes(r.content)
        print(f"scaricato {nome}")


def leggi_zip(nome):
    z = zipfile.ZipFile(RAW / nome)
    raw = z.read(z.namelist()[0])
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace")
    return raw.decode("latin1")


# ---------- RBD 2002-2018 ----------

def leggi_rbd(codici):
    parti = []
    for a in ANNI_RBD:
        df = pd.read_csv(io.StringIO(leggi_zip(f"RBD-Dataset-{a}.csv.zip")), sep=";", dtype=str,
                         keep_default_na=False)
        df = df[(df.Sesso != "Maschi e femmine") & (df.Cittadinanza != "Tutte")]
        for c in VOCI_RBD:
            df[c] = df[c].astype(int)
        df["sesso"] = df.Sesso.map({"Maschi": "M", "Femmine": "F"})
        df["cittadinanza"] = df.Cittadinanza.map({"Italiana": "italiana", "Straniera": "straniera"})
        # per gli stranieri l'acquisizione è un'uscita
        stra = df.cittadinanza == "straniera"
        df.loc[stra, "Acquisizioni di cittadinanza italiana"] *= -1
        k = ["sesso", "cittadinanza"]
        # il file ha anche righe aggregate (province, regioni, ripartizioni, Italia) con il
        # codice comune vuoto: per Nord-ovest e Italia si sommano solo i comuni
        df = df[df["Codice comune"].str.fullmatch(r"\d{6}")]
        com = df[df["Codice comune"].isin(codici)].rename(columns={"Codice comune": "territorio"})
        # resto della Città metropolitana: provincia 001 senza i comuni selezionati
        rc = df[df["Codice comune"].str.startswith("001") & ~df["Codice comune"].isin(codici)]
        rc = rc.groupby(k, as_index=False)[list(VOCI_RBD)].sum()
        no = df[df["Codice ripartizione"] == "1"].groupby(k, as_index=False)[list(VOCI_RBD)].sum()
        it = df.groupby(k, as_index=False)[list(VOCI_RBD)].sum()
        d = pd.concat([com[["territorio"] + k + list(VOCI_RBD)], rc.assign(territorio="resto_cm"),
                       no.assign(territorio="nord_ovest"), it.assign(territorio="italia")])
        parti.append(d.assign(anno=a))
    w = pd.concat(parti).rename(columns=VOCI_RBD)
    return w.melt(id_vars=["anno", "territorio", "sesso", "cittadinanza"], var_name="voce",
                  value_name="valore").assign(fonte="rbd")


# ---------- P2 / P3 2019-2025 ----------

def leggi_p(nome):
    """Restituisce (cod, nome, sesso, voce, valore) per M e F."""
    t = leggi_zip(nome).splitlines()
    df = pd.read_csv(io.StringIO("\n".join(t[1:])), sep=";", dtype=str, keep_default_na=False)
    df = df[df.iloc[:, 0].str.fullmatch(r"\d+")]  # toglie le note a piè di file
    righe = []
    for col in df.columns[2:]:
        m = re.match(r"(.+) - (Maschi|Femmine|Totale)( \(v\))?$", col)
        if not m or m.group(2) == "Totale":
            continue
        etichetta = m.group(1).lower().replace(" (v)", "")  # in P3 2025 "(v)" precede il sesso
        voce = next((v for pat, v in VOCI_P if re.search(pat, etichetta)), None)
        if voce is None:
            continue
        righe.append(pd.DataFrame({"cod": df.iloc[:, 0], "nome": df.iloc[:, 1].str.strip('"'),
                                   "sesso": m.group(2)[0], "voce": voce,
                                   "valore": df[col].astype(int)}))
    return pd.concat(righe)


def leggi_p2_p3(codici):
    parti = []
    for a in ANNI_P:
        pezzi = {}
        for pre in ["P2", "P3"]:
            tutti = leggi_p(f"{pre}_{a}_it_Comuni.zip")
            com = tutti[tutti.cod.isin(codici)].rename(columns={"cod": "territorio"})
            rc = tutti[tutti.cod.str.startswith("001") & ~tutti.cod.isin(codici)]
            rc = rc.groupby(["sesso", "voce"], as_index=False).valore.sum().assign(territorio="resto_cm")
            com = pd.concat([com, rc])
            rip = leggi_p(f"{pre}_{a}_it_Ripartizioni.zip")
            rip = rip[rip.nome.isin(RIPARTIZIONI_5)]
            k = ["sesso", "voce"]
            it = rip.groupby(k, as_index=False).valore.sum().assign(territorio="italia")
            no = rip[rip.nome == "Nord-ovest"].assign(territorio="nord_ovest")
            pezzi[pre] = pd.concat([com, no, it])[["territorio", "sesso", "voce", "valore"]]
        k = ["territorio", "sesso", "voce"]
        m = pezzi["P2"].merge(pezzi["P3"], on=k, how="outer", suffixes=("_tot", "_str"),
                              validate="one_to_one")
        # P2 non ha le acquisizioni: per il totale valgono zero
        m.loc[m.voce == "acquisizioni_cittadinanza", "valore_tot"] = 0
        if m.valore_tot.isna().any() or m.valore_str.isna().any():
            mancanti = m[m.valore_tot.isna() | m.valore_str.isna()]
            sys.exit(f"STOP: celle presenti in P2 ma non in P3 (o viceversa), anno {a}:\n{mancanti}")
        acq = m.voce == "acquisizioni_cittadinanza"
        ita = m.assign(cittadinanza="italiana",
                       valore=(m.valore_tot - m.valore_str).where(~acq, m.valore_str))
        stra = m.assign(cittadinanza="straniera", valore=m.valore_str.where(~acq, -m.valore_str))
        fonte = "p2_p3_provvisorio" if a in ANNI_PROVVISORI else "p2_p3"
        for d in (ita, stra):
            parti.append(d[["territorio", "sesso", "cittadinanza", "voce", "valore"]]
                         .assign(anno=a, fonte=fonte))
    out = pd.concat(parti)
    out["valore"] = out.valore.astype(int)
    return out


def main():
    scarica()
    comuni = pd.read_csv(ROOT / "data/ref/comuni.csv", dtype=str, keep_default_na=False)
    codici = set(comuni.cod_istat)
    bil = pd.concat([leggi_rbd(codici), leggi_p2_p3(codici)], ignore_index=True)
    bil = bil[["anno", "territorio", "sesso", "cittadinanza", "voce", "valore", "fonte"]]

    ok = True
    def check(cond, msg):
        nonlocal ok
        ok &= bool(cond)
        print(f"  {'OK  ' if cond else 'FAIL'} {msg}")

    k = ["anno", "territorio", "sesso", "cittadinanza"]
    w = bil.pivot_table(index=k, columns="voce", values="valore", aggfunc="sum")
    flussi = sum(w[v].fillna(0) * s for v, s in SEGNO.items() if v in w)
    scarto = w.pop_fine - w.pop_inizio - flussi

    print("[equazione di bilancio: pop_fine = pop_inizio + flussi]")
    check((scarto == 0).all(), f"si chiude in tutte le {len(w)} righe "
          f"(righe che non si chiudono: {(scarto != 0).sum()})")
    if (scarto != 0).any():
        print(scarto[scarto != 0].to_string())

    print("\n[controlli sulla ricostruzione RBD]")
    # italiani + stranieri = Tutte, voce per voce (il totale si rilegge dai file grezzi)
    diff = 0
    for a in ANNI_RBD:
        df = pd.read_csv(io.StringIO(leggi_zip(f"RBD-Dataset-{a}.csv.zip")), sep=";", dtype=str,
                         keep_default_na=False)
        df = df[(df.Sesso != "Maschi e femmine") & df["Codice comune"].isin(codici)]
        cols = [c for c in VOCI_RBD if c != "Acquisizioni di cittadinanza italiana"]
        for c in cols:
            df[c] = df[c].astype(int)
        g = df.groupby(["Codice comune", "Sesso", df.Cittadinanza == "Tutte"])[cols].sum()
        diff += (g.xs(True, level=2) - g.xs(False, level=2)).abs().to_numpy().sum()
    check(diff == 0, "italiani + stranieri = tutte le cittadinanze, ogni voce, comune, sesso e anno")
    acq = bil[bil.voce == "acquisizioni_cittadinanza"].groupby(["anno", "territorio", "sesso"]).valore.sum()
    check((acq == 0).all(), "acquisizioni: + italiani e - stranieri si compensano in ogni cella")

    print("\n[confronto con data/clean/popolazione.csv, per unità di analisi]")
    unita = dict(zip(comuni.cod_istat, comuni.unita_analisi))
    def per_unita(s):
        s = s.reset_index()
        s["territorio"] = s.territorio.map(lambda t: unita.get(t, t))
        return s.groupby(["anno", "territorio", "sesso", "cittadinanza"]).sum().iloc[:, 0]
    pop = pd.read_csv(CLEAN / "popolazione.csv", dtype={"territorio": str})
    pop = pop.groupby(["anno", "territorio", "sesso", "cittadinanza"]).popolazione.sum()
    ini = w.pop_inizio
    fin = w.pop_fine.rename(lambda a: a + 1, level="anno")
    for nome, s in [("pop_inizio (1/1/anno)", ini), ("pop_fine (1/1/anno+1)", fin)]:
        cc = pd.concat([s.rename("bil"), pop.rename("pop")], axis=1, join="inner")
        dc = cc["bil"] - cc["pop"]
        diverse = sorted({(a, t) for a, t, *_ in dc[dc != 0].index if a - 1 not in ANNI_PROVVISORI})
        print(f"       {nome}, per singolo comune: celle diverse in {diverse or 'nessuno'}")
        c = pd.concat([per_unita(s).rename("bil"), per_unita(pop).rename("pop")], axis=1, join="inner")
        d = c["bil"] - c["pop"]
        # pop_fine del bilancio 2025 (provvisorio, anagrafico) contro la stima al 1/1/2026:
        # non deve coincidere, si descrive a parte
        anni = c.index.get_level_values("anno")
        prov = nome.startswith("pop_fine") & anni.isin([a + 1 for a in ANNI_PROVVISORI])
        dd = d[~prov]
        check((dd == 0).all(), f"{nome} = popolazione.csv: {len(dd)} celle confrontate, "
              f"diverse {(dd != 0).sum()}")
        if (dd != 0).any():
            print(dd[dd != 0].groupby(level=["anno", "territorio"]).agg(["count", "sum"]).to_string())
        if prov.any():
            dp = d[prov]
            tp = c[prov].groupby(level="territorio").sum()
            tp["diff_pct"] = 100 * (tp["bil"] - tp["pop"]) / tp["pop"]
            print(f"       2025 provvisorio: pop_fine anagrafica contro stima al 1/1/2026: "
                  f"{(dp != 0).sum()} celle diverse su {len(dp)}; differenza % per territorio "
                  f"da {tp.diff_pct.min():.2f} a {tp.diff_pct.max():.2f}")

    print("\n[continuità pop_fine(t) = pop_inizio(t+1)]")
    unita = dict(zip(comuni.cod_istat, comuni.unita_analisi))
    ww = w[["pop_inizio", "pop_fine"]].reset_index()
    ww = ww[ww.anno < max(ANNI_P)]
    for livello, chiave in [("comune", ww.territorio), ("unità di analisi", ww.territorio.map(lambda t: unita.get(t, t)))]:
        g = ww.assign(u=chiave).groupby(["anno", "u", "sesso", "cittadinanza"])[["pop_inizio", "pop_fine"]].sum()
        nxt = g.pop_inizio.rename(lambda a: a - 1, level="anno")
        c = pd.concat([g.pop_fine, nxt], axis=1, join="inner")
        rotte = c[c.pop_fine != c.pop_inizio]
        msg = f"per {livello}: {len(rotte)} salti su {len(c)}"
        if livello == "comune":
            print(f"       {msg}: " + ", ".join(sorted({f'{u} ({a}->{a + 1})' for a, u, *_ in rotte.index})))
        else:
            check(rotte.empty, msg)

    print("\n[aggiustamento statistico, 2019-2024: valore e quota sui flussi migratori lordi in entrata]")
    area = dict(zip(comuni.cod_istat, comuni.area))
    b = bil[bil.voce.isin(["aggiustamento", "iscritti_interno", "iscritti_estero"])].copy()
    b["area"] = b.territorio.map(lambda t: area.get(t, t))
    t = b.pivot_table(index=["area", "anno"], columns="voce", values="valore", aggfunc="sum")
    t = t.dropna(subset=["aggiustamento"])
    t["quota_pct"] = 100 * t.aggiustamento / (t.iscritti_interno + t.iscritti_estero)
    t = t.reset_index()
    t = t[t.area.isin(["torino", "cintura", "milano"])]
    print(t.pivot(index="anno", columns="area", values=["aggiustamento", "quota_pct"])
          .to_string(float_format=lambda x: f"{x:.1f}"))

    print("\n[completezza]")
    righe = bil.groupby(["fonte"]).agg(anni=("anno", "nunique"), territori=("territorio", "nunique"),
                                       voci=("voce", "nunique"))
    print(righe.to_string())
    check(not bil.duplicated(["anno", "territorio", "sesso", "cittadinanza", "voce"]).any(),
          "nessuna riga duplicata")
    check(bil.groupby("anno").territorio.nunique().eq(len(codici) + 3).all(),
          f"{len(codici) + 3} territori in ogni anno (42 comuni, resto_cm, nord_ovest, italia)")

    if not ok:
        sys.exit("\nSTOP: almeno un controllo non è passato, data/clean/bilancio.csv non scritto.")
    bil.sort_values(["territorio", "anno", "cittadinanza", "sesso", "voce"]).to_csv(
        CLEAN / "bilancio.csv", index=False)
    print(f"\nscritto data/clean/bilancio.csv ({len(bil)} righe)")


if __name__ == "__main__":
    main()
