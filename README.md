# Meno bambini a Torino: quanto conta la cintura?

Analisi demografica con dati pubblici ISTAT sui bambini di 0-5 anni residenti a Torino, nei 40 comuni della cintura e in tre aree di confronto (Nord-ovest, Italia, Milano), dal 2002 al 2025.

Ogni numero di questo testo è prodotto da uno script del repository: la tabella [`data/clean/numeri_readme.csv`](data/clean/numeri_readme.csv) riporta per ciascuno il file e lo script d'origine, e [`src/09_numeri_readme.py`](src/09_numeri_readme.py) controlla che nel testo non ce ne siano altri. Le scelte di metodo, con data e motivo, sono in [`docs/decisioni.md`](docs/decisioni.md).

## Domanda e risposta breve

**Quanto il calo dei bambini di 0-5 anni a Torino si discosta dall'andamento nazionale, e quanto di quello scarto dipende da famiglie che si spostano verso la cintura?**

- **Lo scarto con l'Italia è nullo.** Dal 1° gennaio 2008 al 1° gennaio 2025 i bambini di 0-5 anni calano del 27,7% a Torino e del 27,7% in Italia: lo scarto è di +0,1 punti log ×100. È un risultato negativo, e la seconda parte della domanda, riferita all'Italia, non ha uno scarto da spiegare. Torino segue l'Italia componente per componente (tabella sotto).
- **Lo spostamento verso la cintura riguarda il livello, non l'andamento.** A Torino ci sono sempre meno bambini di quanti ne nascono in città (il rapporto R resta tra 0,936 e 0,979), nella cintura sempre di più (tra 1,024 e 1,037). Ma il rapporto di Torino è quasi costante nel tempo, quindi non contribuisce al calo.
- **Lo scarto esiste rispetto a Milano** (−13,3 punti), dove i bambini calano solo del 17,4%. È associato quasi tutto al saldo migratorio delle donne di 15-49 anni: Milano ne attira molte più di Torino.

Variazione dei bambini di 0-5 anni dal 1/1/2008 al 1/1/2025, in punti log ×100, divisa nelle tre componenti del metodo (Δln C = W + f + R; vedi il metodo):

| Area | Δln C | W (donne 15-49) | f (nascite per donna) | R (bambini rimasti) |
| --- | --- | --- | --- | --- |
| Torino | −32,4 | −15,0 | −19,5 | +2,0 |
| Italia | −32,5 | −14,3 | −19,5 | +1,4 |
| Nord-ovest | −30,1 | −11,6 | −19,9 | +1,4 |
| Milano | −19,1 | +3,5 | −25,1 | +2,5 |
| Cintura | −37,2 | −17,5 | −20,2 | +0,5 |
| Resto della Città metropolitana | −38,8 | −15,8 | −23,7 | +0,6 |

*Fonte: [`data/clean/scarto_torino.csv`](data/clean/scarto_torino.csv) e [`data/clean/componenti_bambini.csv`](data/clean/componenti_bambini.csv), [`src/06_scomposizione.py`](src/06_scomposizione.py).*

![Bambini di 0-5 anni, indice 2008 = 100](figures/bambini_0_5.png)

## Ipotesi

| Ipotesi | Esito |
| --- | --- |
| H1. Le famiglie con bambini lasciano Torino per la cintura | Coerente con i dati, in modo indiretto: nel 2012-2018 Torino perde insieme bambini di 0-14 anni e adulti di 35-49 anni, l'età prevalente dei loro genitori, in volumi simili, mentre la cintura guadagna in entrambe le classi. L'associazione tocca il livello dei bambini, non il loro calo |
| H2. Torino riceve adulti giovani da fuori area | Compatibile nel 2008-2018: il saldo degli adulti di 25-44 anni di Torino è positivo. I saldi del 2019-2024 cadono negli anni dell'aggiustamento statistico. La provenienza per età non si osserva, quindi l'ipotesi non è verificata |
| H3. Gli arrivi fanno salire i prezzi e allontanano le famiglie | Non affrontata: la fase sui prezzi delle case non è stata svolta |

## Dati e perimetro

- **Popolazione** per comune, sesso, età singola e cittadinanza: ISTAT, ricostruzione intercensuaria per il 2002-2018, censimento permanente (POSAS e STRASA) dal 2019. Il 1° gennaio 2019 è preso dal censimento; le due serie coincidono in tutte le celle.
- **Bilancio demografico** per comune: nati, morti, iscritti e cancellati (interno ed estero), aggiustamento statistico come voce a sé. Bilancio ricostruito per il 2002-2018, censimento dal 2019.
- **Tavole di mortalità** provinciali complete ISTAT (Torino e Milano), per anno, sesso ed età singola.
- **Confini** dei comuni ISTAT 2025, solo per la mappa.
- **Territori**: Torino (001272); cintura = comuni delle zone omogenee 2, 3 e 4 della Città metropolitana (40 comuni); resto della Città metropolitana (gli altri 271 comuni); Milano (015146); Nord-ovest; Italia. Mappano, nato nel 2017 da quattro comuni della cintura, è unito a quei comuni in una sola unità.
- **Cittadinanza**: italiani e stranieri sono separati nelle tabelle descrittive; i risultati qui sotto sono sul totale.

