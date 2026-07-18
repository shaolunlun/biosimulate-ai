import json
COHORT = json.loads(r'''__COHORT_JSON__''')

import random
random.seed(42)

n = COHORT["n_patients"]
mean_age = COHORT["mean_age"]
mean_weight = COHORT["mean_weight_kg"]
fm_frac = COHORT["fast_metabolizer_fraction"]

ages = []
weights = []
fast_metab = []
exposures = []

for _ in range(n):
    age = random.gauss(mean_age, 8)
    weight = random.gauss(mean_weight, 12)
    if weight < 35:
        weight = 35
    is_fast = random.random() < fm_frac
    exposure = 40.0 / weight
    if is_fast:
        exposure /= 2.0
    ages.append(age)
    weights.append(weight)
    fast_metab.append(is_fast)
    exposures.append(exposure)

n_fast = sum(fast_metab)
responders = sum(1 for e in exposures if e >= 0.55)
pred_efficacy = responders / n * 100
fast_pct = n_fast / n * 100
mean_exp = sum(exposures) / n

result = {
    "region": COHORT["region"],
    "n_patients": n,
    "predicted_efficacy_pct": round(pred_efficacy, 1),
    "fast_metabolizer_pct": round(fast_pct, 1),
    "mean_exposure": round(mean_exp, 3)
}

print(json.dumps(result))