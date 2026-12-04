# EMG i sila stiska 4. prosinca 2026.

Pokus je izveden na Shimmeru 4C91 pri 512 Hz i dinamometru Vernier Go Direct GDX-HD 151025S9 pri 200 Hz. Kalibracija na duljim stiscima smanjila je pogrešku procjene trenutne sile s **49,89 N na 15,04 N RMSE** na zasebnoj snimci istog termina. Prognoza buduće sile na toj snimci još ima veću pogrešku od zadržavanja zadnje procjene.

## Pokretanje i PlotJuggler

Projekt je građen za ROS 2 Humble. `./pokreni.sh --shimmers 1` pokreće 4C91, dinamometar, obradu i PlotJuggler. Ručka se ostavlja neopterećena tijekom nuliranja. U pokrenuti estimator model se učitava naredbom ispod. Pretplate u PlotJuggleru nastavljaju primati podatke nakon učitavanja modela.

```bash
./pokreni.sh --shimmers 1
# U drugom terminalu iz korijena projekta
./pokreni.sh estimate grip_data/models/295409e4668142389c3a384f97d21aae.json
./pokreni.sh status
```

U PlotJuggleru se prikazuju obrađeni EMG na `/shimmer1/emg_processed`, izmjerena sila na `/grip_force_stream`, statička procjena na `/grip_force_estimated` i Hankel-DMD prognoza na `/grip_force_predicted`.

Početna pokretanja povremeno su zapinjala na RFCOMM čitanju 4C91 ili Bluetooth otvaranju dinamometra. Uspješni pokušaji nakon ponovnog spajanja dobili su svježe EMG i mjerenu silu. Zapisi pokretača spremljeni su u mapi [zapisi](zapisi/), uključujući uspješno pokretanje dinamičkog prikaza u `zapisi/20261204-132549/`.

## Snimke i modeli

Svaka snimka sadrži sirovi i obrađeni EMG, silu, poravnate uzorke i metapodatke. Oznake se mogu izravno koristiti u `analiza.py`.

| Namjena | Oznaka | Mapa snimke | Vršna sila |
|---|---|---|---:|
| Prvo učenje | `kalibracija_4C91_1204` | [4cdeae5d](../../grip_data/recordings/4cdeae5de342468c99b86cdd88cc2c8a/metadata.json) | 222,3 N |
| Prva provjera | `provjera_4C91_1204` | [af6c6ae8](../../grip_data/recordings/af6c6ae83a6944d08f5ed4bcae3fd213/metadata.json) | 135,3 N |
| Učenje na duljim stiscima | `dugi_stisak_ucenje_1204` | [5bbd5d72](../../grip_data/recordings/5bbd5d720e034b1aa374d55c46653ba8/metadata.json) | 227,5 N |
| Provjera na duljim stiscima | `dugi_stisak_provjera_1204` | [bb696ba9](../../grip_data/recordings/bb696ba9f2384afa972e6dd9331a083e/metadata.json) | 198,5 N |

| Model | Uloga i rezultat |
|---|---|
| [Referentni ridge](../../grip_data/models/5a7118ac2e564532a642e958fdc0eb69.json) | Na prvoj provjeri 527,09 N RMSE. U PlotJuggleru je pri stisku dosezao oko 1000 N i pokazivao velik pomak u mirovanju. |
| [Prvi ridge iz današnjih mjerenja](../../grip_data/models/b41ceaa99d4c4549af712d268950e604.json) | Na prvoj provjeri 60,16 N RMSE. Na grafu je EMG vrh oko 2,7 mV pratio vrh procjene od preko 600 N. |
| [Ridge s jačom regularizacijom i ograničenim izlazom](../../grip_data/models/4C91_1204_ogranicena_procjena.json) | Na prvoj provjeri 54,46 N RMSE. Izlaz je ograničen na 0–222,3 N. |
| [Korekcija skale iz slike](../../grip_data/models/4C91_1204_kalibracija_iz_grafa.json) | Faktor 1,4504 iz prva dva stiska na slici. Na vidljivom dijelu trećeg stiska MAE je s oko 57 N pao na 19 N. Na ranijoj digitalnoj provjeri MAE je porastao s 42,35 N na 68,05 N. |
| [Prvi statički Koopmanov model](../../grip_data/models/aa9ce6a53e2f4b67894a9bc9e55249f4.json) | Na prvoj provjeri 51,01 N RMSE. Na kasnijoj provjeri duljih stisaka 49,89 N RMSE. |
| [Statički Koopmanov model iz duljih stisaka](../../grip_data/models/295409e4668142389c3a384f97d21aae.json) | Na odvojenoj provjeri duljih stisaka 15,04 N RMSE i 9,26 N MAE. Učitan je u laboratorijski estimator. |

