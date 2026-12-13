# Laboratorijski dnevnik — 11. prosinca 2026.

Za pripremu prezentacije i demonstracije otvori [Rad od doma](../../RAD_OD_DOMA.md). Radna mapa je bila `~/emg2026-main`. Postav uključuje prvi kanal Shimmera 4C91 na 512 Hz i Go Direct dinamometar GDX-HD 151025S9 na 200 Hz.

## Sustav i izmjene

- `record` čeka Enter prije slobodnog ili vođenog snimanja. Ctrl+C prije početka otkazuje snimku.
- U ROS estimatoru je DDMD-RRR zadana varijanta Hankel-DMD prognoze. U izvanmrežnoj analizi `predict` daje obični Hankel-DMD, a `predict --ddmd-rrr` uključuje rafinirane Ritzove vektore. Prognoza se računa iz povijesti procijenjene sile.
- Sintetički integracijski test prošao je s uključenim DDMD-RRR-om. Na fizičkoj opremi provjereni su oba senzora, snimanje, treniranje, učitavanje modela i oba izlaza uživo. Shimmerov RFCOMM može tražiti sudo lozinku u lokalnom terminalu. Dinamometar se nulira s neopterećenom ručkom.
- Pretplata PlotJugglera uključuje obrađeni EMG, izmjerenu silu, cilj vođenog pokusa, procjenu i prognozu. Nakon ponovnog pokretanja sustava treba učitati model naredbom `estimate`. Nakon učitavanja prognoza treba oko sekundu neprekinute povijesti.

## Snimke i modeli

| Snimka | Uloga i rezultat |
|---|---|
| `P02_mvc` | Prvi pokušaj, 185,8 N. Ispitanik ga je ponovio. |
| [P02_mvc_2](../../grip_data/recordings/5c00fc70dc0a482c9cd5daa6c45e372b/) | Referenca za vođene pokuse, 230,5 N, 99,9 % pokrivenosti. |
| `P02_ucenje` | Prvi vođeni pokušaj, 3/4 cilja. Pri cilju 173 N držano je 134 N. |
| [P02_ucenje_2](../../grip_data/recordings/8e04d0fc8fc445cb81d102a27088b813/) | Učenje, 4/4 cilja, 99,9 % pokrivenosti. |
| [P02_validacija](../../grip_data/recordings/69ead30a04a449ed8c11324ee584b648/) | Validacija, 4/4 cilja, 100 % pokrivenosti. |
| [P02_test](../../grip_data/recordings/bd86bab0e83f4278af101c1686420246/) | Završni test, 4/4 cilja, 99,9 %. Postoje dvije snimke istog imena. Za rezultate u nastavku koristi ID `bd86bab0e83f4278af101c1686420246`. |
| [P02_rana_najava](../../grip_data/recordings/025139fefe5c4d90a0a0493095ec6b0e/) | Slobodni pokus s pet stisaka, 99,8 % pokrivenosti. |
| [P02_kalibracija_v2](../../grip_data/recordings/8d7998a2f7a94508a6dd991f41446120/) i [P02_provjera_kalibracije_v2](../../grip_data/recordings/bf26d1db70ca4b7ebd881d73e10565ef/) | Dodatna kalibracija s duljim mirovanjem i različitim jačinama, zatim zasebna slobodna provjera. |
| [P02_kalibracija_140](../../grip_data/recordings/e8facea21ed842a991e66519ac3b9fda/) i [P02_provjera_140](../../grip_data/recordings/7179f5f1aeab44439726717ec9118326/) | Dodatna kalibracija srednjeg stiska i zasebna provjera. U provjeri je vrh bio 139,4 N. |

Faze vođenog pokusa bile su 100, 75, 50 i 25 % od 230,5 N, uz pauze. `grip_eval/P02_test` čuva svih sedam ROS tema. U `grip_eval/P02_rana_najava` ciljna tema ima 0 poruka jer je pokus slobodan.

## Završni vođeni test

Na istih 5.692 uzoraka:

| Model | MAE | RMSE | RMSE pri oko 100 % MVC |
|---|---:|---:|---:|
| [Ridge P02](../../grip_data/models/28db69693c354425b8919653c64156e2.json) | 19,25 N | 26,56 N | 21,34 N |
| [Statički Koopman P02](../../grip_data/models/fc0a277dee124aada12c8d87d8fe4fcc.json) | 16,85 N | 26,46 N | 9,93 N |

Ridge uživo u bagu daje 19,4 N MAE i 26,5 N RMSE. Od oznake procjene do zapisa u bagu prošlo je oko 30 ms u medijanu i 46 ms na 95. percentilu. To je starost poruke pri zapisu. Vremensko poravnanje senzora treba uzeti u obzir za mjerenje kašnjenja od početka stiska.

