# Rozszerzenie zbioru (grudzień 2026)

- **Co:** dobór nowych obrazów ISIC do 550 na klasę (SCC: 536 – więcej obrazów spełniających kryteria
  nie było) i przeliczenie projektu.
- **Dlaczego:** na lab 1 było po 450 obrazów na klasę, a prowadzący prosił o 500–600.
- **Jak:** te same kryteria i skrypty co w lab 1–6, uruchamiane w kopiach projektów. Stare obrazy i kadry zostają bez zmian;
  nowe obrazy przechodzą kadrowanie (lab 2) i MaZdę (lab 3), a lab 4–6 liczymy od nowa na całym zbiorze.

## Wyniki

- Obrazy: 550 na klasę, SCC 536 – razem 2736 (`lab1_zbior_obrazow/A_rozszerzony.csv`);
  czerniaki in situ: 30%.
- Kadry: 2417 (418 nowych); `data_full.csv`: 2417 wierszy, stare 1999 wierszy identyczne.
- Lab 4: podział 1691 / 726; 271 → 22 cechy; rankingi 6 metod.
- Lab 5: 36 serii, 240 660 trenowań, 8,6 h.
- Lab 6: wybrany 17_SBS_MLP (sieć neuronowa MLP, 10 neuronów, 17 cech) – walidacja 0,45, pozostałe metody 0,44.
  Test (726 obrazów, raz): dokładność 0,43 (95% przedział ufności: 39,6–46,7%);
  makro: precyzja 0,43, czułość 0,42, F1 0,42.
- Dokładne przeliczenie walidacji (3 miejsca): 17_SBS_MLP 0,445 ± 0,026,
  pozostałe 0,435–0,438 (`lab6_walidacja_ewaluacja/wyniki/cv_dokladnie.csv`).
