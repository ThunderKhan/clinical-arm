# Technical report

Run from this directory with TeX Live including KOMA-Script, Latin Modern, microtype, tcolorbox and TikZ.

```sh
pdflatex -halt-on-error main.tex
pdflatex -halt-on-error main.tex
```

Copy main.pdf to ../docs/Clinical-ARM-Technical-Report.pdf. Check the four pages visually and reconcile results with ../docs/RESULTS.md before updating.

The style file comes from [TRACE](https://github.com/ThunderKhan/trace/tree/main/latex). Its original license notice is retained. The report uses the Meridian logo from web/public/clinical-arm-mark.svg. The vector copy mark.pdf is included for pdfLaTeX. To regenerate it from the repository root, run `cairosvg web/public/clinical-arm-mark.svg -o latex/mark.pdf`. The architecture diagram and data figures are native TikZ.