| Horizont | Zadržavanje zadnje ridge procjene | Ridge + Hankel-DMD | Ridge + DDMD-RRR | Koopman + DDMD-RRR |
|---|---:|---:|---:|---:|
| 100 ms | 33,05 | 31,73 | 31,96 | 33,61 |
| 250 ms | 43,56 | 42,29 | 41,91 | 44,12 |
| 500 ms | 59,35 | 59,72 | 57,59 | 59,11 |

Tablica prikazuje RMSE prognoze u N prema dinamometru. DDMD-RRR s ridgeom daje oko 3–4 % manju pogrešku od zadržavanja zadnje procjene na ovoj snimci.

![PlotJuggler tijekom završnog vođenog testa](vodeni-test.png)

## Rana najava

Prag sile morao je biti prijeđen najmanje 100 ms. Vrijeme najave je vrijeme primitka poruke u ROS bagu nakon te potvrde. Početak izmjerene sile određen je po oznaci uzorka, uz isti uvjet od 100 ms. Najave su se uparivale sa stiscima jedan na jedan unutar ±500 ms.

| Prag | DDMD-RRR | Procjena bez prognoze |
|---|---|---|
| 15 N | 3/5 uparenih, medijan prednosti 123 ms, 8 neuparenih najava | 3/5 uparenih, medijan prednosti 113 ms, 9 neuparenih najava |
| 25 N | 5/5 uparenih, medijan kašnjenja 28 ms, 2 neuparene najave | 5/5 uparenih, medijan kašnjenja 24 ms, 1 neuparena najava |

Pokus zasad ne potvrđuje pouzdanu ranu najavu. Prognoze su u vođenom bagu stizale oko 469 ms prije **vremena za koje su izdane**. Prednost stvarne najave početka stiska mjeri se zasebno. U slobodnom bagu medijani `received_ns − stamp_ns` bili su −52 ms za sirovi i −14 ms za obrađeni EMG, pa je za apsolutno kašnjenje prvo potrebno provjeriti vremenske oznake senzora.

## Dorade kalibracije i prikaz uživo

- Početni ridge pri nultom EMG-u računa oko 11,5 N, a pri stalnih 0,02 mV oko 14,9 N. Na jakoj kontrakciji mogao je procijeniti prenisko. Zato smo snimili dulje mirovanje i ponovljene različite jačine.
- Na `P02_provjera_kalibracije_v2` ukupni RMSE redom iznosi **20,77 N** za početni ridge, **16,94 N** za [ridge s dodatnom kalibracijom](../../grip_data/models/b86feed7cbf74f049d14d054b535cd23.json) i **13,65 N** za [novi statički Koopman](../../grip_data/models/23ae19ba92b34af993641f8602fc824a.json). Njihov prosječni pomak u mirovanju redom iznosi +15,70, +9,48 i +4,37 N. Statički model na ranijem vođenom testu ima 38,14 N RMSE, pa korist ovisi o vrsti pokusa.
- Na `P02_provjera_140` usporedili smo 2.995 uzoraka s izmjerenih 120–150 N. [Koopman za srednji stisak](../../grip_data/models/248708adf58d4f009d5183bf750906d3.json) smanjio je pomak s **+32,63 na +8,91 N**, a MAE s **35,54 na 13,04 N**. U mirovanju je pomak bio +0,70 N. Na ranijoj snimci s različitim jačinama model daje 15,29 N RMSE i slabije prati najjače stiske. Ovaj je model posljednji učitan uživo.
- Statički modeli ograničavaju procjenu i prognozu na maksimalnu izmjerenu silu iz treninga. Granica je približno 226 N za prethodni statički model i 218 N za model srednjeg stiska. Kada se šaka stisne bez opterećenja ručke, procjena i prognoza reagiraju na EMG, a izmjerena sila ostaje oko 0 N. Takav pokušaj služi provjeri odziva. Mjerenje točnosti zahtijeva stisak na dinamometru.
- Na dodatnoj probi uživo s novim modelom precjenjivanje srednje sile ponovilo se. Najkorisniji sljedeći pokus je zadržati 140 N na ručki u više ponavljanja s istim hvatom, zatim ponoviti s promijenjenim položajem zgloba i provjeriti stabilnost EMG-a pri istoj sili.

[Graf s prvim stiskom bez dinamometra i drugim na ručki](bez-i-s-dinamometrom.png) · [Dodatna proba uživo nakon kalibracije srednjeg stiska](provjera-uzivo.png)

## Naknadna analiza snimki

Dopisano 13. prosinca, iz spremljenih snimki i dvaju bagova. Brojke iz gornjih tablica procjene, prognoze i starosti poruka ponovljene su i slažu se. Analiza rane najave nije ponavljana.

### Signal i protokol