## Metodo

1. **Contabilità demografica**: popolazione(t+1) = popolazione(t) + nati − morti + iscritti − cancellati + aggiustamento, verificata per ogni comune e anno.
2. **Saldo migratorio per età** ricavato per differenza con i rapporti di sopravvivenza: chi ha x+1 anni a fine anno meno chi avrebbe dovuto sopravvivere tra chi aveva x anni a inizio anno. Dai saldi si costruiscono profili per età (tasso per 1.000 residenti, classi di 5 anni).
3. **Rapporti tra coorti**: bambini di 5-9 anni / bambini di 0-4 anni cinque anni prima. Sopra 1 un comune guadagna bambini per migrazione, sotto 1 ne perde.
4. **Scomposizione** dei bambini di 0-5 anni al 1° gennaio dell'anno t:

   C = 6 · W · f · R

   dove B sono i nati nei 6 anni precedenti, W le donne di 15-49 anni (media sui 6 anni), f = B / donne-anno (nascite per donna) e R = C / B (quanti dei nati sono ancora residenti). In logaritmi le tre componenti si sommano: Δln C = Δln W + Δln f + Δln R. Lo scarto di Torino rispetto a un'area è la differenza tra i due Δln C, in punti log ×100. Il 2008 è il primo anno calcolabile, perché i nati del bilancio partono dal 2002.

Ogni stima è ripetuta senza il 2020 e il 2021.

## Risultati

### 1. Torino segue l'Italia, ma non Milano

Scarto di Torino rispetto a ciascuna area, 1/1/2008 → 1/1/2025, punti log ×100:

| Confronto | Scarto | W (donne 15-49) | f (nascite per donna) | R (bambini rimasti) | Scarto senza 2020-2021 |
| --- | --- | --- | --- | --- | --- |
| Italia | +0,1 | −0,6 | +0,1 | +0,7 | +0,4 |
| Nord-ovest | −2,3 | −3,4 | +0,4 | +0,7 | −2,6 |
| Milano | −13,3 | −18,4 | +5,6 | −0,4 | −15,2 |

*Fonte: [`data/clean/scarto_torino.csv`](data/clean/scarto_torino.csv), [`src/06_scomposizione.py`](src/06_scomposizione.py).*

Nei sottoperiodi lo scarto con l'Italia ha segni opposti: +1,9 punti nel 2008-2018, −1,7 nel passaggio 2018→2019, quando cambia la fonte, e −0,1 nel 2019-2025. Il −1,67 del 2018→2019 è la variazione annuale più negativa della serie 2009-2025: nel 2009-2018 le variazioni annuali dello scarto hanno media +0,19 e deviazione standard 0,60. Viene per metà da f (−0,83) e per metà da R (−0,71); per R la deviazione standard annuale del 2009-2018 è 0,43. In ogni sottoperiodo, comunque, lo scarto resta sotto 2 punti, su un calo di 32,4 punti. *Fonte: [`data/clean/approfondimenti_scarto_periodi.csv`](data/clean/approfondimenti_scarto_periodi.csv) e [`data/clean/approfondimenti_scarto_annuale_sintesi.csv`](data/clean/approfondimenti_scarto_annuale_sintesi.csv), [`src/07_approfondimenti.py`](src/07_approfondimenti.py).*

### 2. Un livello più basso, non un calo più forte

R misura quanti bambini nati restano residenti. A Torino è sempre sotto 1, tra 0,936 e 0,979; nella cintura sempre sopra, tra 1,024 e 1,037; nel resto della Città metropolitana tra 1,009 e 1,059. È il segno atteso se le famiglie con bambini lasciano la città. Ma l'R di Torino varia poco nel tempo, quindi abbassa il numero di bambini senza accelerarne il calo. *Fonte: [`data/clean/componenti_bambini.csv`](data/clean/componenti_bambini.csv).*

La mappa mostra lo stesso quadro comune per comune. Con i flussi 2008-2017 Torino ha un rapporto tra coorti di 0,95, e 30 unità della cintura su 36 sono sopra 1. Con i flussi 2019-2023 Torino arriva a 1,00 e le unità sopra 1 sono 29; questa finestra contiene però il 2020-2021 e gli anni dell'aggiustamento statistico (vedi i limiti). *Fonte: [`data/clean/mappa_coorti.csv`](data/clean/mappa_coorti.csv), [`src/08_mappa_coorti.py`](src/08_mappa_coorti.py).*

