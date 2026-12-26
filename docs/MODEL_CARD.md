# Model card: 17_SBS_MLP

A small neural network that names one of five types of skin lesions from the texture of a dermoscopic image.
**Course project, not a medical device.** It must not be used to decide about anybody's health.

## The model

| | |
|---|---|
| Input | 17 texture features of a square grey crop, standardised with the means and variances of the training images |
| Network | 10 hidden neurons (ReLU), 5 outputs (softmax), 235 weights and biases |
| Training | scikit-learn 1.9.1, L-BFGS, `alpha = 1.0`, at most 1000 steps, seed 777, 1691 images, 5 December 2026 |
| Choice | best cross-validation among 36 series: six rankings of features times six classifiers, 2 to 22 features |
| Files | [`model_17_sbs_mlp.json`](../src/skintex/data/model_17_sbs_mlp.json), the original pickle is in `rozszerzenie/lab6_walidacja_ewaluacja/` |

Features in order: `Variance`, `Horzl_GLevNonU`, `Teta1`, `Mean`, `Teta4`, `GrSkewness`, `S(0,1)Correlat`, `Teta2`, `S(1,0)InvDfMom`,
`Kurtosis`, `Horzl_RLNonUni`, `S(1,0)SumEntrp`, `GrKurtosis`, `S(1,0)AngScMom`, `Skewness`, `S(1,0)Contrast`, `S(0,1)Contrast`.

## What it is for

Comparing methods of texture analysis and learning how to test a classifier. Good for a lecture, a baseline or an exercise in
finding shortcuts in data.

Not for diagnosis, triage or self-examination, not for phone pictures, and not for lesions outside the five classes. The network
always names one of the five, also for a picture of a table.

## Results

| Class | Test images | Precision | Recall | Recall on 487 new images |
|---|---|---|---|---|
| nevus | 179 | 0.53 | 0.51 | 0.34 |
| seborrheic keratosis | 150 | 0.41 | 0.41 | 0.02 |
| melanoma | 156 | 0.40 | 0.46 | 0.63 |
| squamous cell carcinoma | 111 | 0.40 | 0.42 | 0.48 |
| basal cell carcinoma | 130 | 0.39 | 0.33 | 0.56 |
| **accuracy** | | | **43.1%** (39.6 to 46.7%) | **40.5%** (36.2 to 44.9%) |

- These two results are from the coursework (5 and 6 December 2026). The numbers below were measured with the package in the last days
  of December 2026.
- Chance is 20%. The guess from the source and the size of the picture gives 34.6% on the same test images and 37.7% on average over 100 random splits.
- The same recipe on 100 other random splits: 41.4% on average. With other seeds on the published split: 41.4%.
  Seed 777 was a good draw, 4 of 50 seeds do at least as well.
- Malignant against benign, test set: AUC 0.72, sensitivity 71%, specificity 60%. New images: AUC 0.67, sensitivity
  91%, specificity 23%. In other words, it calls almost everything from the new images malignant.
- 54% of the melanomas in the test set get another name. 35 of 156 are called a nevus, the mistake that would hurt most.
- The probabilities are roughly calibrated on the test set, the mean gap is 0.07. On other sources nobody should trust them.

## Where it fails

**Other sources.** When the source (a hospital or a study) of the images is missing in training, the recipe gives 33.1% instead of 43.1% on the same
images. The network recognises the largest source by its texture and uses that. Details are in the [README](../README.md).

| Source left out | Images | Balanced accuracy, source in training | Balanced accuracy, source left out |
|---|---|---|---|
| MILK study team | 929 | 0.41 | 0.30 |
| Anonymous | 661 | 0.36 | 0.29 |
| Hospital Clínic de Barcelona | 394 | 0.41 | 0.34 |
| Memorial Sloan Kettering Cancer Center | 109 | 0.31 | 0.28 |
| Hospital Italiano de Buenos Aires | 64 | 0.23 | 0.22 |

**The same person on both sides.** The patient is known for 783 of the 2417 images and for one of the 487 new ones. 1305 have only a
number of the lesion, 329 have neither. Known patients and lesions were kept on one side in the stricter tests, unknown ones could not be, so
the results can be too good. In the published split at least 40 patients are on both sides.

**The test set was not new.** 596 of its 726 images had been in the November version, 231 of them in its test set. The network of December
was fitted and chosen on the 1691 training images alone.

**Darker skin.** The skin type is known for 79 of 2417 images and none of them is darker than type III. The network has not been tested on
types IV to VI, and there is no reason to expect the same results there.

**Difficult pictures.** Rulers, ink, dressings, much hair and lesions cut by the frame were removed from the data.

**Another scale.** Texture depends on the number of pixels per millimetre. A reduced picture gives other features. For the 25
examples the network gives the same answer with my features and with those of MaZda in 9 of 13 pictures close to the original
size, and in 12 of 25 overall.

## How to check it

`skintex reproduce` prints both confusion matrices. `python -m pytest tests/test_models.py` compares the JSON copy with the
published predictions, all 487 times 5 probabilities. The other numbers are in [`results.json`](../results.json), written by `skintex experiments`.
The data are described in the [data card](DATA_CARD.md).
