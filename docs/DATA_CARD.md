# Data card

What the tables of this repository contain, where the images come from and what is wrong with them.
Counts come from `skintex experiments data` and are stored in [`results.json`](../results.json).

## Contents

| Table | Rows | What it holds |
|---|---|---|
| `rozszerzenie/lab3_cechy_mazda/dane/data_full.csv` | 2417 | 306 columns from MaZda 4.6 for every crop, class code in the column `F` |
| `rozszerzenie/lab2_kadrowanie/legenda_rozszerzona.csv` | 2417 | crop coordinates, source, licence, diagnosis, age, sex, site |
| `lab3_cechy_mazda/dane/data_full.csv` | 1999 | the first version of the table, before the extension in December |
| `lab7_predykcja/dane/data_full_kontrolny_P8.csv` | 487 | features of the new images, never used for training or for choosing the model |

The images are not here. There are 25 examples reduced to 512 px in [`przyklady/`](przyklady/ATRYBUCJE.md), each with its
licence. All other images can be found in the [ISIC Archive](https://www.isic-archive.com/) by their `isic_id`.

## Classes

| Code | Class | Group | Images | Training | Test | Median side of the crop |
|---|---|---|---|---|---|---|
| 0 | nevus (N) | benign | 542 | 363 | 179 | 502 px |
| 1 | seborrheic keratosis (SK) | benign | 498 | 348 | 150 | 972 px |
| 2 | melanoma (MM), 28% in situ | malignant | 532 | 376 | 156 | 480 px |
| 3 | squamous cell carcinoma (SCC) | malignant | 415 | 304 | 111 | 414 px |
| 4 | basal cell carcinoma (BCC) | malignant | 430 | 300 | 130 | 385 px |

## How the images were chosen

1. Dermoscopic images with a confirmed diagnosis, shorter side of at least 450 px. No palms, soles, nails or mucosa.
2. At most three lesions of one known patient, near duplicates removed with a perceptual hash.
3. Automatic checks: sharpness, exposure, hair, size and position of the lesion, dark frame.
4. A visual check. Rulers, ink, stickers, dressings and lesions cut by the frame were rejected.
5. Up to 550 images per class were taken (536 for SCC, there were no more). A correct crop came out for 2417 of 2736.

The diagnosis is confirmed by histopathology for 2344 images. The other 73, all of them keratoses, rest on an expert
opinion or on confocal microscopy.

## Sources

| Source | N | SK | MM | SCC | BCC | Images |
|---|---|---|---|---|---|---|
| MILK study team | 227 | 63 | 182 | 205 | 252 | 929 |
| Anonymous | 169 | 192 | 171 | 68 | 61 | 661 |
| Hospital Clínic de Barcelona (two names in ISIC, 337 and 57 images) | 77 | 113 | 82 | 63 | 59 | 394 |
| Imperial College London | 0 | 0 | 20 | 47 | 45 | 112 |
| Memorial Sloan Kettering Cancer Center | 28 | 46 | 27 | 6 | 2 | 109 |
| Hospital Italiano de Buenos Aires | 14 | 6 | 7 | 26 | 11 | 64 |
| seven smaller sources | 27 | 78 | 43 | 0 | 0 | 148 |

The Medical University of Vienna also has two names in ISIC (26 and 24 images) and counts as one of the smaller sources. "Anonymous"
can stand for any hospital, also for one that has a row of its own.

## Known problems

- **Class and source are mixed.** Keratoses are rare in the largest source and basal cell carcinomas are common there. A
  classifier that knows only the source and the size of the picture gets 34.6% of the test set right, chance is 20%.
- **Class and crop size are mixed.** Crops of keratoses are twice as wide as those of carcinomas. Two features of the
  model, `Horzl_GLevNonU` and `Horzl_RLNonUni`, grow with the size of the crop (rank correlation 0.93 and 0.79).
- **Patients.** 783 images have a patient identifier, 1305 only that of the lesion, 329 have neither. All images of the MILK
  study team belong to the 1305. In the published split 45 of 726 test images belong to 40 known patients who are also in
  the training part, and there can be more.
- **New images.** One of the 487 has a patient identifier, 486 only that of the lesion. No known patient or lesion is shared
  with the 2417. A shared person cannot be ruled out, because 482 of them come from the MILK study team, like 929 of the 2417.
- **Two versions.** The split was drawn again in December. 596 of the 726 test images had been in the November version, 365 in
  its training part and 231 in its test part.
- **Skin types.** The Fitzpatrick type is given for 79 of 2417 images: 11 of type I, 56 of type II, 12 of type III. There is
  no image known to show a type from IV to VI, and none of the 487 new images has the type given. Nothing can be said about
  darker skin.
- **Age and sex.** 1350 images of men, 896 of women, 171 unknown. Median age 45 for nevi and 70 for carcinomas.
- **Clean pictures.** Images with rulers, ink or much hair were rejected, so real clinical images are harder.

## Licences

Every image has its own licence, chosen by the hospital that shared it: 1392 of the 2417 are CC-BY-NC, 372 CC-BY and 653
CC-0. The lists with the licence and the attribution of every image:
[`A_rozszerzony.csv`](../rozszerzenie/lab1_zbior_obrazow/A_rozszerzony.csv) and
[`legenda.csv`](../lab7_predykcja/dane/legenda.csv) for the new images. Whoever downloads the images again has to keep these
terms. More than half of them do not allow commercial use.