![Rapporti tra coorti per comune](figures/mappa_coorti.png)

Il guadagno migratorio non basta però alla cintura: dal 2008 al 2025 la cintura e il resto della Città metropolitana perdono più bambini di Torino, in proporzione (−31,1% e −32,2% contro −27,7%). Lo scarto tra cintura e Torino è quasi nullo nel 2008-2018 (−0,1 punti) e si apre nel 2019-2025 (−5,9 punti, di cui R −3,4 e f −2,5). Il secondo periodo coincide con gli anni dell'aggiustamento statistico, quindi lo scarto non si interpreta. *Fonte: [`data/clean/componenti_bambini.csv`](data/clean/componenti_bambini.csv), [`data/clean/approfondimenti_scarto_periodi.csv`](data/clean/approfondimenti_scarto_periodi.csv).*

### 3. Lo scarto con Milano: le donne di 15-49 anni

Per Milano e per il Nord-ovest la componente W copre da sola la maggior parte dello scarto, anche senza il 2020-2021, quindi è l'unica che si prova a spiegare; f e R si descrivono soltanto (regola di arresto del progetto). Per Milano la variazione di W si divide in due parti: il **ricambio generazionale** (ragazze che compiono 15 anni meno donne che ne compiono 50, senza spostamenti) e il **saldo migratorio** delle donne di 15-49 anni.

| Punti log ×100, 2008 → 2025 | Δln W | Ricambio generazionale | Saldo migratorio |
| --- | --- | --- | --- |
| Torino | −15,0 | −32,6 | +17,7 |
| Milano | +3,5 | −31,7 | +35,2 |
| Torino − Milano | −18,4 | −0,9 | −17,5 |

*Fonte: [`data/clean/approfondimenti_w_torino_milano.csv`](data/clean/approfondimenti_w_torino_milano.csv), [`src/07_approfondimenti.py`](src/07_approfondimenti.py).*

Il ricambio generazionale è quasi uguale nelle due città. La differenza è associata alle migrazioni: entrambe attraggono donne in età fertile, ma Milano circa il doppio di Torino, in proporzione. Le altre componenti, descritte e basta: f è più favorevole a Torino (+5,6 punti), ma dipende anche dalla struttura per età dentro i 15-49 anni; R oscilla molto tra i periodi (−9,9 nel 2008-2019, +9,4 nel 2019-2025) e cambia quando si tolgono il 2020-2021 (−6,2), in coincidenza con il cambio di fonte e con un aggiustamento statistico grande per Milano. Una parte del saldo delle donne cade negli anni dell'aggiustamento statistico (2019-2024): il 15% per Torino e il 9% per Milano. Il saldo per età non è calcolabile per il Nord-ovest, dove gli scambi interni all'area non compaiono, quindi lì W non si scompone.

### 4. H1: volumi e profili per età

Saldo migratorio dei bambini di 0-5 anni, somma degli anni:

| Periodo | Torino | Cintura | Resto della Città metropolitana | Anni non interpretabili |
| --- | --- | --- | --- | --- |
| 2008-2018 | −7.334 | +3.214 | +2.605 | 0 |
| 2019-2024 | −607 | +1.526 | +2.419 | 4 |
| 2019-2024 senza 2020-2021 | −518 | +964 | +1.536 | 2 |

*Fonte: [`data/clean/approfondimenti_volumi.csv`](data/clean/approfondimenti_volumi.csv), [`src/07_approfondimenti.py`](src/07_approfondimenti.py). Un anno non è interpretabile quando l'aggiustamento statistico supera il 25% del saldo registrato in una delle tre aree.*

Nel 2008-2018 il guadagno della cintura vale 0,44 volte la perdita di Torino, quello del resto della Città metropolitana 0,36, insieme 0,79. Questi guadagni sono saldi netti con tutte le origini, non solo con Torino: il resto della Città metropolitana è eterogeneo, e un saldo piccolo non esclude arrivi da Torino compensati da partenze verso altre destinazioni. Dal 2019 la perdita di Torino si riduce molto, ma in 4 anni su 6 l'aggiustamento statistico supera la soglia, quindi il confronto tra i due periodi non si legge come un cambiamento di comportamento.

![Profili per età del saldo migratorio](figures/profili_eta.png)

I genitori di bambini di 0-14 anni hanno soprattutto 35-49 anni. Saldo migratorio per periodo, somma degli anni, in tre grandi classi di età:

