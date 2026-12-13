# Predikcija sile stiska

## Statički operator za procjenu sile

Iz snimke sinkroniziranog EMG-a i dinamometra može se naučiti statički
operator koji procjenjuje trenutačnu silu iz obrađenog EMG-a. Koristi iste
vremenske odgode kao ridge model i dodaje po tri lomljene linearne značajke
svakoj odgodi. Normalizacija koristi 1. i 99. percentil iz snimke za učenje.
Vrijednosti izvan tog raspona ograničavaju se na rubove. Izlaz je ograničen
na raspon od 0 N do najveće sile iz skupa za učenje.

```bash
python3 scripts/analiza.py fit-static SNIMKA_UCENJA --validation SNIMKA_PROVJERE
python3 scripts/analiza.py predict ID_MODELA --recordings SNIMKA_PROVJERE
./pokreni.sh estimate grip_data/models/ID_MODELA.json
```

Prve dvije naredbe rade bez ROS-a i opreme. Zadnja učitava model u pokrenuti
estimator. Za ocjenu na novim pokusima koristi cijelu snimku koja nije
sudjelovala u učenju. U laboratoriju zadrži iste uređaje, frekvenciju i
položaj elektroda kao pri kalibraciji.

U izvještaju `predict` stupac `PROGNOZA*` prikazuje RMSE prema dinamometru
u N. Za svaki horizont uspoređuje predikciju i izmjerenu silu u vremenu na
koje se prognoza odnosi. `ZADRŽAVANJE*` koristi zadnju dostupnu procjenu kao
referentnu metodu. U stupcu `OBLIK` prognoza sile i obrađeni EMG u tim istim
vremenima zasebno se centriraju i dijele svojom standardnom devijacijom.
Njihov RMSE tada opisuje sličnost oblika bez jedinice. Stalan signal daje
nedefiniranu vrijednost. Izvanmrežni izvještaj izdaje prognoze na razmacima
od 50 ms, a čvor uživo izdaje ih kad stignu novi blokovi procjene.

## Brzi EMG RMS za pokuse s malim kašnjenjem

`/<shimmer>/emg_fast_rms` objavljuje RMS odstupanja kanala 1 od srednje
vrijednosti kratkog prozora. Koristi samo već pristigle uzorke, po zadanom
50 ms unatrag, i osvježava se približno svakih 25 ms. Odgovarajući
ROS parametri čvora su `fast_rms_window_ms` i `fast_rms_hop_ms`.
Nakon praznine veće od 20 ms kanal čeka da ponovno popuni cijeli prozor.

U PlotJuggleru odaberi `/shimmer1/emg_fast_rms` u ROS 2 pretplatniku pa
prikaži polje `emg_ch1`. Jedinica je mV. Ako je proces obrade već pokrenut
sa starijim kodom, potrebno je ponovno pokretanje laboratorijskog pokretača
da se pojavi novi topic. Procjena u N slijedi varijantu signala na
`emg_processed` na kojoj je model treniran.

```bash
python3 scripts/analiza.py fast-emg dugi_stisak_ucenje_1204 \
  --validation dugi_stisak_provjera_1204 --window-ms 50 --horizons 50 100 250
```

Izvanmrežni pokus ponavlja primitak sirovih paketa po zabilježenom
`received_ns`. Značajke su trenutačni RMS i njegove promjene u dva zadnja
koraka. Ridge model za svaki horizont uči iz sile u odgovarajućem budućem
trenutku. Referenca je zadržavanje sile procijenjene za vrijeme primitka.
To su horizonti od primitka uzorka, dok ih `predict` mjeri od oznake uzorka.
Na dosadašnjem pokusu izravni model s brzim RMS-om imao je malo veći RMSE od
zadržavanja. Rezultati i uvjeti mjerenja kašnjenja zabilježeni su u
[laboratorijskom dnevniku](dokumenti/lab-2026-12-04/README.md).

## Dinamički operator za prognozu

