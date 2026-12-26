# Changelog

## 1.0.0 (2026-12-26)

The coursework becomes a package. The folders of the labs stay where they were.

### Added

- `skintex`: loading of the tables, preprocessing from 271 to 22 features, six rankings, the six families of classifiers,
  evaluation with intervals, segmentation, prediction for a picture and a command line.
- 271 texture features written in numpy under the names of MaZda: histogram, co-occurrence, run length, gradient,
  autoregressive model, Haar wavelet. Checked on the IBSI phantom, on scikit-image and on the MaZda tables.
- The published network as plain JSON (235 numbers), so that no pickle has to be opened.
- Stricter tests of the published result: steps inside the folds, folds by known patient or lesion, unseen source, random splits, seeds.
- A check of what can be guessed from the source and the size of a picture without looking at its pixels.
- `results.json` with every number of the README, a notebook, a data card, a model card, tests and CI.
- A film of all 25 example pictures, scanned and answered by networks that did not see them.
- English README. The Polish one is short now, the description of the labs moved to `docs/PRZEBIEG.md`.

### Fixed

- GrabCut starts from a fixed seed. Before that a crop could depend on the pictures processed earlier.
- ReliefF multiplies by the class weight as in the paper. The package used in November divides by it.
- Two names of one hospital in Barcelona and of one university in Vienna count as one source each.
- Local paths of my computer are gone from JSON files and logs.

### Removed

- Two diff files with fragments of a script given in class.

## Coursework (2026-10-19 to 2026-12-06)

- Lab 1 to 3: 2250 images from the ISIC Archive, crops, texture features from MaZda 4.6.
- Lab 4 to 6: preprocessing, six rankings, 36 series of classifiers, choice of the model, test set.
- December: 2417 crops instead of 1999, everything computed again, 487 new images, slides.
