# Stanje i plan projekta – sila stiska iz sEMG-a

Ažurirano 4. prosinca 2026. Za rad u laboratoriju koristite [pokretanje i dijagnostiku](POKRETANJE.md) te [snimanje, treniranje i učitavanje modela](SNIMANJE_I_MODEL.md).

## Implementirano

- `./pokreni.sh` odabire jedan dostupan Shimmer ili koristi uređaje navedene s `--shimmers`. Zadano uzorkovanje Shimmera je 512 Hz, a dinamometra 200 Hz. EMG obrada i novi CSV-ovi koriste prvi kanal. PlotJuggler prikazuje taj kanal uz izmjerenu, ciljnu, estimiranu i prognoziranu silu.
- `/record_grip` (`RecordGrip.srv`) snima sirovi i obrađeni EMG te silu s vremenskim oznakama. Sprema izvorne tokove, tablicu poravnatu na oznake dinamometra i metapodatke. Snimanje ima vođeni i slobodni način. `--mvc-from SNIMKA` uzima najveću izmjerenu silu iz snimke maksimalnog stiska za ciljeve vođenog pokusa.
- `/train_grip_model` (`TrainGrip.srv`) uči ridge model iz odabranih snimki i izvještava MAE i RMSE na posebno navedenim validacijskim snimkama. Ulaz je prvi kanal u trenutku procjene i na pet vremenskih odgoda, do 500 ms u prošlost. Iste odgode koriste se za treniranje i procjenu uživo. Starije dvokanalne snimke mogu poslužiti kao ulaz.
- `/load_grip_model` (`LoadGripModel.srv`) provjerava i učitava JSON model. Estimator objavljuje `/grip_force_estimated` u njutnima i čeka novu valjanu povijest nakon prekida EMG-a. Način `./pokreni.sh --model PUTANJA` pokreće obradu i estimaciju bez dinamometra, odabire Shimmer prema modelu i automatski učitava model. Provjera tog načina rada ostaje otvorena.
- Estimator uz procjenu objavljuje `/grip_force_predicted`: Hankel-DMD prognozu procjene do 500 ms iza njezina zadnjeg uzorka, s vremenskom oznakom trenutka na koji se odnosi. `python3 scripts/analiza.py predict` na spremljenim snimkama uspoređuje prognozu sa zadržavanjem zadnje procjene. Postupak i razlike prema radu opisani su u [PREDIKCIJA.md](PREDIKCIJA.md).
- `python3 scripts/analiza.py fit-static` uči statički model: ridge regresiju na lomljenim linearnim značajkama obrađenog EMG-a s izlazom ograničenim na raspon sile iz učenja. Estimator učitava i taj oblik modela.
- `emg_processor` objavljuje i `/<shimmer>/emg_fast_rms`, RMS zadnjih 50 ms sirovog EMG-a, a `python3 scripts/analiza.py fast-emg` ga isprobava kao ulaz za prognozu.
- `python3 scripts/analiza.py` bez ROS-a pokazuje što snimke sadrže i kolika je pogreška modela po razinama sile. Za vođeni pokus uspoređuje cilj i držanu silu po fazama. Upozorava kad ispitanik nije pratio zadane razine ili kad snimka sadrži premalo stiska da bi pogreška nešto govorila o modelu.
- `./pokreni.sh record` ispisuje taj izvještaj nakon svake snimke, a `./pokreni.sh train` nakon treniranja. Obje naredbe primaju oznaku sesije ili početak ID-ja umjesto cijelog ID-ja snimke.

Upozorenja ispisuje pokretač. Sami servisi ih ne vraćaju, pa ih izravan `ros2 service call` ne prikazuje.

## Što je provjereno