Estimator iz EMG-a računa silu za trenutak u kojem je EMG izmjeren. Prediktor tu procjenu produljuje do pola sekunde unaprijed. Koristi Hankelovu dinamičku dekompoziciju modova (Hankel-DMD), isti pristup kao predikcijski korak u radu [Koopman-driven Grip Force Prediction Through EMG Sensing](https://arxiv.org/html/2409.17340) (Bazina i sur.).

## Kako radi

1. Uzima zadnju sekundu procijenjene sile i svodi je na 40 uzoraka u sekundi.
2. Slaže je u Hankelovu matricu: četiri retka, svaki pomaknut za jedan uzorak.
3. Rastavom na singularne vrijednosti nalazi linearno preslikavanje koje stupac matrice prevodi u sljedeći. To je konačna aproksimacija Koopmanova operatora na vremenskim odgodama.
4. Svojstvene vrijednosti tog preslikavanja opisuju rast, gušenje i titranje signala u prozoru. Najviše četiri moda dobivaju amplitude metodom najmanjih kvadrata preko cijelog prozora.
5. Potenciranjem svojstvenih vrijednosti signal se produljuje iza zadnjeg uzorka.

Dvije zaštite čine prognozu upotrebljivom na stvarnom signalu:

- Mod koji unutar prozora raste izvan njega bi pobjegao, pa se svojstvene vrijednosti izvan jedinične kružnice vraćaju na nju.
- Prognozira se promjena u odnosu na zadnju procjenu, a ne sama vrijednost. Prognoza se zato nastavlja točno iz zadnje procjene.

Cijeli postupak je u `src/shimmer_ros2/shimmer_ros2/grip_forecast.py`, koristi samo NumPy i traje oko 0,3 ms po prognozi.

## Uživo

Čvor `grip_estimator` uz `/grip_force_estimated` objavljuje i `/grip_force_predicted`. Nakon svake nove skupine procjena ponovno prilagođava model i objavljuje prognozu za trenutke do 500 ms iza zadnje procjene koje ranija skupina nije pokrila, na mreži od 25 ms. Otkad procjene stižu svakih 20 do 25 ms, a ne u blokovima od pola sekunde, to je po jedna nova točka, oko 500 ms unaprijed: tok je prognoza sa stalnom prednošću. Vremenska oznaka svake poruke je trenutak na koji se prognoza odnosi. PlotJuggler je prikazuje zelenom krivuljom uz izmjerenu i procijenjenu silu.

- Prognoza kreće kad postoji jedna sekunda neprekinute procjene, a nakon prekida EMG-a čeka novu.
- Modeli istrenirani nakon ove izmjene pamte raspon sile iz učenja i prognoza uživo ne izlazi iz njega.
- Horizont se mijenja parametrom `prediction_horizon_ms` čvora, odnosno istoimenim argumentom datoteke `grip_services.launch.py`. Vrijednost 0 isključuje prognozu.

Do 4. prosinca procjena je kasnila: obrađeni EMG stizao je u blokovima od pola sekunde, u tadašnjim snimkama s medijanom od 598 do 689 ms nakon uzorka. Horizont od 500 ms zato je uglavnom samo nadoknađivao to kašnjenje. Obrada sada pomiče blok svakih 25 ms, a čitač Shimmera objavljuje sve pristigle uzorke, pa prognoza stvarno prethodi procjeni. Na opremi je 11. prosinca od primitka sirovog EMG-a do primitka procjene prošlo 49 do 67 ms, a prognoza je stizala oko 470 ms prije trenutka na koji se odnosi.

## DDMD-RRR

DDMD-RRR je zadan pri pokretanju ROS čvora. Za usporedbu na snimci
s osnovnim Hankel-DMD-om pokreni isti model s opcijom `--ddmd-rrr`
i bez nje.

```bash
python3 scripts/analiza.py predict MODEL --recordings SNIMKA --ddmd-rrr
```

Za prebacivanje na osnovni Hankel-DMD tijekom rada pokreni
`ros2 param set /grip_estimator prediction_ddmd_rrr false`. Za ponovno
uključenje upotrijebi `true`. DDMD-RRR skalira parove stupaca Hankelove
matrice i za svaku Ritzovu vrijednost traži vektor s najmanjim rezidualom
pomoću SVD-a. Koristi izravan SVD na maloj matrici vremenskih odgoda.
Procjena sile, horizonti i ograničenja prognoze isti su za obje metode.
[Bazina i sur., §II-C.3](https://arxiv.org/html/2409.17340#S2.SS3.SSS3) · [Drmač i sur., algoritam 3.1](https://arxiv.org/pdf/1708.02685)

## Provjera na snimkama

```bash
python3 scripts/analiza.py predict                           # snimke najnovijeg modela
python3 scripts/analiza.py predict --recordings P02_pokus3   # odabrana snimka
python3 scripts/analiza.py predict --horizons 250 500 750    # drugi horizonti u ms
```

Naredba prolazi kroz snimku, svakih 50 ms izdaje prognozu iz dotad poznate procjene i uspoređuje je s onim što je slijedilo. Uz pogrešku prognoze ispisuje pogrešku zadržavanja zadnje procjene. To je najjednostavnija moguća prognoza i mjera koju prediktor mora nadmašiti da bi imao smisla.

Rezultati osnovnog Hankel-DMD-a na priloženim snimkama s referentnim modelom, kao promjena RMSE-a u odnosu na zadržavanje (negativno je bolje):

| Snimka | 100 ms | 250 ms | 500 ms |
|---|---|---|---|
| `P01_mvc`, prema kasnijoj procjeni | −3 % | −2 % | −1 % |
| `P01_mvc`, prema izmjerenoj sili | −1 % | +1 % | +2 % |
| `P01_ucenje`, prema kasnijoj procjeni | −2 % | −10 % | −18 % |
| `P01_ucenje`, prema izmjerenoj sili | +9 % | −3 % | −17 % |
| `P01_validacija` (mirovanje), prema kasnijoj procjeni | +1 % | +1 % | +1 % |

Prediktor na tim snimkama zasad nije pokazao jasnu korist: razlike su male i nisu dosljedne. Snimke su za tu ocjenu loša podloga, jer sadrže nekoliko naglih slobodnih stisaka i model koji pri stisku griješi 25 N. Na čistom sintetičkom valu, čiji je nastavak poznat, prognoza je točna na stoti dio njutna, pa je sam postupak ispravan.

Glavno ograničenje je osjetljivost na šum. Kad se istom valu amplitude 35 N doda šum od oko 1 N, prednost pred zadržavanjem pada na 8 do 18 %. To se vidi i uživo. Dok je obrada radila u blokovima, prognoze su imale prednost od 25 do 500 ms; procjena je u sintetičkom testu u ROS-u imala RMSE oko 0,85 N, a prognoza u dva prolaza 13,9 i 19,9 N, uz oko 19 N za zadržavanje zadnje procjene. Uz kliznu obradu svaka prognoza ima prednost od oko 500 ms: procjena ima RMSE oko 0,1 N, prognoza je u tri prolaza imala 21,95, 22,02 i 24,70 N, a zadržavanje zadnje procjene na toj prednosti griješi 32 N. Već šum od 0,1 N tako odvodi prognozu čistog vala s 0 na dvadesetak njutna.

Prozor od jedne sekunde prekratak je da se iz zašumljene procjene pouzdano odredi kamo signal ide. Dulji prozor s više odgoda na sintetičkom valu prepolovi pogrešku, ali je na stvarnim snimkama lošiji od zadržavanja, jer stisak nije pravilno titranje. Postavke su zato ostale one koje su bolje na stvarnim snimkama.

## Razlike prema radu

| | Rad | Ovaj projekt |
|---|---|---|
| Ulaz | procjena izglađena LOWESS-om | procjena bez dodatnog izglađivanja |
| Opservable | vremenske odgode i logaritamski članovi | samo vremenske odgode |
| Broj odgoda i modova | 8 i 4 | 4 i najviše 4 |
| Odabir modova | DDMD-RRR s rezidualima | prvi singularni smjerovi |
| Prozor | 0,65 s | 1 s |
| Ponovno učenje | na svakom bloku od 0,5 s | na svakoj novoj skupini procjena |
| Horizont | 0,5 s | 0,5 s, podesivo |

Rad za predikciju navodi wMAPE 17,92 % prema 5,48 % za estimaciju na 13 ispitanika, bez usporedbe sa zadržavanjem zadnje vrijednosti. Izglađivanje i logaritamski članovi isprobani su i na priloženim snimkama nisu pomogli, pa nisu ugrađeni.

## Što još treba

- Broj odgoda, modova i duljina prozora odabrani su na dvije priložene snimke sa stiskom. Odabir treba ponoviti na snimkama koje prate protokol i potvrditi na snimci koja u odabiru nije sudjelovala.
- Prognoza uživo spremljena je 11. prosinca u dva baga. U vođenom testu ima RMSE 55,6 N prema 57,2 N za zadržavanje zadnje procjene, a u slobodnom pokusu 42,8 prema 42,5 N. Usporedba na šest snimki je u [dnevniku od 11. prosinca](dokumenti/lab-2026-12-11/README.md#prognoza-na-više-snimki).
- Ako ni na novim snimkama ne nadmaši zadržavanje, sljedeći koraci su izglađivanje procjene prije prognoze i odabir modova po rezidualima, kao u radu.
- Apsolutno kašnjenje od mišića do računala nije izmjereno. Shimmerove vremenske oznake bježe ispred sata računala, pa se kašnjenja zasad navode kao razlike vremena primitka.
