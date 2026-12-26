**English** | [Polski](README.pl.md)

![Name of the project, a skin lesion being scanned and five bars with the answer of the network](docs/assets/banner.webp)

[![CI](https://github.com/hapole0n/npz-zmiany-skorne/actions/workflows/ci.yml/badge.svg)](https://github.com/hapole0n/npz-zmiany-skorne/actions/workflows/ci.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-000080)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-008080)](pyproject.toml)
[![Data: ISIC Archive](https://img.shields.io/badge/data-ISIC_Archive-808080)](https://www.isic-archive.com/)

# Skin lesions told apart by texture

In the Scientific Team Project at Lublin University of Technology Illia Lipsha and I checked how much of a diagnosis can be
read from the texture of a dermoscopic image alone. A network with 17 texture features and 235 weights is right on
**313 of 726 test images, 43.1%** (95% interval 39.6 to 46.7%). There are five classes, so chance is 20%, and naming the
largest class every time gives 24.7%. A classifier that sees no pixel, only the source and the size of the picture, gets 34.6%.
On images from a source (a hospital or a study) that was not in training the accuracy falls to 33.1%.

**This is a course project and not a medical device.** Do not judge a mole with it, see a doctor.

The repository holds the coursework of seven labs and the package `skintex`, which came later. The package computes the
texture features without the closed program we used in class and tests the published result under stricter rules.

![Hair, four masks, the vote, the square crop, the texture map and the 17 features of two pictures](docs/assets/segmentation.webp)

*From a picture to numbers: four masks vote on the lesion, and the square around it becomes 17 features.*

## Results

![Twenty-five example pictures scanned one after another, with the answers of networks that did not see them](docs/assets/examples.webp)

*The 25 pictures of this repository, each answered by a network that did not see it in training: 12 of 25 are right. That is
only an illustration, the measurements are in the table. The outlines come from `skintex`, the answers from the MaZda features of
the published crops. Licence and source of each picture stand in the status bar.*

| Test | Accuracy | 95% interval or range |
|---|---|---|
| **Published test set, 726 images** | **43.1%** | 39.6 to 46.7% |
| 100 other random splits, mean | 41.4% | range 36.5 to 45.0% |
| All 2417 images, known patients and lesions kept on one side, every step inside the fold | 42.2% | 41.2 to 43.2% |
| The same, classifier and number of features chosen inside too | 42.7% | 41.0 to 44.4% |
| 487 new images, no known patient or lesion in common | 40.5% | 36.2 to 44.9% |
| Images from a source that was not in training | 33.1% | 31.1 to 35.1% |
| For comparison: only source and size, no pixels, test set | 34.6% | |
| The same guess on the 100 random splits, mean | 37.7% | range 33.6 to 40.9% |

Two rows are results of the coursework (October to 6 December 2026): the 43.1% on the test set and the 40.5% on the new images. The
36 series and the network come from it too, and `skintex reproduce` computes both numbers again. I measured all the other
rows later, with the package, in the last days of December 2026.

The intervals of the two rows with folds describe the mean over the folds. The folds share training images, so the real
uncertainty is larger.

![Accuracy of the same recipe in eight tests, with chance, the largest class and the guess without pixels](docs/assets/honest_tests.png)

The published number is at the upper end of the spread. The same network trained with 50 other seeds gets 41.4% on the same test images, and
4 of the 50 do at least as well. More images would help slowly: from 1015 to 1522 training images the network goes from 41.2%
to 42.1%. A random forest with 22 features ends higher, at 45.2%. The network stays the main result, because it was
chosen on the training images alone.

![Learning curves of the network and a forest, and the accuracy on random splits with and without pixels](docs/assets/learning.png)

Added up to two groups, malignant against benign, the test set gives an AUC of 0.72. The network finds 71% of the malignant
lesions and leaves 60% of the benign ones alone. Its most common mistake is a nevus called melanoma, 51 of 179.

![Confusion matrices of the test set and of the new images](docs/assets/confusion.png)

## How it works

```mermaid
flowchart LR
    A[dermoscopic image] --> B[four masks, one wins]
    B --> C[square crop, 8-bit grey]
    C --> D[271 texture features]
    D --> E[correlation filter: 22]
    E --> F[six rankings]
    F --> G[36 series of classifiers]
    G --> H[network, 17 features]
```

The 36 series are six rankings times six classifiers, each with 2 to 22 features and its own grid search. Cross-validation on
the 1691 training images chose the network. The next picture shows what more features change. The background is the answer
for a typical image at that place, and every dot is a test image in the colour of its true class.

![Decision border of networks with 2 to 22 features, accuracy, confusion matrix and ranking](docs/assets/border.gif)

Selection made the model small, not better. In folds by known patient or lesion a logistic regression on all
271 features gets 44.6%, more than the 42.2% of the recipe with 17 features.

The network loses most when I shuffle the correlation of neighbouring pixels, the local homogeneity or the variance of
brightness. The two run length features are next, and they mostly say how large the crop is.

![Loss of accuracy after shuffling each feature and its place in six rankings](docs/assets/features.png)

## The camera instead of the skin

In December the published network met 487 new images. It found 63 of 100 melanomas and **2 of 100 keratoses**. We wrote
then that a different source of images might be the reason, but we had not tested it. Now I have.

The images come from 13 sources. One of them, the MILK study team, gave 929 of 2417 images, and it is spread unevenly:
62% of the basal cell carcinomas in training come from it, but only 14% of the keratoses. Of the new images 99% come from it.

1. The source can be read from the texture. A linear model tells images of this source from the others with an AUC of 0.95.
2. The network uses it. On the 259 test images from this source it answers "keratosis" once, although 16 of them are
   keratoses. On the other 467 it gives this answer 149 times.
3. Weights that make class and source independent help a little. Over 20 networks the recall for new keratoses rises from 4%
   to 15%, and the recall for basal cell carcinomas falls from 52% to 37%. A part of it had been the source.
4. Without the source in training the recipe drops to 33.1%. The same 2157 images give 43.1% when other images
   of their source were in training.

![Share of the largest source by class, accuracy of classifiers that know only the source, recall before and after weighting](docs/assets/shortcut.png)

The texture still adds something, but less than the published split suggests. On the test set the network beats the guess
without pixels by 8.5 points: 193 images only the network gets right, 131 only the guess (exact McNemar test, p = 0.0007).
Over 100 random splits the network wins 97 times, by 3.7 points on average.

## My features against MaZda

MaZda 4.6 is a closed program for Windows, so `skintex` computes the same features in numpy. They reproduce the reference values of the IBSI
benchmark phantom, agree with scikit-image, and satisfy the identities that hold in all 2417 rows of the MaZda table. The 25
example pictures are smaller than the originals that MaZda saw. On the 13 that lost less than 40% of their size the median rank
correlation over 22 features is 0.97. Brightness features agree within a few percent. Contrast keeps
the order of the pictures (0.93 and 0.97) but only about 0.6 of the value, because the reduced picture has lost the finest
detail. The gradient and autoregressive features agree worst, from 0.65 to 0.85.

![Twelve features computed by skintex and by MaZda for 25 pictures](docs/assets/mazda.png)

## What went wrong and what I changed

| What was wrong | How it showed | What I did |
|---|---|---|
| The features were ranked on all training images, and only then came the cross-validation. | 44.1% that way, 40.7% with every step inside the same folds | every step is part of a pipeline |
| GrabCut starts from random numbers and nobody had set the seed, so a crop depended on the pictures processed before it. | 12 of 25 crops change over 8 seeds, the worst overlap is 0.87 | fixed seed |
| My correction of the ReliefF ranking in November was wrong too. The package divides by the class weight, the paper multiplies. | rank correlation between the two orders: 0.49 | own ReliefF |
| The correlation filter compares a feature also with features it has already thrown out, so it drops too many. | on all images it keeps 21 features instead of 27, and a forest gets 43.9% instead of 44.6% | the published way stays the default, the other is an option |
| SFS and SBS scored a nearest neighbour classifier on images it had learnt. | 59.3% on its own images, 38.1% in cross-validation | measured. A proper score did not help: 39.9% against 41.6% |
| The training of the network stops at its limit of 1000 steps, and the warning was switched off. | trained again it gets 314 right instead of 313, on a fresh installation 310, and 307 to 312 when the same images come in another order. 50 seeds give 41.4% on average, from 39.1 to 44.5 | I quote the spread. The lead of the chosen model, 0.7 points, is noise |
| At least 40 patients have images on both sides of the published split. | their 45 test images: 55.6%, the other 681: 42.3% | folds by known patient or lesion |
| ISIC lists a hospital in Barcelona under two names, and I had counted it as two sources. | 57 of its images stayed in training while it was the unseen source: 32.3% that way, 33.1% with one name | one name for it, and one for the university in Vienna |
| My first co-occurrence matrices had the two diagonals swapped, because MaZda draws the y axis upwards. | the difference between the diagonals correlated at -0.98 instead of 0.98 | fixed, with a test |

## How to run it

```bash
git clone https://github.com/hapole0n/npz-zmiany-skorne.git
cd npz-zmiany-skorne
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
skintex reproduce                                      # 313 of 726 and 197 of 487
skintex predict docs/przyklady/2_ISIC_1541665.jpg      # crop and five probabilities
python -m pytest
```

`skintex experiments` measures everything again and writes [`results.json`](results.json). It took 69 minutes on a busy machine with two
cores. `skintex experiments shortcut` runs one part. I ran eleven of the 14 parts
a second time. Only the values that use the source changed, because the two names of one hospital had been merged in between.
`python tools/make_assets.py` draws the pictures (needs `.[notebook]`).
The versions behind the numbers are in [`requirements-lock.txt`](requirements-lock.txt), a tour with output is in
[`notebooks/skintex_tour.ipynb`](notebooks/skintex_tour.ipynb).

## Structure

| Folder | Content |
|---|---|
| `src/skintex/` | `features/`, `segment.py`, `preprocess.py`, `selection.py`, `models.py`, `validate.py`, `experiments.py`, command line |
| `tests/` | 81 tests: reference values, published numbers, folds, segmentation |
| `lab1_...` to `lab7_...`, `rozszerzenie/` | the coursework in Polish: scripts, tables, reports. The December version is in `rozszerzenie/` |
| `prezentacja/` | slides of the project |
| `docs/` | [data card](docs/DATA_CARD.md), [model card](docs/MODEL_CARD.md), [log of the labs](docs/PRZEBIEG.md) (Polish), [example pictures and licences](docs/przyklady/ATRYBUCJE.md) |

## Limitations

- Texture only. Colour and shape are left out, and doctors use both.
- The skin type is known for 79 of 2417 images, all of types I to III. Nothing was tested on darker skin.
- The patient is known for 783 of 2417 images. 1305 have only a number of the lesion and 329 have neither. Of the 487 new images
  one has a patient number. The same person can therefore be on both sides, and these results can be too good.
- The split was drawn again in December. 596 of the 726 test images had been in the November version, 231 of them in its test
  set, on which we had tested the first model.
- 661 images come from "Anonymous". Any hospital can be behind that name, also one that counts as unseen.
- Images were selected for quality, and wrong crops were corrected or rejected after a visual check. `skintex predict` has no
  such step. I compared its crops with the published ones on 25 pictures: 21 overlap by at least 0.9.
- The hair step finds single hairs. Crossing hairs stay in the picture.
- I trained 18 of the 36 series again (LDA, nearest neighbours, trees), and 378 of 378 values agree to two decimals. The forests,
  SVMs and networks took almost all of the 8.6 hours in December and were not repeated.
- My features were compared with MaZda on reduced pictures, not on the original crops.

## About

Scientific Team Project (Naukowy projekt zespołowy), master's degree, Lublin University of Technology, autumn 2026.
The coursework is by Oleh Kropyva and Illia Lipsha. The package and the new measurements came later, and I alone answer for
them. The code has the [MIT licence](LICENSE). The images, also inside the
films and pictures of `docs/assets/`, are not covered by it: they belong to the hospitals and studies named in the
[list](docs/przyklady/ATRYBUCJE.md), each with its own licence (CC-0, CC-BY or CC-BY-NC).

The dates of the coursework commits (19 October to 6 December 2026) come from the dates of the files and reports, so a commit
can carry an earlier day than the one on which it was put into git. Everything added on 26 December carries the day on which it was
written.

Contact: mail@kropyva.com
