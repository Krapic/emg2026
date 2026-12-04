# EMG 2026 Rad od doma i sljedeći laboratorijski pokus

Otvori ovu datoteku nakon raspakiravanja ZIP-a i pokreni naredbe iz korijena mape `emg2026-main`. Za analizu, treniranje i usporedbu na spremljenim snimkama dovoljni su Python 3 i NumPy. ROS, PlotJuggler i senzori trebaju tek za prikaz uživo i nova mjerenja.

## Što je spremljeno i što smo postigli

- [Laboratorijski dnevnik 4. prosinca 2026.](dokumenti/lab-2026-12-04/README.md) sadrži povijest kalibracija, jednadžbe, rezultate, poveznice na izvorne snimke i slike, dijagnostiku Bluetootha te zadnji graf.
- [Aktivni model iz duljih stisaka](grip_data/models/295409e4668142389c3a384f97d21aae.json) smanjio je RMSE procjene trenutne sile s **49,89 na 15,04 N** na drugom pokusu. Taj pokus doseže oko **199 N**. Pri držanju je procjena još u prosjeku **16,34 N preniska**.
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
