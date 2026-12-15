# Progetto: famiglie con bambini tra Torino e cintura

Progetto di portfolio. Questo file descrive scopo, perimetro, dati e regole di lavoro.
Leggilo all'inizio di ogni sessione e rispettalo. In caso di conflitto con una mia richiesta, segnalamelo prima di procedere.

## Domanda

Quanto il calo dei bambini di 0-5 anni a Torino si discosta dall'andamento nazionale?
Quanto di quello scarto dipende da famiglie che si spostano verso la cintura?

## Ipotesi

| Codice | Ipotesi | Stato |
| --- | --- | --- |
| H1 | Le famiglie con bambini lasciano Torino per la cintura | Da verificare in modo indiretto |
| H2 | Torino riceve adulti giovani da fuori area (Mezzogiorno, estero, città più care) | Da verificare |
| H3 | Gli arrivi fanno salire i prezzi e spingono le famiglie verso la cintura | Solo esplorativa |

Ogni ipotesi può risultare falsa. Un risultato negativo è un risultato valido.

## Perimetro (fisso, non cambiarlo senza chiedermelo)

- **Esito:** numero di bambini di 0-5 anni residenti, non la loro quota.
- **Potenziali genitori, due misure distinte:**
  - per gli spostamenti: adulti di 25-44 anni, maschi e femmine;
  - per le nascite nella scomposizione: donne di 15-49 anni, come denominatore dei nati osservati (nati / donne-anno 15-49).
- **Territori:**
  - Torino, codice ISTAT 001272
  - Cintura: comuni delle zone omogenee 2, 3 e 4 della Città metropolitana di Torino (40 comuni)
  - Resto della Città metropolitana (`resto_cm`): tutti i comuni con codice 001xxx tranne Torino e i 40 della cintura (271 comuni), per i volumi e i profili per età
  - Milano, codice ISTAT 015146
  - Aree di confronto: Nord-ovest e Italia
- **Cittadinanza:** italiani e stranieri separati nella parte descrittiva.
- **Periodo:** serie annuale. Il 2020 e il 2021 vanno segnalati, e ogni stima va ripetuta senza quei due anni.
- **Regola di arresto:** si spiegano con ipotesi e modelli al massimo le due componenti che coprono la maggior parte dello scarto. Le altre si descrivono e basta.

## Dati

Solo dati pubblici scaricabili senza richiesta.

| Dato | Fonte | Note |
| --- | --- | --- |
| Popolazione per comune, sesso, età singola, cittadinanza | ISTAT, demo.istat.it | Ricostruzione 2002-2018, dati da censimento dal 2019. Il 2019 va preso da una sola fonte, dichiarata |
| Bilancio demografico per comune | ISTAT, demo.istat.it | L'aggiustamento statistico è una voce a sé, non va distribuito sugli altri flussi |
| Pendolarismo origine-destinazione | ISTAT, ARCH.I.M.E.DE. | 2013-2023, solo per la fase 2 |
| Tavole di mortalità provinciali complete | ISTAT, demo.istat.it | Provincia di Torino per Torino e cintura, provincia di Milano per Milano. Per anno, sesso ed età singola |
| Confini dei comuni, versione generalizzata | ISTAT, Confini delle unità amministrative a fini statistici | Solo per la mappa dei rapporti tra coorti |
| Prezzi delle case | Agenzia Entrate OMI, versione onData | Solo per la fase 3 |
| Abitazioni e famiglie | Censimento ISTAT per sezione | Solo per la fase 3 |

Da non usare:
- Anagrafe del Comune di Torino nei confronti tra comuni: i suoi totali differiscono da quelli ISTAT.
- Serie AperTO 2014-2018 su immigrati ed emigrati per le famiglie: coprono solo i 18-30 anni.

## Metodi, in ordine