Izmjerena sila iznad 15 N najmanje 1,5 s označila je četiri stiska na snimci provjere. Početak je prozor od −0,25 do +0,75 s oko uzlaznog prijelaza. Otpuštanje je prozor ±0,5 s oko silaznog prijelaza. Držanje je dio između tih prozora.

| Faza | Prvi statički model | Statički model iz duljih stisaka |
|---|---:|---:|
| Početak | 59,79 N | 14,92 N |
| Držanje | 72,01 N | 22,43 N |
| Otpuštanje | 46,68 N | 12,74 N |

Tijekom držanja novi model u prosjeku podcjenjuje silu za 16,34 N. Raspon sile u provjeri ide do 198,5 N, a u učenju do 227,5 N. Točnost pri 500 N ovim pokusima nije provjerena.

[Prikaz prije nove kalibracije](01-referentni-model.png) · [Dinamometar uz referentni model](02-dinamometar-i-referentni-model.png) · [Vrh obrađenog EMG-a](03-vrh-u-emg-u.png) · [Graf za korekciju skale](04-kalibracija-sa-slike.png) · [Držanje s prvim statičkim modelom](05-staticki-model-prije-dugih-stisaka.png)

## Metoda i reprodukcija

Statička procjena koristi obrađeni EMG sada te prije 50, 100, 200, 350 i 500 ms. Svaka vrijednost skalira se između 1. i 99. percentila učenja te ograniči na 0–1. Iz skaliranog uzorka u nastaju značajke u, max(0, u−0,25), max(0, u−0,50) i max(0, u−0,75). Svih 24 značajke za jedan kanal standardiziraju se. Procjena je njihov ponderirani zbroj plus pomak. Težine se računaju ridge regresijom, a izlaz se ograničava na 0 N i najveću silu u učenju.

