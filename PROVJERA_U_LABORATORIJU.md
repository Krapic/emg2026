# Provjera u laboratoriju

Kontrolni popis za termin s opremom. Koraci idu od instalacije prema procjeni uživo. Ne prelazi na sljedeći dok prethodni ne prođe: tako se odmah vidi je li problem u senzoru, snimci ili modelu.

Primjeri koriste oznake `P02_…`. Za svakog novog ispitanika ili ponovljeni pokus uzmi novu oznaku.

## 1. Instalacija, bez opreme

Repozitorij je privatan, pa se na laboratorijskom računalu prvo prijavi na GitHub (`gh auth login` ili osobni pristupni token). Ovisnosti su u [KRENI_OVDJE.md](KRENI_OVDJE.md#prvo-kod-kuće).

```bash
git clone https://github.com/Krapic/emg2026.git
cd emg2026
source /opt/ros/humble/setup.bash
colcon build --symlink-install --cmake-args -DAMENT_CMAKE_SYMLINK_INSTALL=OFF
./pokreni.sh self-test
```

Ako je repozitorij na tom računalu već kloniran, umjesto kloniranja ga ažuriraj i ponovno izgradi. Izgradnja je potrebna nakon svake izmjene čvorova ili launch datoteka.

```bash
cd emg2026
git pull
source /opt/ros/humble/setup.bash
colcon build --symlink-install --cmake-args -DAMENT_CMAKE_SYMLINK_INSTALL=OFF
./pokreni.sh self-test
```

Stara mapa `emg2026` iz ZIP arhive nije klon i `git pull` u njoj ne radi. Preimenuj je i kloniraj repozitorij iznova.

- [ ] `self-test` završava retkom s RMSE-om validacije i prognoze, bez greške. Na GitHubu validacija daje oko 0,1 N, a medijan starosti procjene oko 50 ms.

## 2. Senzori pojedinačno

Uključi Shimmer 4C91 i dinamometar, ručku ostavi neopterećenom i pokreni `./pokreni.sh --shimmers 1`. Nakon poruke **SPREMNO** radi u drugom terminalu.

- [ ] `./pokreni.sh status` potvrđuje svježe tokove sirovog EMG-a, obrađenog EMG-a i sile.
- [ ] Dinamometar bez dodira pokazuje oko 0 N, pri stisku raste i vraća se na nulu.
- [ ] Ako postoji uteg poznate mase: 5 kg na ručki daje oko 49 N.
- [ ] Obrađeni EMG je u mirovanju nizak i miran, a pri stisku jasno raste i pada s otpuštanjem.

Ako EMG ne reagira na stisak, problem su elektrode ili njihov položaj, a ne softver. Ne snimaj dok ovo ne prođe.

## 3. Snimanje

```bash
./pokreni.sh record P02_mvc --free
./pokreni.sh record P02_pokus1 --mvc-from P02_mvc
./pokreni.sh record P02_pokus2 --mvc-from P02_mvc
./pokreni.sh record P02_pokus3 --mvc-from P02_mvc
```

U snimci `P02_mvc` ispitanik jednom stisne najjače što može. U ostalima prati ciljeve od 100, 75, 50 i 25 % tog stiska. Između pokusa odmori ruku minutu do dvije i ne pomiči elektrode.

Nakon svake snimke provjeri ispis:

- [ ] Ostvarene frekvencije su blizu 512 Hz za EMG i 200 Hz za silu, a pokrivenost je iznad 80 %.
- [ ] Vršna sila u `P02_mvc` je stvarni maksimalni stisak, a ne nekoliko njutna.
- [ ] U tablici faza držana sila prati cilj na sve četiri razine i nema retka s uskličnikom.
- [ ] Redak „Medijan kašnjenja od uzorka do primitka” pokazuje obrađeni EMG 20 do 45 ms iznad sirovog; 11. prosinca razlika je bila 38 ms. Sam iznos za sirovi EMG pada oko 1,7 ms po minuti rada i postaje negativan, jer Shimmerove oznake bježe ispred sata računala. Do 4. prosinca bilo je oko 330 i 630 ms.

Ako je sirovi EMG ponovno nekoliko stotina milisekundi iza oznake, ponesi zapisnike iz `.lab-run/`. Ako je obrađeni EMG nemirniji ili procjena lošija nego prije, u `src/shimmer_ros2/config/shimmer_config.yaml` postavi `processed_hop_ms: 0.0`, ponovi izgradnju iz 1. koraka i usporedi. Ta vrijednost vraća obradu u odvojenim blokovima od 0,5 s.

Ako izvještaj javi da razine nisu praćene, ponovi pokus pod novom oznakom, primjerice `P02_pokus1b`. U snimkama P01 nitko nije stiskao, pa model učen na njima ne govori ništa.

## 4. Treniranje

```bash
./pokreni.sh train P02_pokus1 --validation P02_pokus2 --activate
```

Gledaj tablicu pogreške po razinama sile, a ne samo ukupni RMSE.

- [ ] Nema upozorenja da snimka sadrži premalo stiska.
- [ ] Pogreška pri stisku nije višestruko veća nego u mirovanju.
- [ ] Pomak nije stalno negativan na višim razinama. Model učen na P01 od polovice sile naviše procjenjuje premalo.
- [ ] Zapisan je RMSE validacije u N i kao postotak maksimalnog stiska.

Prag za „dovoljno dobro” još nije dogovoren s nastavnicima. Zapisani brojevi su podloga za taj dogovor.

## 5. Procjena uživo i neovisna provjera

- [ ] Uz aktivan model ispitanik stisne nekoliko puta. U PlotJuggleru se procijenjena sila po obliku poklapa s izmjerenom. Zabilježi koliko za njom zaostaje; do 4. prosinca zaostajala je oko 0,6 s.
- [ ] `python3 scripts/analiza.py evaluate --recordings P02_pokus3` daje pogrešku na snimci koju model nije vidio ni pri učenju ni pri validaciji. To je broj za seminar.
- [ ] Zelena krivulja prognoze nastavlja se na procijenjenu silu i pri stisku je prestiže, bez skokova i bez bježanja izvan raspona sile.
- [ ] `python3 scripts/analiza.py predict --recordings P02_pokus3` pokazuje je li prognoza bolja od zadržavanja zadnje procjene. Tumačenje je u [PREDIKCIJA.md](PREDIKCIJA.md#provjera-na-snimkama).
- [ ] Tok uživo je spremljen naredbom `ros2 bag record` iz [KRENI_OVDJE.md](KRENI_OVDJE.md#što-prvo-napraviti-kad-imaš-opremu). Bez te snimke točnost i kašnjenje procjene uživo ne mogu se izračunati naknadno.
- [ ] Po želji: demonstracija samo sa Shimmerom i modelom prema [uputama za procjenu bez dinamometra](POKRETANJE.md#procjena-bez-dinamometra), s putanjom novog modela.

## 6. Snimanje za dokumentaciju

Video i fotografije snimaj tek kad 5. korak prođe, uz model koji je već aktivan. Prije toga napravi jedan probni prolaz bez kamere i provjeri da je obrađeni EMG u mirovanju nizak: uz šum procjena ne prati stisak i to se na snimci vidi.

Ispitanik mora pristati na snimanje. Lice ostaje izvan kadra.

**Video, 2 do 4 minute.** Mobitel stoji na stalku, vodoravno, tako da su u istom kadru ruka s dinamometrom i monitor s PlotJugglerom. Tako se vidi da krivulja prati stisak, bez naknadnog usklađivanja dviju snimki. Za oštru sliku krivulja istodobno snimaj ekran: u Ubuntuu 22.04 tipka `Print Screen` otvara alat u kojem se bira snimanje videa, a datoteka završi u `~/Videos/Screencasts`.

- [ ] Postav: elektrode na podlaktici, Shimmer, dinamometar u ruci.
- [ ] Pokretanje: `./pokreni.sh --shimmers 1` do poruke **SPREMNO**.
- [ ] Učenje: za kameru ponovi jedan vođeni pokus pod novom oznakom i pokaži ispis treniranja. U montaži se može ubrzati.
- [ ] Mirovanje 5 s: procijenjena sila stoji oko nule.
- [ ] Tri spora stiska različite jačine, svaki zadržan 3 do 4 s: procjena prati razinu.
- [ ] Nekoliko brzih stisaka: vidi se koliko procjena zaostaje za izmjerenom silom.
- [ ] Kratko zelena krivulja prognoze. Ne tvrdi da je točnija od zadržavanja zadnje procjene dok to ne pokaže `analiza.py predict`.
- [ ] Tijekom kadrova s procjenom uživo radi `ros2 bag record` iz 5. koraka, pod novim imenom izlaza. Iz te snimke dolaze brojke uz video.

**Fotografije.**

- [ ] Obje mjerne elektrode i referentna, s ravnalom u kadru.
- [ ] Hvat dinamometra i položaj ruke tijekom pokusa.
- [ ] Cijelo radno mjesto.

## 7. Prije odlaska

- [ ] Zapisani su ispitanik (oznaka), ruka, položaj elektroda i položaj ruke tijekom pokusa.
- [ ] Snimke i model su poslani na GitHub.

  ```bash
  git add grip_data
  git commit -m "Snimke P02"
  git push
  ```

- [ ] Mapa `grip_eval/` s bag snimkom kopirana je ručno. Git je namjerno preskače, kao i zapisnike u `.lab-run/`, koje treba ponijeti ako nešto nije radilo.
- [ ] Video s mobitela i snimka ekrana iz `~/Videos/Screencasts` kopirani su ručno. Ne idu u Git jer su preveliki. Fotografije idu u `dokumenti/lab-DATUM/`.
