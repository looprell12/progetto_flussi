"""PASSO 1: elenco dei comuni dell'analisi -> data/ref/comuni.csv

Input (scaricati se assenti, mai modificati):
  data/raw/istat_comuni/Elenco-comuni-italiani.csv   elenco ufficiale ISTAT (codici)
  data/raw/istat_comuni/Variazioni.zip               variazioni amministrative ISTAT dal 1991
  data/raw/cmto_zone/zone_omogenee_cmto.csv          zone omogenee, Città metropolitana di Torino (nomi)

Regole:
  - nomi dalla Città metropolitana, codici dall'elenco ISTAT;
  - l'abbinamento è per nome esatto (solo maiuscole/minuscole ignorate, perché il file
    della Città metropolitana è tutto in maiuscolo). I nomi senza corrispondenza esatta
    si abbinano solo tramite data/ref/corrispondenze_nomi.csv, compilato dopo verifica:
    se un nome non è coperto, lo script si ferma senza scrivere l'output.

Uso: .venv\\Scripts\\python.exe src/01_comuni.py
"""

import io
import sys
import zipfile
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW_ISTAT = ROOT / "data/raw/istat_comuni"
RAW_CMTO = ROOT / "data/raw/cmto_zone"
REF = ROOT / "data/ref"

URL = {
    RAW_ISTAT / "Elenco-comuni-italiani.csv":
        "https://www.istat.it/storage/codici-unita-amministrative/Elenco-comuni-italiani.csv",
    RAW_ISTAT / "Variazioni.zip":
        "https://www.istat.it/storage/codici-unita-amministrative/"
        "Variazioni-amministrative-e-territoriali-dal-1991.zip",
    RAW_CMTO / "zone_omogenee_cmto.csv":
        "https://api.smartdatanet.it/api/Ptgm_sintesi_unioni_comuni_e_unioni_montane_di_comuni_19725/"
        "download/19725/all",
}

COD_TORINO = "001272"
COD_MILANO = "015146"
ZONE_CINTURA = {"2", "3", "4"}
# Mappano (001316) nasce da parti di questi quattro comuni: i cinque formano un'unica unità
MAPPANO = "001316"
MAPPANO_ORIGINE = ["001028", "001063", "001130", "001265"]  # Borgaro, Caselle, Leinì, Settimo
UNITA_MAPPANO = "aggr_mappano"
ANNO_INIZIO = 2002  # primo anno della ricostruzione ISTAT della popolazione


def scarica():
    for dest, url in URL.items():
        if dest.exists():
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(url, timeout=120)
        if r.status_code != 200:
            sys.exit(f"Download fallito ({r.status_code}): {url}\n"
                     f"Scaricalo a mano e salvalo in {dest}")
        dest.write_bytes(r.content)
        print(f"scaricato {dest.relative_to(ROOT)}")


def leggi_istat():
    df = pd.read_csv(RAW_ISTAT / "Elenco-comuni-italiani.csv", sep=";", dtype=str,
                     encoding="latin1", keep_default_na=False)
    df = df.rename(columns={
        "Codice Comune formato alfanumerico": "cod_istat",
        "Denominazione in italiano": "comune",
        "Sigla automobilistica": "provincia",
        "Denominazione Regione": "regione",
    })
    return df[["cod_istat", "comune", "provincia", "regione"]]


def leggi_cmto():
    df = pd.read_csv(RAW_CMTO / "zone_omogenee_cmto.csv", sep=";", dtype=str,
                     keep_default_na=False)
    df = df.rename(columns={"nome_comune": "nome_cmto",
                            "codice_zona_omogenea": "zona_omogenea",
                            "codice_istat_comune": "cod_cmto"})
    return df[["nome_cmto", "zona_omogenea", "cod_cmto"]]


def leggi_variazioni():
    z = zipfile.ZipFile(RAW_ISTAT / "Variazioni.zip")
    nome = next(n for n in z.namelist() if n.endswith(".csv"))
    df = pd.read_csv(io.BytesIO(z.read(nome)), sep=";", dtype=str, encoding="latin1",
                     keep_default_na=False)
    df.columns = [c.strip() for c in df.columns]
    return df.rename(columns={
        "Anno": "anno", "Tipo variazione": "tipo", "Codice Regione": "cod_regione",
        "Codice Comune formato alfanumerico": "cod_istat", "Denominazione Comune": "comune",
        "Codice del Comune associato alla variazione o nuovo codice Istat del Comune": "cod_assoc",
        "Denominazione Comune associata alla variazione o nuova denominazione": "comune_assoc",
        "Contenuto del provvedimento": "contenuto",
        "Data decorrenza validità amministrativa": "decorrenza",
        "Provvedimento e Documento": "provvedimento",
    })


