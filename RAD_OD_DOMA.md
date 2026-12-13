# EMG 2026 Rad od doma i sljedeći laboratorijski pokus

Otvori ovu datoteku nakon raspakiravanja ZIP-a i pokreni naredbe iz korijena mape `emg2026-main`. Za analizu, treniranje i usporedbu na spremljenim snimkama dovoljni su Python 3 i NumPy. ROS, PlotJuggler i senzori trebaju tek za prikaz uživo i nova mjerenja.

## Priprema za sljedeću prezentaciju

1. **Raspakiraj ažurirani ZIP u novu mapu.** Otvori [dnevnik 11. prosinca](dokumenti/lab-2026-12-11/README.md) i uzmi graf vođenog testa te tablice procjene i prognoze. Za usporedbu izvan ROS-a dovoljan je Python s NumPyjem. Na Windowsu koristi `python` umjesto `python3`.
2. **Reproduciraj rezultate.** Koristi puni ID završne snimke jer dvije snimke imaju oznaku `P02_test`. Ispod su naredbe za glavne brojke.
3. **Pripremi pet slajdova.** Predložen redoslijed je cilj projekta, postav Shimmer + dinamometar, postupak učenja i neovisne provjere, rezultati procjene i prognoze, demonstracija i ograničenja. Pokaži RMSE od oko 26,5 N za procjenu i tablicu prognoze. Za 500 ms DDMD-RRR je dao 57,59 N prema 59,35 N pri zadržavanju zadnje procjene. Pouzdana rana najava nije potvrđena na slobodnom pokusu.
4. **Uvježbaj demonstraciju i pripremi rezervni graf.** Koristi Shimmer 4C91 i dinamometar. Na grafu pokaži mirovanje, slab, srednji i jak stisak na ručki te potpuno otpuštanje. Ako oprema ili Bluetooth zakažu, prikaži [spremljeni graf završnog testa](dokumenti/lab-2026-12-11/vodeni-test.png). Stisak bez opterećenja ručke može pokazati odziv na EMG, a za usporedbu u N pokaži stisak na dinamometru.
5. **Pripremi Git.** Nakon raspakiravanja provjeri `git status`. Ako je ZIP samo izvorni kod bez povijesti, prenesi provjerene izmjene u svoj postojeći klon. ROS bagovi su u ZIP-u pod `grip_eval/` i prema postojećem `.gitignore` ostaju izvan redovitog Git commita.

```bash
python3 scripts/analiza.py evaluate 28db69693c354425b8919653c64156e2 --recordings bd86bab0e83f4278af101c1686420246
python3 scripts/analiza.py evaluate fc0a277dee124aada12c8d87d8fe4fcc --recordings bd86bab0e83f4278af101c1686420246
python3 scripts/analiza.py predict 28db69693c354425b8919653c64156e2 --recordings bd86bab0e83f4278af101c1686420246
python3 scripts/analiza.py predict 28db69693c354425b8919653c64156e2 --recordings bd86bab0e83f4278af101c1686420246 --ddmd-rrr
```

Za probu uživo izgradi projekt prema odjeljku ROS 2. U prvom terminalu pokreni `./pokreni.sh --shimmers 1` i pričekaj **SPREMNO** s neopterećenom ručkom tijekom nuliranja. U drugom terminalu iz korijena projekta učitaj ridge iz završnog testa naredbom `./pokreni.sh estimate grip_data/models/28db69693c354425b8919653c64156e2.json`. Za prikaz srednjeg stiska možeš zatim pokazati statički model naredbom `./pokreni.sh estimate grip_data/models/248708adf58d4f009d5183bf750906d3.json`. Pri promjeni modela pričekaj oko sekundu za prognozu. Ako je streaming u PlotJuggleru zaustavljen, klikni **Start** i potvrdi odabrane teme.

U današnjem kodu estimator prihvaća statički Koopman kroz `estimate` u pokrenutom sustavu. Pokretački argument `--model` za rad samo sa Shimmerom trenutačno prihvaća ridge. Taj način rada još treba zasebno provjeriti na opremi prije demonstracije.

## Povijest do 4. prosinca


- [Laboratorijski dnevnik 4. prosinca 2026.](dokumenti/lab-2026-12-04/README.md) sadrži povijest kalibracija, jednadžbe, rezultate, poveznice na izvorne snimke i slike, dijagnostiku Bluetootha te zadnji graf.
- [Model od 4. prosinca iz duljih stisaka](grip_data/models/295409e4668142389c3a384f97d21aae.json) smanjio je RMSE procjene trenutne sile s **49,89 na 15,04 N** na drugom pokusu. Taj pokus doseže oko **199 N**. Pri držanju je procjena još u prosjeku **16,34 N preniska**.
- Na istom pokusu Hankel-DMD pri **500 ms od oznake uzorka** daje **33,19 N RMSE**, a zadržavanje zadnje procjene daje **27,42 N**. U zadnjem grafu postoji vrh procjene od približno 116 N dok dinamometar pokazuje manje od 3 N. Za taj graf imamo sliku, pa su te vrijednosti približne.
- Brzi kanal `/shimmer1/emg_fast_rms` radi s fizičkim Shimmerom. Koristi posljednjih 50 ms sirovog EMG-a i osvježava se približno svakih 25 ms. To je signal u mV za pokuse. Trenutačna prognoza u N koristi Hankel-DMD nad procijenjenom silom.

## Analiza i treniranje bez opreme