| Provjera | Rezultat |
|---|---|
| Jedan sintetički Shimmer | `./pokreni.sh self-test` prošao je 24. studenoga u ROS 2 Humble kontejneru na GitHubu: cijeli postupak snimanja, treniranja i procjene, uključujući izvještaj nakon `record` i `train`, oznake sesija, oporavak nakon prekida EMG-a i odbijanje nevaljanog modela. Prošlo je i 9 testova pokretača i 4 testa čitanja EMG paketa. Provjera se ponavlja nakon svakog slanja na GitHub. Od 27. studenoga test pokriva i prognozu: poruke stižu redom i ispred procjene. Na računalu s opremom izmjene od 22. studenoga nadalje još nisu pokrenute. |
| Testovi bez ROS-a | 39 testova poravnanja, odgoda, regresije, izvještaja, prognoze i brzog RMS-a prolazi na Ubuntuu 22.04 sa sistemskim Pythonom 3.10 i NumPyjem (provjera na GitHubu) te na Windowsu s Pythonom 3.13 i NumPyjem 2.3. |
| Snimke od 13. studenoga | `P01_validacija` ne sadrži stisak, a `P01_ucenje` samo nekoliko kratkih koji ne prate zadane razine. MAE 3,57 N i RMSE 4,17 N na 5 900 validacijskih redaka (5,04 N bez vremenskih odgoda) zato opisuju pogrešku u mirovanju. Na `P01_mvc`, jedinoj snimci s pravim stiskom, isti model ima RMSE 25,0 N i od polovice vršne sile naviše procjenjuje premalo. |
| Snimke od 4. prosinca | Par `dugi_stisak_ucenje_1204` i `dugi_stisak_provjera_1204` ima čist signal (korelacija EMG-a i sile 0,99 i 0,98). Statički model naučen na prvoj ima na drugoj RMSE 15,04 N i MAE 9,26 N, uz 28 N premalo oko 75 % vršne sile. Raniji par `kalibracija_4C91_1204` i `provjera_4C91_1204` je zašumljen i ne koristi se. Sve su snimke slobodne, bez maksimalnog stiska i vođenog protokola. |
| Predikcija | Na čistom sintetičkom valu prognoza je točna. Na snimci `dugi_stisak_provjera_1204` Hankel-DMD je prema izmjerenoj sili lošiji od zadržavanja zadnje procjene na 100, 250 i 500 ms (17,10 prema 16,02 N, 22,62 prema 19,74 N, 33,19 prema 27,42 N). Ni izravna regresija ni brzi RMS nisu bolji od zadržavanja. Korist predikcije nije pokazana. |
| Fizički uređaji | Dana 4. prosinca sustav je radio sa Shimmerom 4C91 i dinamometrom: snimanje, treniranje, procjena i prognoza uživo te brzi RMS kanal. Od 18 pokretanja osam je stalo na Bluetooth vezi Shimmera ili dinamometra. Način bez dinamometra nije provjeren. Pojedinosti su u [laboratorijskom dnevniku](dokumenti/lab-2026-12-04/README.md). |
| Kašnjenje | U tri postojeće snimke obrađeni EMG stiže s medijanom od 605 do 656 ms nakon vremenske oznake uzorka, uz 95. percentil od 801 do 854 ms. Sirovi EMG stiže nakon 303 do 359 ms. Kašnjenje same procjene nije izmjereno. |

Putanja modela, ulazne snimke i naredba za učitavanje zapisane su u [uputama za snimanje i model](SNIMANJE_I_MODEL.md#referentni-model-za-shimmer-4c91).

## Preostali koraci

1. **Provjeriti signal prije svakog snimanja.** Obrađeni EMG u mirovanju mora biti višestruko niži nego pri stisku; 4. prosinca dobar signal imao je 0,008 mV u mirovanju i oko 0,4 mV pri stisku. Ako nije tako, popraviti kontakt elektroda prije snimanja.
2. **Snimiti vođene pokuse i istrenirati model.** Snimiti maksimalni stisak pa vođene pokuse s `--mvc-from`, najmanje jedan za učenje, jedan za provjeru i jedan koji ne sudjeluje ni u čemu. Model vrijedi samo za to postavljanje elektroda. Za svaki pokušaj zabilježiti položaj ruke i elektroda.
3. **Snimiti sve tokove u jedan ROS bag.** Uz izmjerenu silu spremiti procjenu, prognozu, sirovi i obrađeni EMG te brzi RMS, naredbom iz [RAD_OD_DOMA.md](RAD_OD_DOMA.md). Bez te snimke kašnjenje pri primitku i stvarna prednost prognoze ne mogu se izmjeriti.
4. **Izmjeriti točnost i kašnjenje na novim pokušajima.** Dogovoriti prag pogreške u N ili % MVC i prihvatljivo kašnjenje. MAE, RMSE i pomak po razinama sile daje `python3 scripts/analiza.py evaluate`. Pogrešku pri stisku i otpuštanju, starost procjene pri primitku i vremensko poravnanje dinamometra i EMG-a još treba izračunati zasebno. Odvojiti cijele snimke za učenje, odabir postavki i završni test.
5. **Odlučiti o predikciji.** Obrađeni EMG je u fazi sa silom, pa prognoza iz njega nema što iskoristiti. Početak aktivnosti u sirovom EMG-u na polovici stisaka prethodi sili za 70 do 290 ms, ali sirovi EMG stiže oko 270 ms kasnije nego sila. Sljedeći pokus treba koristiti brzi RMS kao ulaz i izmjeriti stvarno kašnjenje Shimmera; za svaki stisak usporediti trenutak najave s početkom sile i brojiti lažne najave u mirovanju.
6. **Pripremiti demonstraciju i predaju.** Dokumentirati protokol, model, konfiguraciju, grafove i rezultate ponovljenih pokušaja. S nastavnicima potvrditi potreban broj sudionika, kriterije završetka i je li predikcija obavezna. Provjeriti i demonstraciju s priključenim samo Shimmerom i učitanim modelom.

## Radovi i primjena

- Vremenske odgode u estimaciji preuzete su kao ideja iz rada Bazina i sur. Estimacija ovdje koristi ridge regresiju, a rad i nelinearne značajke. Predikcija slijedi DMD prediktor iz rada u pojednostavljenom obliku. [Koopman-driven Grip Force Prediction Through EMG Sensing](https://arxiv.org/html/2409.17340)
- Za doradu prediktora referenca su rafiniranje Ritzovih vektora i provjera reziduala u DDMD-RRR-u te numerički stabilna procjena amplituda odabranih modova. [Data Driven Modal Decompositions](https://arxiv.org/pdf/1708.02685) · [Least Squares with Applications to DMD](https://arxiv.org/pdf/1811.12562)
