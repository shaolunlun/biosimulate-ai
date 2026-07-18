# BioSimulate AI — Demo Day Guide

**One sentence:** Predict how a drug's effectiveness varies between
populations, using *synthetic* patient cohorts only — no real patient data,
ever.

---

## The five sponsors, each doing one job it alone can do

| Sponsor | Role | What it does |
|---|---|---|
| **Oxylabs** | Eyes | Live search of Europe PMC through a residential proxy |
| **Nosana** | Muscle | GPU model invents synthetic sample patients per region |
| **Doubleword** | Critic | Reviews the statistical plan **before any code runs** |
| **ai&** | Coder | Writes the simulation, and patches it when it crashes |
| **Daytona** | Hands | One disposable sandbox **per region, in parallel**; self-heals |

---

## Timing (measured)

| Run | Time |
|---|---|
| `py -u biosimulate.py` (fully live) | **~37s** |
| `py -u biosimulate.py --fault` (with self-heal) | **~35s** |
| `--cached` (skips live code generation) | ~30s |

Everything is capped so no run can exceed ~2 minutes even if every shared
API stalls. Caps are constants at the top of [biosimulate.py](biosimulate.py).

---

## 2-minute demo script

**0:00–0:20 — The pain.**
"Meet Dr. Priya, a biostatistician at a mid-size pharma company. Before her
drug candidate can enter Phase II in Japan, she needs months of
population-variation modelling — data locked behind privacy law and
scattered public registries. BioSimulate does it with synthetic cohorts, in
under a minute."

**0:20–0:40 — The trigger.**
Run `py -u biosimulate.py --fault`. "Right now **Oxylabs** is pulling live
published research on this drug straight from Europe PMC — 836 papers —
through a residential proxy."

**0:40–1:10 — The multi-thread.**
"That plan goes to **Doubleword**, which reviews the statistics *before* we
run anything — it's already flagging that our model oversimplifies the
pharmacology. Meanwhile **Nosana**'s GPU network is inventing the synthetic
patient cohorts, live." *(point at the sample patients on screen; pull up
the Nosana explorer)*

**1:10–1:40 — The Daytona climax.**
"**ai&** writes the simulation, and it fans out across **Daytona**
sandboxes — one per region, in parallel." *(the crash appears)* "Watch — the
East Asian cohort just hit a malformed data field and crashed. Because we
never run untrusted AI code on our own machine, Daytona catches it safely,
sends the error back to ai&, it patches the script, and re-runs in the
*same* sandbox. Green."

**1:40–1:55 — The reveal.**
Point at the comparison table. "Same drug, same dose — 71% predicted
efficacy in one population, 24% in another. A 48-point gap, from synthetic
data, in under a minute. Every cohort disposable and privacy-safe by design."

**1:55–2:00 — The close.**
"Months of population modelling, down to under a minute. Built on Oxylabs,
Nosana, Doubleword, ai& and Daytona."

---

## If something breaks on stage

- **A provider stalls** → the agent fails over automatically and prints
  `[failover]`. Let it; it's a feature, and you can narrate it: *"one
  provider is saturated, so we just failed over."*
- **Live code generation is slow** → add `--cached`. It still calls every
  other sponsor live, and the screen says it's using the cache. Never claim
  it generated live when it didn't.
- **The critic is skipped** → that's the time cap working. Carry on; the
  other four sponsors are unaffected.

---

## Say this clearly, every time

Every patient is **synthetic** — invented by a model. No real patient record
is read, stored, or transmitted. The population parameters are
**illustrative demo approximations, not clinical reference values**, and this
is a **modelling demo, not medical advice**.