| Periodo | Area | 0-14 anni | 20-34 anni | 35-49 anni |
| --- | --- | --- | --- | --- |
| 2012-2018 | Torino | −6.854 | +19.777 | −7.606 |
| 2012-2018 | Cintura | +2.211 | +4.399 | +2.539 |
| 2012-2018 | Resto della Città metropolitana | +735 | +3.312 | +2.376 |
| 2019-2024 | Torino | −317 | +31.122 | +343 |
| 2019-2024 | Cintura | +2.281 | +2.599 | +1.778 |
| 2019-2024 | Resto della Città metropolitana | +4.356 | +2.492 | +5.553 |

*Fonte: [`data/clean/approfondimenti_h1_volumi_eta.csv`](data/clean/approfondimenti_h1_volumi_eta.csv) (anche senza 2020-2021), dai profili di [`data/clean/profili_eta.csv`](data/clean/profili_eta.csv), [`src/05_profili_eta.py`](src/05_profili_eta.py) e [`src/07_approfondimenti.py`](src/07_approfondimenti.py).*

Nel 2012-2018 Torino perde insieme bambini e adulti di 35-49 anni, in volumi simili, e guadagna giovani di 20-34 anni; la cintura guadagna in tutte e tre le classi. È il quadro atteso da H1 (famiglie che lasciano la città) insieme a H2 (giovani adulti che arrivano). Nel 2019-2024 le perdite di Torino a 0-14 e 35-49 anni quasi spariscono, ma i saldi cadono negli anni dell'aggiustamento statistico e non si confrontano con il periodo precedente.

Per H2, la prova è il 2008-2018: il saldo degli adulti di 25-44 anni di Torino è positivo, +13.958. Nel 2019-2024 è +23.391 (+20.080 senza 2020-2021), ma 4 anni su 6 superano la soglia dell'aggiustamento statistico. *Fonte: [`data/clean/approfondimenti_volumi.csv`](data/clean/approfondimenti_volumi.csv).*

## Limiti

- **Dati aggregati.** I dati non seguono le persone: non si osserva dove vanno i bambini che lasciano Torino né da dove vengono gli adulti. Tutti i risultati sono associazioni.
- **Correzioni statistiche nei due periodi.** Le correzioni dei censimenti ci sono sia prima sia dopo il 2019, ma sono visibili solo dal 2019, nella voce aggiustamento; prima sono incorporate nei flussi ricostruiti. Per Torino l'aggiustamento vale −78% del saldo registrato nel 2019, +521% nel 2020, +170% nel 2021 e +364% nel 2022. Il calo della perdita di bambini tra 2008-2018 e 2019-2024 non è quindi attribuibile a comportamenti. Le voci "altri motivi" di iscrizione e cancellazione, che sarebbero un indicatore parziale delle correzioni, non sono disponibili nel bilancio ricostruito.
- **Mortalità stimata.** Il saldo per età usa tavole di mortalità provinciali. Nel 2008-2018 i morti attesi differiscono da quelli osservati del +3,5% a Torino, del −0,3% nella cintura e del −6,6% nel resto della Città metropolitana. A 0-49 anni la mortalità è bassa e l'errore pesa poco. *Fonte: [`data/clean/approfondimenti_correzioni.csv`](data/clean/approfondimenti_correzioni.csv).*
- **2020-2021.** Ogni stima è ripetuta senza i due anni, tranne i rapporti tra coorti: una coorte che attraversa quegli anni non si può ricalcolare senza di loro.
- **Componenti.** f dipende dalla struttura per età dentro i 15-49 anni, che può differire tra Torino e Milano; le donne-anno sono approssimate con la popolazione al 1° gennaio. Nel ricambio generazionale, le ragazze che compiono 15 anni risentono degli spostamenti delle loro famiglie negli anni precedenti.
- **Comuni piccoli.** Nella mappa, le unità con meno di 200 bambini al denominatore sono tratteggiate: il loro rapporto è poco stabile.

## Riproducibilità

Windows:

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe src/01_comuni.py      # poi 02, 03, ... fino a 09, in ordine
```

macOS e Linux:

```
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
for s in src/0*.py; do .venv/bin/python "$s" || break; done
```

Gli script 01-03 scaricano da soli i file ISTAT e della Città metropolitana in `data/raw/` (escluso da git). Gli script 04 (tavole di mortalità) e 08 (confini) si fermano se manca un file e indicano l'indirizzo da cui scaricarlo a mano. Ogni script stampa i propri controlli e si ferma se uno non passa.

| Cartella | Contenuto |
| --- | --- |
| `data/ref/` | elenco dei comuni del perimetro, con zona omogenea e unità di analisi |
| `data/clean/` | tabelle pulite in formato lungo |
| `src/` | uno script per passo, numerati da 01 a 09 |
| `figures/` | figure del README |
| `docs/` | registro delle decisioni |