Na Windowsu u naredbama koristi `python` umjesto `python3` ili odgovarajući Python iz virtualnog okruženja. Instaliraj NumPy u Python okruženje koje koristiš. Za pokretanje testova dodaj pytest.

```bash
python3 scripts/analiza.py
python3 scripts/analiza.py check dugi_stisak_provjera_1204
python3 scripts/analiza.py evaluate 295409e4668142389c3a384f97d21aae --recordings dugi_stisak_provjera_1204
python3 scripts/analiza.py predict 295409e4668142389c3a384f97d21aae --recordings dugi_stisak_provjera_1204 --horizons 100 250 500
python3 scripts/analiza.py fast-emg dugi_stisak_ucenje_1204 --validation dugi_stisak_provjera_1204 --window-ms 50 --horizons 50 100 250
python3 scripts/analiza.py fit-static dugi_stisak_ucenje_1204 --validation dugi_stisak_provjera_1204
```

`fit-static` sprema novi JSON s novim ID-jem u `grip_data/models/`. Koristi eksplicitni ID kad uspoređuješ rezultate jer `evaluate` i `predict` bez ID-ja uzimaju najnoviji model. `predict` mjeri horizont od **oznake uzorka** i prikazuje pogrešku prema dinamometru u N te zasebno sličnost oblika s EMG-om bez jedinice. `fast-emg` mjeri horizont od **zabilježenog primitka sirovog EMG-a** i služi za odvojeni pokus s brzim kanalom.

```bash
cd src/shimmer_ros2
python3 -m pytest test/test_fast_emg.py test/test_grip_data.py test/test_grip_report.py test/test_grip_forecast.py
```

## ROS 2 i PlotJuggler

Za pokretanje s opremom koristili smo **Ubuntu 22.04 i ROS 2 Humble**. Instalacija ovisnosti opisana je u [KRENI_OVDJE.md](KRENI_OVDJE.md). Iz korijena raspakiranog projekta:

```bash
chmod +x pokreni.sh src/shimmer_ros2/scripts/bind_shimmer_to_rfcomm.sh
source /opt/ros/humble/setup.bash
colcon build --symlink-install --cmake-args -DAMENT_CMAKE_SYMLINK_INSTALL=OFF
./pokreni.sh self-test --shimmers 1
```

Za fizički pokus pokreni `./pokreni.sh --shimmers 1`. Ostavi ručku neopterećenu tijekom nuliranja. Kad piše **SPREMNO**, potvrdi ROS topice u PlotJuggleru. U drugom terminalu iz iste mape učitaj model:

```bash
./pokreni.sh estimate grip_data/models/295409e4668142389c3a384f97d21aae.json
./pokreni.sh status
```

## Što raditi sljedeće

1. **Od doma reproducirajte postojeće rezultate i dogovorite kriterij uspjeha.** Zadržavanje zadnje procjene koristi se kao referenca na svim horizontima. Za svaku metodu zapišite RMSE cijele snimke i zasebno pogrešku pri početku, držanju i otpuštanju. Unaprijed odaberite prag sile i koliko dugo treba biti prijeđen. Na postojećim snimkama možete krenuti s pragom od 15 N i provjeriti je li stabilan u mirovanju.
2. **U laboratoriju snimite sve tokove u istom ROS bagu.** Uzmite odvojene cijele pokuse za učenje i provjeru. Varirajte jačinu, trajanje i pauze. Uključite nekoliko pokreta šake bez stiska kako biste vidjeli izazivaju li lažne najave. Zabilježite položaj elektroda i model. Dodatno upotrijebite `record` za sirovi EMG, silu i vrijeme primitka u CSV-u ako ćete ponavljati `fast-emg`.
3. **Napravite izvanmrežni Koopmanov pokus s ulazom.** Uz povijest procijenjene sile dajte modelu najnoviji RMS EMG-a i njegovu promjenu. DMDc je kandidat oblika (x_{k+1}=Ax_k+Bu_k). Za višekoračnu prognozu odredite što pretpostavljate o još nedostupnom EMG ulazu ili učite zaseban model po horizontu. U provjeru ulazi samo ono što je stiglo prije izdavanja prognoze. Usporedite novi model sa zadržavanjem, Hankel-DMD-om i izravnom regresijom pri istim vremenima izdavanja i istim ciljevima. [DMDc, Proctor i sur.](https://arxiv.org/abs/1409.6358).
4. **Prikažite stvarnu prednost i lažne najave.** Za svaki stisak usporedite vrijeme kad je najava stigla s početkom izmjerene sile. Zapišite medijan prednosti u ms, broj propuštenih i broj lažnih najava u mirovanju. Model koji smanjuje RMSE, ali stiže nakon početka stiska ili često daje lažne najave, ne zadovoljava cilj rane prognoze.

Snimanje svih tokova, iz posebnog terminala nakon pokretanja laboratorija:

```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
mkdir -p grip_eval
ros2 bag record -o grip_eval/pokus_01 \
  /grip_force_stream /grip_force_estimated /grip_force_predicted \
  /shimmer1/emg_stream /shimmer1/emg_processed /shimmer1/emg_fast_rms
```

Zaustavi snimanje s **Ctrl+C** i provjeri `ros2 bag info grip_eval/pokus_01`. Za drugi pokus koristi novo ime. Zabilježi i horizont koji se prikazuje. Tok prognoze nosi vrijeme **ciljnog uzorka**, pa za stvarnu prednost koristi i vrijeme zapisa poruke u bagu.
