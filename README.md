# BioSimulate AI

**Predict how a drug's effectiveness varies between populations — using
synthetic patient cohorts only. No real patient data, ever.**

Built for Daytona HackSprint (NUS Singapore).

**Team:** Built by a team of two at Daytona HackSprint 2026. We came up with the idea together and debugged the pipeline together, using Claude as a coding assistant.

---

## The problem

Before a drug candidate enters trials in a new region, teams need
population-variation modelling: how will this dose behave in a population
with different body weights, ages, and drug-metabolism genetics? That data
is fragmented, privacy-locked, and slow to license — so the modelling takes
months.

BioSimulate does it in **under 40 seconds**, against cohorts that are
entirely **synthetic**, so no privacy barrier exists to begin with.

---

## The pipeline

```
Oxylabs ──► live published research (Europe PMC, via residential proxy)
                │
                ▼
Doubleword ──► reviews the statistical plan BEFORE any code runs
                │
                ▼
Nosana GPU ──► invents the synthetic patient cohorts
                │
                ▼
ai& ──────────► writes the simulation script
                │
                ▼
Daytona ──────► one disposable sandbox PER REGION, in parallel
                │   any crash goes back to ai&, gets patched,
                │   and re-runs in the SAME sandbox
                ▼
        side-by-side efficacy comparison
```

Every integration is **load-bearing** — delete any one and the pipeline
loses something it cannot do without.

| Sponsor | Role | Model / method | Function |
|---|---|---|---|
| **Oxylabs** | Live literature search via residential proxy | Europe PMC | `scrape_with_oxylabs()` |
| **Nosana** | GPU generates the synthetic patient records | `gemma4:e2b` on a rented GPU | `run_on_nosana()` |
| **Doubleword** | Pre-flight critic — reviews the plan before execution | `DeepSeek-V4-Flash` | `review_plan()` |
| **ai&** | Writes the simulation, and patches it when it breaks | `deepseek-v4-flash` | `ask_brain()` |
| **Daytona** | Parallel disposable sandboxes + self-healing loop | — | `simulate_region()` |

---

## Sample output

```
  Region                 Efficacy   Fast metab.     Cohort
  ------------------------------------------------------
  East Asian                71.9%         13.2%      2,000
  Western European          23.8%         30.8%      2,000
  ------------------------------------------------------
  Predicted efficacy gap between populations: 48.1 points

  2 parallel Daytona sandboxes, 37s end to end.
```

Same drug, same dose — a 48-point difference in predicted efficacy between
two populations, driven mainly by body weight and the share of fast
metabolisers.

---

## Running it

```powershell
py -m pip install -r requirements.txt

copy env.example.txt .env      # then paste your keys into .env

py -u biosimulate.py           # full live pipeline (~37s)
py -u biosimulate.py --fault    # stage the self-healing moment (~35s)
py -u biosimulate.py --cached   # reuse the last generated script
py -u biosimulate.py --compound codeine --regions "East Asian,West African"
```

Regions available (12): East Asian, Western European, South Asian, West African,
Japanese, Han Chinese, Southeast Asian, Nordic, Mediterranean, Latin American,
Middle Eastern, African American.

`main.py` runs the original generic agent (`solve("any task")`) that this
project was built on top of.

---

## Engineering notes

Things that turned out to matter, all learned the hard way during the build:

- **Model choice was measured, not guessed.** We benchmarked every model
  each platform offers against this exact task. `deepseek-v4-flash` writes
  correct code in ~4s; several larger models timed out entirely at 45s.
  Swapping to it cut code generation from 400s to 4s. Fast and correct
  beats big and stalled.
- **`max_retries=0` on every client.** The OpenAI SDK retries twice by
  default, silently turning a 20s timeout into a 60s stall.
- **Explicit timeout on `code_run`.** The Daytona SDK waits *forever* by
  default, so a single AI-written infinite loop would hang the demo with no
  recovery. A timeout turns that into an ordinary error the agent can fix.
- **Provider failover.** Both ai& and Doubleword serve inference, so a
  saturated endpoint fails over automatically, with our own Nosana GPU as a
  last resort. This fired for real during testing. The output always
  reports *which provider actually answered* — never a label that implies
  one platform did work another did.
- **Standard-library-only simulation**, so sandboxes need no `pip install`
  and are ready in about a second.
- **Sandboxes are always destroyed** in a `finally` block, and pre-built
  but unused ones get cleaned up too.
- **Scientific parameters live in code, not in the model.** We do *not* ask
  a language model to recall pharmacogenomic frequencies — a small model
  will invent them, and it did during development. The GPU *generates
  synthetic patients*; the population parameters are explicit, labelled
  constants.

---

## Honesty about the science

Every patient in this system is **synthetic** — invented by a model. No real
patient record is read, stored, or transmitted.

The population parameters are **illustrative demo approximations, not
clinical reference values**, and the pharmacokinetic model is deliberately
simple. This is a demonstration of a *pipeline*, not a clinical tool, and
nothing it outputs is medical advice.

The pre-flight critic says so itself, unprompted — it flags that our toy
model oversimplifies tamoxifen pharmacology. We left that visible on
purpose.