def abbina(cmto, istat):
    """Abbina i nomi CMTo ai nomi ISTAT del Piemonte. Si ferma se restano nomi non abbinati."""
    pie = istat[istat.regione == "Piemonte"].copy()
    pie["chiave"] = pie.comune.str.upper()
    cmto = cmto.copy()
    cmto["chiave"] = cmto.nome_cmto.str.upper()

    corr_file = REF / "corrispondenze_nomi.csv"
    if corr_file.exists():
        corr = pd.read_csv(corr_file, dtype=str, keep_default_na=False)
        mappa = dict(zip(corr.nome_cmto.str.upper(), corr.comune_istat.str.upper()))
        cmto["chiave"] = cmto.chiave.replace(mappa)

    m = cmto.merge(pie[["chiave", "cod_istat", "comune", "provincia"]], on="chiave",
                   how="left", validate="one_to_one")
    esatti = cmto.nome_cmto.str.upper().isin(pie.chiave)
    print(f"\n[abbinamento] {len(cmto)} nomi CMTo, {esatti.sum()} con corrispondenza esatta "
          f"(ignorando maiuscole/minuscole), {(~esatti).sum()} senza")
    for _, r in cmto[~esatti].iterrows():
        simili = pie[pie.chiave.str[:4] == r.nome_cmto.upper()[:4]]
        print(f"  - '{r.nome_cmto}' (zona {r.zona_omogenea}); candidati ISTAT in Piemonte con le "
              f"stesse 4 lettere iniziali: {', '.join(simili.comune) or 'nessuno'}")

    mancanti = m[m.cod_istat.isna()]
    if len(mancanti):
        sys.exit(f"\nSTOP: {len(mancanti)} nomi senza abbinamento approvato "
                 f"({', '.join(mancanti.nome_cmto)}). Verificali e compila {corr_file.relative_to(ROOT)} "
                 "(colonne nome_cmto, comune_istat).")
    return m.drop(columns="chiave")


def main():
    scarica()
    istat = leggi_istat()
    cmto = leggi_cmto()
    sel = cmto[cmto.zona_omogenea.isin(ZONE_CINTURA | {"1"})]
    m = abbina(sel, istat)

    m["area"] = m.zona_omogenea.map(lambda z: "torino" if z == "1" else "cintura")
    mil = istat[istat.cod_istat == COD_MILANO].assign(nome_cmto=pd.NA, zona_omogenea=pd.NA,
                                                      cod_cmto=pd.NA, area="milano")
    out = pd.concat([m, mil], ignore_index=True)
    out["unita_analisi"] = out.cod_istat.where(
        ~out.cod_istat.isin(MAPPANO_ORIGINE + [MAPPANO]), UNITA_MAPPANO)
    out = out[["cod_istat", "comune", "nome_cmto", "provincia", "zona_omogenea", "area",
               "unita_analisi", "cod_cmto"]]
    out = out.sort_values(["area", "zona_omogenea", "cod_istat"], key=lambda s: s.astype(str))

    # ---- controlli ----
    print("\n[controlli]")
    ok = True
    def check(cond, msg):
        nonlocal ok
        ok &= bool(cond)
        print(f"  {'OK  ' if cond else 'FAIL'} {msg}")

    n = out.area.value_counts()
    check(n.get("cintura", 0) == 40, f"cintura: {n.get('cintura', 0)} comuni (attesi 40)")
    for z in sorted(ZONE_CINTURA):
        print(f"       zona {z}: {(out.zona_omogenea == z).sum()} comuni")
    check(out.loc[out.area == "torino", "cod_istat"].tolist() == [COD_TORINO],
          f"torino: codice {COD_TORINO}")
    check(out.loc[out.area == "milano", "cod_istat"].tolist() == [COD_MILANO],
          f"milano: codice {COD_MILANO}")
    check(out.cod_istat.is_unique and out.cod_istat.notna().all(), "codici ISTAT presenti e unici")
    diversi = out[(out.area != "milano") & (out.cod_istat != out.cod_cmto)]
    check(diversi.empty, "codice ISTAT abbinato per nome = codice riportato nel file CMTo"
          + ("" if diversi.empty else f" (diversi: {', '.join(diversi.comune)})"))
    zona_m = out.set_index("cod_istat").zona_omogenea
    fuori = [c for c in MAPPANO_ORIGINE + [MAPPANO] if zona_m.get(c) not in ZONE_CINTURA]
    check(not fuori, "Mappano e i 4 comuni d'origine sono tutti nelle zone 2-4"
          + ("" if not fuori else f" (fuori: {fuori})"))
    print("       unità aggr_mappano: "
          + ", ".join(out.loc[out.unita_analisi == UNITA_MAPPANO, "comune"]))
    print(f"       unità di analisi: {out.unita_analisi.nunique()} "
          f"(cintura {out.loc[out.area == 'cintura', 'unita_analisi'].nunique()})")

    # ---- variazioni amministrative dal 2002 ----
    v = leggi_variazioni()
    v = v[v.anno.astype(int) >= ANNO_INIZIO]
    codici = set(out.cod_istat)
    coinvolti = v[v.cod_istat.isin(codici) | v.cod_assoc.isin(codici)]
    print(f"\n[variazioni ISTAT dal {ANNO_INIZIO}, file fino al {v.anno.astype(int).max()}] "
          f"che coinvolgono i comuni selezionati: {len(coinvolti)}")
    pd.set_option("display.width", 250, "display.max_colwidth", 120)
    print(coinvolti[["anno", "tipo", "cod_istat", "comune", "cod_assoc", "comune_assoc",
                     "decorrenza", "contenuto"]].to_string(index=False))
    pie = v[v.cod_regione == "01"]
    print(f"\n       variazioni in Piemonte dal {ANNO_INIZIO}: {len(pie)}; di queste, "
          f"{(pie.cod_istat.isin(codici) | pie.cod_assoc.isin(codici)).sum()} sui comuni selezionati")

    if not ok:
        sys.exit("\nSTOP: almeno un controllo non è passato, comuni.csv non scritto.")
    REF.mkdir(parents=True, exist_ok=True)
    out.drop(columns="cod_cmto").to_csv(REF / "comuni.csv", index=False, encoding="utf-8")
    print(f"\nscritto data/ref/comuni.csv ({len(out)} righe)")


if __name__ == "__main__":
    main()