Hankel-DMD uzima 40 uzoraka procjene pri 40 Hz, sastavlja Hankelovu matricu s četiri odgode i SVD-om aproksimira vremenski pomak. Za prognozu koristi do četiri moda i potencije njihovih svojstvenih vrijednosti. Kompleksni modovi mogu opisati titranje. Kvadrat se koristi u funkciji pogreške i regularizaciji, a statičke ulazne značajke su lomljene linearne funkcije. [Bazina i sur., odjeljak II-C](https://arxiv.org/html/2409.17340#S2.SS3).

```bash
python3 scripts/analiza.py fit-static dugi_stisak_ucenje_1204 --validation dugi_stisak_provjera_1204
python3 scripts/analiza.py evaluate 295409e4668142389c3a384f97d21aae --recordings dugi_stisak_provjera_1204
python3 scripts/analiza.py predict 295409e4668142389c3a384f97d21aae --recordings dugi_stisak_provjera_1204
```

RMSE prema dinamometru računa se u N iz razlika prognoze i sile u ciljnim trenucima. Stupac `OBLIK` računa RMSE nakon zasebne standardizacije sile i EMG-a, pa je bez jedinice. Na provjeri duljih stisaka pri 500 ms taj je iznos 0,567.

## Pokusi s prognozom i kašnjenjem

Izravna regresija buduće sile iz postojećeg obrađenog EMG-a koristila je statičke značajke i zasebne težine po horizontu. Rezultati ispod koriste jednaku povijest i iste ciljne vremenske oznake kao izvanmrežna Hankel-DMD usporedba. Cilj je pomaknut u odnosu na **vremensku oznaku uzorka**.

| Horizont | Zadržavanje | Hankel-DMD | Izravno iz obrađenog EMG-a |
|---|---:|---:|---:|
| 100 ms | 16,02 N | 17,10 N | 16,03 N |
| 250 ms | 19,74 N | 22,62 N | 19,92 N |
| 500 ms | 27,42 N | 33,19 N | 28,99 N |

Na provjeri duljih stisaka medijan primitka obrađenog EMG-a bio je 633,7 ms nakon njegove vremenske oznake. Najnoviji uzorci 70 cjelovitih blokova imali su medijan oko 409,3 ms. Blokovi su u replayu prepoznati po pauzi primitka većoj od 50 ms i više od 200 uzoraka po bloku. Medijan primitka sirovog EMG-a bio je 326,1 ms na istoj vremenskoj osnovi. To su razlike prema zapisanim vremenskim oznakama, koje uključuju način označavanja vremena u Shimmerovu izdavaču. Fizičko kašnjenje do prikaza i pouzdana prednost nad početkom stiska tek se trebaju izmjeriti.

### Dodatak kauzalnog RMS-a

Dodan je `/shimmer1/emg_fast_rms` u ROS čvor za obradu. Signal je korijen srednje vrijednosti kvadrata odstupanja od sredine posljednjih 50 ms sirovog EMG-a. Vremenska oznaka odgovara najnovijem uzorku u prozoru. Izlaz se osvježava približno svakih 25 ms i čeka pun prozor nakon prekida podataka. Analiza i ROS koriste istu implementaciju, [fast_emg.py](../../src/shimmer_ros2/shimmer_ros2/fast_emg.py).

```bash
python3 scripts/analiza.py fast-emg dugi_stisak_ucenje_1204 \
  --validation dugi_stisak_provjera_1204 --window-ms 50 --horizons 50 100 250
```

Ovaj replay koristi `received_ns` sirovog EMG-a kao početak horizonta. Model koristi trenutačni RMS i promjene u zadnja dva koraka, s posebnim ridge težinama za svaki horizont. Referenca je zadržavanje sile procijenjene za vrijeme primitka. Rezultati se odnose na odvojenu snimku duljih stisaka i isti par treninga i provjere.

| Prozor RMS-a | Metoda | 50 ms | 100 ms | 250 ms |
|---|---|---:|---:|---:|
| 50 ms | Zadržavanje | 26,3 N | 28,5 N | 35,0 N |
| 50 ms | Izravan model | 26,5 N | 28,7 N | 35,1 N |
| 100 ms | Zadržavanje | 27,2 N | 29,3 N | 35,6 N |
| 100 ms | Izravan model | 27,3 N | 29,5 N | 35,7 N |

Kraći prozor imao je manji RMSE od duljega. Izravan model još nije nadmašio zadržavanje u ovom pokusu. Brzi RMS ostaje zaseban signal u mV za pokuse, a model u N i dalje prima svoj kalibrirani `emg_processed`. Nakon ponovnog pokretanja laboratorijskog pokretača, za prikaz brzog kanala u PlotJuggleru odaberi `/shimmer1/emg_fast_rms`, polje `emg_ch1`.

Za pokus s Koopmanom i ulazom mogu se kombinirati povijest procijenjene sile i pristigle značajke brzog EMG-a. Sljedeća provjera treba koristiti nepredvidive pauze i mjeriti koliko ranije signal najavi početak stiska te koliko je lažnih najava u mirovanju. Treba usporediti i RMSE pri istim vremenima primitka. [DMDc, Proctor i sur.](https://arxiv.org/abs/1409.6358) · [Koopman s ulazom, Korda i Mezić](https://arxiv.org/abs/1611.03537) · [Rani EMG pri hvatanju, Rodriguez Martinez i sur.](https://doi.org/10.1088/1741-2552/ab673f)

## Tehnička provjera

Prošla su 52 lokalna testa jezgre, izvještaja, čitanja EMG paketa i pokretača. Sintetički ROS 2 integracijski test potvrdio je poruke s brzog RMS kanala, dvije sinkronizirane snimke, trening, procjenu, prognozu i oporavak nakon prekida. Brzi RMS nije još mjeren uživo s fizičkom opremom. Pokrenuti PlotJuggler i estimator zadržali su kalibraciju iz duljih stisaka.

## Zadnji pokus uživo

Nakon ponovnog pokretanja laboratorija s novim kodom i modelom iz duljih stisaka potvrđene su fizičke poruke s 4C91 na `/shimmer1/emg_fast_rms` i prognoza na `/grip_force_predicted`. [Zapis pokretanja i aktivacije](zapisi/20261204-135020/grip_services.log).

Za [zadnji graf u PlotJuggleru](06-zadnji-stisak.png) nema sačuvanih izvornih uzoraka tog stiska u projektnim CSV ili ROS bag zapisima. Sljedeće su približne vrijednosti očitane iz piksela grafa sile.

| Interval na slici | Dinamometar | Procjena | Prognoza |
|---|---:|---:|---:|
| 54–56,5 s, prije većeg stiska, vrh | 2,5 N | 116 N | 102 N |
| 57,5–66,5 s, dio stiska, vrh | 173 N | 198 N | 193 N |
| 57,5–66,5 s, RMSE prema dinamometru | — | oko 28 N | oko 38 N |

RMSE sa slike koristi samo stupce piksela na kojima su sve krivulje vidljive. Iz njega se ne može pouzdano odrediti horizont pojedine točke zelene krivulje ni stvarna vremenska prednost prognoze. Velik vrh procjene pri gotovo nultoj sili pokazuje lažnu najavu u tom intervalu. Za brojčanu potvrdu treba snimiti sve tokove u novom pokusu. [Vodič za nastavak rada](../../RAD_OD_DOMA.md).

## Naknadna analiza snimki

Dopisano nakon termina, iz spremljenih snimki i zapisa pokretača. Brojke iz gornjih tablica ponovljene su i slažu se.

### Prvi par snimki je zašumljen

| Snimke | Obrađeni EMG u mirovanju | Obrađeni EMG pri stisku | Korelacija EMG-a i sile |
|---|---:|---:|---:|
| `kalibracija_4C91_1204`, `provjera_4C91_1204` | 0,46–0,69 mV | 0,63–0,75 mV | 0,60 i 0,35 |
| `dugi_stisak_ucenje_1204`, `dugi_stisak_provjera_1204` | 0,008–0,009 mV | 0,41–0,46 mV | 0,99 i 0,98 |

Mirovanje je sila ispod 5 N, a stisak sila iznad 15 N. U prvom paru EMG u mirovanju jednako je visok kao pri stisku, a sirovi signal ima standardnu devijaciju od 2,2 do 2,7 mV prema 0,7 do 0,9 mV u drugom paru. Pad pogreške s 49,89 na 15,04 N zato ponajprije odražava bolji signal u drugom paru, a ne dulje stiske. Prvi par ne treba koristiti za učenje ni za zaključke o modelu.

### Model vrijedi za jedno postavljanje elektroda

Model iz duljih stisaka na prvom paru ima RMSE 72,26 i 89,81 N i u mirovanju pokazuje oko 100 N previše. Na snimci provjere oko 75 % vršne sile u prosjeku pokazuje 28,49 N premalo; u učenju je bio samo jedan stisak te jačine. Sve četiri snimke su slobodne, bez snimljenog maksimalnog stiska i bez vođenog protokola.

### Zašto prognoza ne nadmašuje zadržavanje

Obrađeni EMG je u fazi sa silom: korelacija je najveća uz pomak od 0 do 10 ms. U sirovom EMG-u početak aktivnosti, mjeren kao RMS zadnjih 50 ms iznad praga mirovanja, na četiri od osam stisaka drugog para prethodi sili od 5 N za 70 do 290 ms, a na preostala četiri za 0,8 do 1,2 s, što je vjerojatno priprema šake prije stiska. Sirovi EMG stiže oko 270 ms kasnije nego sila s istom vremenskom oznakom, što tu prednost poništava.

Kašnjenje sirovog EMG-a je stalno unutar jednog pokretanja, a između pokretanja se razlikuje (287 do 382 ms u sedam snimki). Poravnanje EMG-a i sile zato nosi pomak od oko ±50 ms, pa su navedene prednosti približne.

### Aktivnost bez stiska

Na zadnjem grafu EMG raste na 0,4 do 0,6 mV dok dinamometar pokazuje manje od 3 N, pa procjena ispravno slijedi mišićnu aktivnost koja nije stisak. U drugom paru brzi RMS je iznad praga mirovanja u 5 i 13 % vremena bez sile. Jedan EMG kanal ne razlikuje stisak od drugih pokreta šake.

### Pokretanja

U 75 minuta zabilježeno je 18 pokretanja. Četiri su stala jer Shimmer nije odgovorio nazivom, a četiri jer se dinamometar nije spojio. U zapisima čvorova nema iznimki osim prekida pri zaustavljanju.
