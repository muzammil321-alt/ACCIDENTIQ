# ACCIDENTIQ v5 SUPER — Super Training Experiments (2026-12-03)

## Setup (identical for every experiment)

- **Data:** US Accidents (2016-2023), Sobhan Moosavi, Kaggle — full dataset
  7,728,394 real rows. Training used a **1,500,000-row stratified sample**
  (Severity mix preserved: 1 = 13,075 · 2 = 1,195,005 · 3 = 252,188 · 4 = 39,732).
- **Split:** 80/20 stratified, random_state 42 → 1,200,000 train / 300,000 test.
  Every model below was scored on the SAME 300,000-row test set.
- **Features (32):** Temperature(F), Wind_Chill(F), Humidity(%), Pressure(in),
  Visibility(mi), Wind_Speed(mph), Precipitation(in), Start_Lat, Start_Lng,
  Hour, Weekday, Month, Is_Weekend, Is_Rush_Hour, Is_Night, Crossing, Junction,
  Traffic_Signal + 10 road flags (Amenity, Bump, Give_Way, No_Exit, Railway,
  Roundabout, Station, Stop, Traffic_Calming, Turning_Loop) + one-hot State,
  Weather_Condition, Sunrise_Sunset, Wind_Direction.
  No leakage features (nothing from End_Time, Distance(mi), End_Lat/Lng, Description).
- **Selection metric:** F1-macro (all four severity classes count equally —
  plain accuracy is misleading here because ~79.7% of accidents are Severity 2).
- Total training time for all 9 experiments: **58.7 minutes**.

## Results (all real, computed on the 300,000-row test set)

| # | Model | Accuracy | F1-macro | F1 Sev1 | F1 Sev2 | F1 Sev3 | F1 Sev4 | Train time |
|---|-------|----------|----------|---------|---------|---------|---------|------------|
| 1 | Logistic Regression | 0.3739 | 0.2636 | 0.0576 | 0.4904 | 0.3984 | 0.1079 | 227 s |
| 2 | Decision Tree | 0.5386 | 0.3337 | 0.0857 | 0.6712 | 0.4484 | 0.1294 | 48 s |
| 3 | Random Forest (v4 champion config) | 0.5424 | 0.3434 | 0.0980 | 0.6704 | 0.4597 | 0.1455 | 155 s |
| 4 | Gradient Boosting | 0.8099 | 0.3146 | 0.0541 | 0.8922 | 0.2905 | 0.0215 | 376 s |
| 5 | Gradient Boosting (balanced weights) | 0.5044 | 0.3393 | 0.0810 | 0.6253 | 0.4894 | 0.1616 | 1,026 s |
| 6 | XGBoost | 0.8156 | 0.3187 | 0.0165 | 0.8953 | 0.3302 | 0.0328 | 519 s |
| 7 | XGBoost (balanced weights) | 0.5007 | 0.3373 | 0.0812 | 0.6204 | 0.4824 | 0.1653 | 428 s |
| 8 | LightGBM | 0.8233 | **0.3535** | 0.0527 | 0.8986 | 0.4212 | 0.0414 | 321 s |
| 9 | **LightGBM (balanced) — SHIPPED** | 0.5293 | 0.3527 | 0.0893 | 0.6492 | 0.5041 | 0.1683 | 375 s |

## Model selection — a deliberate, documented user choice

Plain LightGBM (#8) has the highest F1-macro, but only by **0.0008**
(0.3535 vs 0.3527), and it buys that score by almost never predicting the
dangerous classes: Severity 4 F1 = 0.0414 (it found only 170 of 7,946 real
Severity-4 accidents) and Severity 1 F1 = 0.0527. Its high accuracy (0.8233)
is mostly the majority class talking.

The balanced LightGBM (#9) has essentially the same F1-macro but is far
better where it matters for a safety system:

- Severity 3 F1: **0.5041** (best of all 9 experiments) vs 0.4212
- Severity 4 F1: **0.1683** (best of all 9 experiments) vs 0.0414 — about 4× better

**The user was shown both and chose the balanced model.** It is shipped as
`models/best_model.pkl` (preprocessing pipeline + classifier in one artifact).
After packaging, the shipped artifact was re-run on the same 300,000-row test
set and reproduced the experiment confusion matrix **exactly, cell for cell**:

```
Actual\Pred   1       2       3       4
1             2,015   259     185     156
2             35,910  118,281 47,916  36,894
3             4,060   5,727   33,709  6,942
4             542     1,135   1,497   4,772
```

## Honest notes

- v5 F1 (0.3527) is **not directly comparable** to v4's 0.3872: v4 was tested
  on 79,721 rows from a 400k sample; v5 on 300,000 rows from a 1.5M sample —
  a bigger, stricter test. What genuinely improved: the test is ~4× larger,
  two strong boosting libraries joined the competition, and detection of the
  dangerous classes (Severity 3/4) is much better than any v4 model achieved.
- The plain boosters (Gradient Boosting, XGBoost, LightGBM) show the classic
  imbalance trap: accuracy 0.81-0.82 with poor minority-class F1. Balanced
  weighting trades raw accuracy for real detection of rare, dangerous classes.
- Severity 1 remains hard for every model (F1 ≤ 0.098): it is under 1% of the
  data and looks similar to Severity 2 in the available features.