1. **Contabilità demografica (obbligatoria)**
   - Bilancio per comune: pop(t+1) = pop(t) + nati - morti + iscritti - cancellati + aggiustamento
   - Rapporti tra coorti: bambini di 5-9 anni / bambini di 0-4 cinque anni prima, per comune
   - Saldo migratorio per età ricavato per differenza con i rapporti di sopravvivenza (tavole di mortalità provinciali), profili empirici dei tassi di saldo per età
   - Scomposizione dello scarto di Torino rispetto alle aree di confronto
2. **Rete del pendolarismo (facoltativa):** grafo diretto e pesato, strength in entrata e in uscita, entropia delle destinazioni.
3. **Modello di interazione spaziale (facoltativo):** modello doppiamente vincolato stimato come regressione di Poisson. I flussi ricostruiti dai soli totali sono stime: non usarli mai per verificare H1.

## Schema di ogni passo

Ogni compito si scompone in passi con questa forma:

```
PASSO k: [input] -> [operazione] -> [output] -> [controllo]
```

- Prima di eseguire un passo, descrivilo con questo schema e aspetta il mio ok.
- Dopo averlo eseguito, mostrami l'esito del controllo.

## Struttura del repository

```
data/raw/      file scaricati, mai modificati, esclusi da git
data/ref/      tabelle di riferimento (elenco comuni, codici)
data/clean/    tabelle pulite in formato lungo, colonne in minuscolo
src/           uno script per passo, numerati (01_..., 02_...)
docs/          decisioni.md e note di metodo
figures/       figure finali del README
```

## Regole

- Se una scelta cambia il risultato (anni sovrapposti, comuni nati, fusi o rinominati, codici cambiati), chiedimi prima di decidere.
- Se un download fallisce, fermati e dimmi quale file scaricare a mano e dove salvarlo. Non cercare fonti alternative.
- Registra ogni scelta in docs/decisioni.md con data, scelta e motivo.
- Nelle conclusioni parla di associazioni, non di cause. I dati sono aggregati e non seguono le persone.
- Per i test su coppie di comuni usa test per permutazione (QAP), non il chi-quadro.
- Non scrivere mai un numero che non sia prodotto da uno script del repository. Ogni numero nel README deve rimandare al file o allo script da cui viene.

## Risultato finale

- Script Python riproducibili dai dati grezzi alle tabelle pulite
- Tre figure: profili per età di Torino, cintura e Milano; mappa dei rapporti tra coorti; rete del pendolarismo (se fatta la fase 2)
- README di 2-4 pagine con domanda, risultati e limiti dichiarati

## Stato del lavoro

Aggiorna questa sezione a fine sessione: ultimo passo completato, prossimo passo, problemi aperti.

- Ultimo passo completato: passo 8, mappa dei rapporti tra coorti (src/08_mappa_coorti.py -> figures/mappa_coorti.png, data/clean/mappa_coorti.csv; confini ISTAT 2025). Prima: passo 7, approfondimenti prima del README (src/07_approfondimenti.py -> data/clean/approfondimenti_*.csv): scarto Torino - Italia per periodi, volumi con resto_cm, verifica della mortalità stimata e aggiustamento, ricambio generazionale delle donne 15-49 per Torino e Milano, segni dei profili per H1. resto_cm aggiunto ai passi 2-6. Commit 90a2d31 (passi 1-6) e 2b4c9ba (passo 7 e resto_cm).
- Prossimo passo: passo 9, README in italiano (2-4 pagine) con domanda, risultati e limiti dichiarati.
- Problemi aperti: data di costituzione di Mappano (ISTAT 18/04/2017, indicazioni di progetto 21/02/2017); file ISTAT delle variazioni aggiornato solo fino al 2024; dimensione in git dei file di data/clean (popolazione.csv, saldo_eta.csv); correzioni statistiche non separabili nel 2002-2018 e aggiustamento sopra il 25% per Torino nel 2019-2022; mortalità stimata sottostimata del 6,6% per resto_cm; altri motivi non disponibili nel bilancio ricostruito
