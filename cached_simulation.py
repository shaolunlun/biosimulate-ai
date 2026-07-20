import json
COHORT = json.loads(r'''__COHORT_JSON__''')
import random
random.seed(42)

n = COHORT["n_patients"]
mean_age = COHORT["mean_age"]
mean_weight = COHORT["mean_weight_kg"]
fast_frac = COHORT["fast_metabolizer_fraction"]

ages = []
weights = []
fast = []
exposures = []
for _ in range(n):
    age = random.gauss(mean_age, 8)
    weight = max(35, random.gauss(mean_weight, 12))
    is_fast = random.random() < fast_frac
    exposure = 40 / weight
    if is_fast:
        exposure /= 2
    ages.append(age)
    weights.append(weight)
    fast.append(is_fast)
    exposures.append(exposure)

fast_count = sum(fast)
efficacious = sum(1 for e in exposures if e >= 0.55)
predicted_efficacy_pct = round(efficacious / n * 100, 1)
fast_metabolizer_pct = round(fast_count / n * 100, 1)
mean_exposure = round(sum(exposures) / n, 3)

result = {
    "region": COHORT["region"],
    "n_patients": n,
    "predicted_efficacy_pct": predicted_efficacy_pct,
    "fast_metabolizer_pct": fast_metabolizer_pct,
    "mean_exposure": mean_exposure
}
print(json.dumps(result))