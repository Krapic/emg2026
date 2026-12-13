# Seminar

Seminar kolegija Upravljanje mehatroničkim sustavima, pisan u LaTeXu. Izvor je [seminar.tex](seminar.tex).

## Prijevod u PDF

Treba instaliran LaTeX (MiKTeX na Windowsu, TeX Live na Ubuntuu). Iz ove mape:

```
latexmk -pdf seminar.tex
```

Bez `latexmk` isto daju dva uzastopna poziva `pdflatex seminar.tex`. Nastaje `seminar.pdf`, koji se ne sprema u Git.

## Što gdje stoji

- **Naslovnica:** naslov, autori i datum zadaju se naredbama na početku izvora (`\naslovrada`, `\autori`, `\datumrada`).
- **Oznake nacrta:** mjesta koja čekaju mjerenje ili odluku pisana su naredbama `\ceka{...}` i `\otvoreno{...}` i u PDF-u su uokvirena. Naredba `\sakrijnapomene` na početku izvora uklanja ih iz PDF-a.
- **Fotografije:** uzimaju se iz [../lab-2026-12-11/fotografije](../lab-2026-12-11/fotografije/), bez kopija u ovoj mapi.
- **Shema toka podataka:** nacrtana je u izvoru, paketom TikZ.
- **Literatura:** popis je na kraju izvora, u okruženju `thebibliography`.

Brojke u tekstu dolaze iz laboratorijskih dnevnika u [../lab-2026-12-04](../lab-2026-12-04/README.md) i [../lab-2026-12-11](../lab-2026-12-11/README.md).
