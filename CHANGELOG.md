# Changelog

## 1.4.0 - 2026-12-26

- Correct the spatial null of the Monte Carlo relocation test. The new default,
  edge_fixed, holds traces that reach the map edge in place and relocates whole
  interior traces uniformly.
- The previous rule remains available as null_model="contained" for reproduction
  and now adds a warning to reports and to the QGIS summary. It rejects random
  maps far more often than its nominal level. Repeat relocation p-values obtained
  with versions 1.1.0 to 1.3.2.
- Recipes saved by earlier versions load with the previous rule and its warning.
- Preserve source features as whole traces and report overlaps and possible
  splitting at intersections.
- Report fixed and moved traces, moved length fraction and replicates with few
  effective boxes in JSON and CSV.
- Dimensions, spectra and the finite-range diagnostic are unchanged.

## 1.3.2 - 2026-12-25

- Support QGIS 3.34+ with Qt5 and QGIS 4.4+ with Qt6 in the same plugin ZIP.
- Preserve the numerical implementation of MUSA 1.3.1.

## 1.3.1 - 2026-11-28

- Improve performance with results identical within floating-point roundoff.
- Fix accidental scroll edits, signal handling, figure cleanup and navigation to missing Quality inputs.
- Provide the complete QGIS interface and associated documentation in English and Spanish.
