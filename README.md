# BioSimulate AI

**Predict how a drug's effectiveness varies between populations — using
synthetic patient cohorts only. No real patient data, ever.**

Built for Daytona HackSprint (NUS Singapore).

---

## The problem

Before a drug candidate enters trials in a new region, teams need
population-variation modelling: how will this dose behave in a population
with different body weights, ages, and drug-metabolism genetics? That data
is fragmented, privacy-locked, and slow to license — so the modelling takes
months.

BioSimulate does it in under a minute, against cohorts that are entirely
**synthetic**, so no privacy barrier exists to begin with.

---

## What it does

```
Oxylabs ──► live published research (Europe PMC, via residential proxy)
                │
                ▼
Kimi K2.6 ──► reviews the statistical plan BEFORE any code runs
 (Doubleword)   │
                ▼
Nosana GPU ──► invents the synthetic patient cohorts
                │
                ▼
Kimi k2.7-code ──► writes the simulation script
 (ai&)          │
                ▼
Daytona ──► one disposable sandbox PER REGION, in parallel
                │   any crash goes back to Kimi, gets patched,
                │   and re-runs in the SAME sandbox
                ▼
        side-by-side efficacy comparison
```

> *"A Kimi that checks Kimi's work, running on someone else's GPU, inside
> disposable computers we throw away."*

---

## Sample output

```
  Region                 Efficacy   Fast metab.     Cohort
  ------------------------------------------------------
  East Asian                71.9%         13.2%      2,000
  Western European          23.8%         30.8%      2,000
  ------------------------------------------------------
  Predicted efficacy gap between populations: 48.1 points

  2 parallel Daytona sandboxes, 27s end to end.
```

Same drug, same dose — a 48-point difference in predicted efficacy between
two populations, driven mainly by body weight and the share of fast
metabolisers.

---

## The five sponsors, and what each one does

Every integration is **load-bearing** — delete any one and the pipeline
loses something it cannot do without.

| Sponsor | Role | Function |
|---|---|---|
| **Oxylabs** | Live literature search through a residential proxy | `scrape_with_oxylabs()` |
| **Nosana** | GPU generates the synthetic patient records | `run_on_nosana()` |
| **Doubleword** | Serves Kimi K2.6, the pre-flight critic | `review_plan()` |
| **ai&** | Serves Kimi k2.7-code, the coder | `ask_brain()` |
| **Daytona** | Parallel disposable sandboxes + self-healing | `simulate_region()` |

**On Kimi:** both models in this pipeline are Kimi models — `k2.7-code`
writes the simulation, `K2.6` critiques the plan. We reach them through
ai&'s and Doubleword's inference platforms, which is exactly what those
platforms provide.

---

## Running it

```powershell
py -m pip install -r requirements.txt

copy env.example.txt .env      # then paste your keys into .env

py -u biosimulate.py           # full live pipeline
py -u biosimulate.py --cached  # reuse the last generated script (~30s)
py -u biosimulate.py --fault   # stage the self-healing demo moment
py -u biosimulate.py --compound codeine --regions "East Asian,West African"
```

Regions available: East Asian, Western European, South Asian, West African.

`main.py` still runs the original generic agent (`solve("any task")`) that
this project was built on top of.

---

## Engineering notes

Things that turned out to matter, all learned the hard way during the build:

- **Provider failover.** Kimi is served by both ai& and Doubleword, so a
  saturated endpoint fails over automatically (`ai& → Doubleword → our own
  Nosana GPU`). This fired for real during testing when ai& stopped
  responding mid-run — the run completed anyway.
- **`max_retries=0` on every client.** The OpenAI SDK retries twice by
  default, silently turning a 20s timeout into a 60s stall.
- **Every network call is capped**, and `code_run` gets an explicit timeout
  — the SDK waits forever by default, so one AI-written infinite loop would
  otherwise hang the demo with no way out.
- **Standard-library-only simulation**, so sandboxes need no `pip install`
  and are ready in about a second.
- **Sandboxes are always destroyed** in a `finally` block, and any
  pre-built but unused sandbox is cleaned up too.
- **Scientific parameters live in code, not in the model.** We do *not* ask
  a language model to recall pharmacogenomic frequencies — a small model
  will invent them. The GPU *generates synthetic patients*; the population
  parameters are explicit, labelled constants.

---

## Honesty about the science

Every patient in this system is **synthetic** — invented by a model. No real
patient record is read, stored, or transmitted.

The population parameters are **illustrative demo approximations, not
clinical reference values**, and the pharmacokinetic model is deliberately
simple. This is a demonstration of a *pipeline*, not a clinical tool, and
nothing it outputs is medical advice.

The pre-flight critic will say so itself, unprompted — it flags that our
toy model oversimplifies tamoxifen pharmacology. We left that visible on
purpose.
