import json
COHORT = json.loads(r'''__COHORT_JSON__''')

import random
random.seed(42)

n = COHORT["n_patients"]
mean_age = COHORT["mean_age"]
mean_weight = COHORT["mean_weight_kg"]
fast_frac = COHORT["fast_metabolizer_fraction"]

exposures = []
fast_count = 0

for _ in range(n):
    age = random.gauss(mean_age, 8)
    weight = max(35, random.gauss(mean_weight, 12))
    is_fast = random.random() < fast_frac
    if is_fast:
        fast_count += 1
    exposure = 40.0 / weight
    if is_fast:
        exposure /= 2
    exposures.append(exposure)

predicted_efficacy = sum(1 for e in exposures if e >= 0.55) / n * 100
fast_pct = fast_count / n * 100
mean_exposure = sum(exposures) / n

print(json.dumps({
    "region": COHORT["region"],
    "n_patients": n,
    "predicted_efficacy_pct": round(predicted_efficacy, 1),
    "fast_metabolizer_pct": round(fast_pct, 1),
    "mean_exposure": round(mean_exposure, 3)
}))