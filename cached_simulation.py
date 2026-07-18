import json
COHORT = json.loads(r'''__COHORT_JSON__''')

import random

random.seed(42)

n = int(COHORT["n_patients"])
mean_age = float(COHORT["mean_age"])
mean_weight = float(COHORT["mean_weight_kg"])
fast_fraction = float(COHORT["fast_metabolizer_fraction"])

DOSE_MG = 40.0
THRESHOLD = 0.55

n_reaching = 0
n_fast = 0
total_exposure = 0.0

for _ in range(n):
    age = random.gauss(mean_age, 8.0)
    weight = max(35.0, random.gauss(mean_weight, 12.0))

    exposure = DOSE_MG / weight
    is_fast = random.random() < fast_fraction
    if is_fast:
        exposure *= 0.5          # fast metabolisers clear the drug twice as fast
        n_fast += 1

    total_exposure += exposure
    if exposure >= THRESHOLD:
        n_reaching += 1

result = {
    "region": COHORT["region"],
    "n_patients": n,
    "predicted_efficacy_pct": round(100.0 * n_reaching / n, 1),
    "fast_metabolizer_pct": round(100.0 * n_fast / n, 1),
    "mean_exposure": round(total_exposure / n, 3),
}

print(json.dumps(result))
