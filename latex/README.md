# Technical report

Run from this directory with TeX Live including KOMA-Script, Latin Modern, microtype, tcolorbox and TikZ.

```sh
pdflatex -halt-on-error main.tex
pdflatex -halt-on-error main.tex
```

Copy main.pdf to ../docs/Clinical-ARM-Technical-Report.pdf. Check the four pages visually and reconcile results with ../docs/RESULTS.md before updating.

The style file comes from [TRACE](https://github.com/ThunderKhan/trace/tree/main/latex). Its original license notice is retained. The report draws its own wordmark and figures in TikZ.