U svih dvanaest snimki obrađeni EMG je u mirovanju 0,01 do 0,03 mV, a pri stisku 0,5 do 0,8 mV. Korelacija EMG-a i sile je 0,96 do 0,99, osim u `P02_rana_najava` (0,76), gdje su stisci kratki. Od dviju snimki `P02_test` ranija (`302a8c25…`) nije pratila razinu od 100 %: držano je 173 N uz cilj 230,5 N.

### Model precjenjuje srednje razine jer EMG za istu silu raste

Na završnom testu oba modela procjenjuju 22 do 35 N previše oko 50 i 75 % maksimalnog stiska. Omjer EMG-a i držane sile rastao je iz pokusa u pokus:

| Snimka | Početak (UTC) | 100 % | 75 % | 50 % | 25 % |
|---|---|---:|---:|---:|---:|
| `P02_ucenje_2` | 12:25 | 0,49 | 0,60 | 0,43 | 0,34 |
| `P02_validacija` | 12:28 | 0,47 | 0,55 | 0,51 | 0,36 |
| `P02_test` (`302a8c25…`) | 12:30 | 0,47 | 0,61 | 0,56 | 0,41 |
| `P02_test` (`bd86bab0…`) | 12:31 | 0,53 | 0,66 | 0,66 | 0,41 |

Vrijednosti su obrađeni EMG u mV po 100 N držane sile, iz druge polovice svake faze. Na razini 50 % omjer je između učenja i završnog testa narastao za oko polovicu. Najvjerojatniji uzrok je umor: pokusi su išli s jednom do tri minute razmaka, a završni test počeo je manje od minute nakon prethodnog. To je tumačenje, zasebnim pokusom nije potvrđeno. Za sljedeći termin vrijedi odmor od nekoliko minuta između pokusa ili učenje na više pokusa raspoređenih kroz termin.

### Kašnjenje nakon izmjene od 4. prosinca

| Mjera | Do 4. prosinca | 11. prosinca |
|---|---:|---:|
| Obrađeni EMG nakon sirovog, po vremenu primitka | oko 310 ms | 38 ms |
| Od primitka sirovog EMG-a do primitka procjene, u bagovima | nije mjereno | 49 i 67 ms |
| RMSE procjene u trenutku oznake i u trenutku primitka, `P02_test` | nije mjereno | 26,5 i 27,5 N |

Zaostatka od 287 do 382 ms u sirovom EMG-u više nema, pa je uzrok u čitaču potvrđen. Kašnjenje procjene sada stoji oko 1 N pogreške.

### Vremenske oznake Shimmera bježe ispred sata računala

Medijan razlike primitka i oznake sirovog EMG-a pao je s −5 ms u 12:16 na −81 ms u 13:08, oko 1,7 ms po minuti rada ili 28 ppm. Oznaka se jednom veže uz vrijeme primitka prvog uzorka i dalje slijedi sat uređaja, koji ide brže od sata računala. Odatle negativna vremena.

Posljedice:

- Starost procjene izračunata iz oznake (30 ms u gornjem odjeljku) manja je od stvarne za nakupljeni pomak, koji je u vođenom bagu bio 18 ms.
- Poravnanje EMG-a i sile klizi tijekom rada: model učen na početku termina vidi krajem termina EMG pomaknut za nekoliko desetaka milisekundi.
- Apsolutno kašnjenje Bluetootha i dalje nije izmjereno, jer prva oznaka već sadrži kašnjenje prvog uzorka.

Kašnjenja zato treba navoditi kao razlike vremena primitka ili razlike među tokovima, a ne kao primitak minus oznaka EMG-a.

### Prognoza na više snimki

Promjena RMSE-a prema dinamometru u odnosu na zadržavanje zadnje procjene, za ridge `28db6969…` (negativno je bolje):

| Snimka | Hankel-DMD, 100 / 250 / 500 ms | DDMD-RRR, 100 / 250 / 500 ms |
|---|---|---|
| `P02_test` (`bd86bab0…`) | −4 / −3 / +1 % | −3 / −4 / −3 % |
| `P02_validacija` | −2 / 0 / +1 % | −3 / −2 / −1 % |
| `P02_provjera_140` | −2 / −2 / +1 % | −2 / −4 / −3 % |
| `P02_provjera_kalibracije_v2` | +3 / +6 / +7 % | +1 / +3 / +4 % |
| `P02_rana_najava` | −5 / −7 / −10 % | −1 / −1 / 0 % |
| `dugi_stisak_provjera_1204`, model od 4. prosinca | +7 / +15 / +21 % | +2 / +5 / +8 % |

DDMD-RRR je na pet od šest snimki bolji od osnovnog Hankel-DMD-a. Prema zadržavanju je bolji na tri snimke, lošiji na dvije i jednak na jednoj, uvijek unutar nekoliko postotaka. Uživo, u bagu završnog testa, prognoza s prednošću od 469 ms ima 55,6 N prema 57,2 N za zadržavanje, a u slobodnom bagu 42,8 prema 42,5 N. Korist prognoze time nije pokazana.
