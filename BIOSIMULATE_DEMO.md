# BioSimulate AI — Demo Day Guide

**One sentence:** Predict how a drug's effectiveness varies between
populations, using *synthetic* patient cohorts only — no real patient data,
ever.

---

## The five sponsors, each doing one job it alone can do

| Sponsor | Role | What it does |
|---|---|---|
| **Oxylabs** | Eyes | Live search of Europe PMC (real biomedical literature) through a residential proxy |
| **Nosana** | Muscle | GPU model *invents* synthetic sample patients per region |
| **Doubleword** (Kimi K2.6) | Critic | Reviews the statistical plan **before any code runs** |
| **ai&** (Kimi k2.7-code) | Coder | Writes the simulation script, and fixes it if it crashes |
| **Daytona** | Hands | One disposable sandbox **per region, in parallel**; self-heals errors |

> "A Kimi that checks Kimi's work, running on someone else's GPU, inside
> disposable computers we throw away."

**Kimi is load-bearing** — both k2.7-code (the coder) and K2.6 (the critic)
are Kimi models. We just reach them through ai&'s and Doubleword's
inference infrastructure, which is exactly what those platforms sell. Every
sponsor named on stage is genuinely called.

---

## How to run it

```powershell
# The full live pipeline (writes code fresh with Kimi):
py -u biosimulate.py

# Rehearsal / guaranteed fallback — reuses the last script, no live code-gen:
py -u biosimulate.py --cached

# Stages the self-healing moment (needs a live code-gen provider):
py -u biosimulate.py --fault

# Change the inputs:
py -u biosimulate.py --compound codeine --regions "East Asian,West African"
```

Available regions: East Asian, Western European, South Asian, West African.

---

## Timing (measured, worst case, while the sponsor APIs were congested)

| Run | Time |
|---|---|
| `--cached` (the demo run) | **~35–45s** |
| `--cached --fault` (with the self-heal beat) | **~85–95s** |
| Fully live code generation | 8 min *under afternoon congestion* |

Everything is capped so no run can exceed ~2 minutes even if every shared
API stalls. The caps live at the top of [biosimulate.py](biosimulate.py)
(`BRAIN_TIMEOUT`, `CRITIC_TIMEOUT`, …). Three things made this fast:

- **`max_retries=0`** on every client. The OpenAI SDK retries twice by
  default, silently turning a 20s timeout into a 60s stall.
- **No `pip install`.** The simulation is standard-library only, so
  sandboxes are ready in about a second instead of waiting on numpy.
- **Everything independent runs in parallel** — sandboxes pre-build from
  the first moment, and the scrape and GPU calls overlap.

**Use `--cached` for the live demo.** It still calls Oxylabs, Nosana,
Doubleword and Daytona live — only the code-writing step is reused, and the
screen says so. Live code-gen was ~6 seconds this morning and 400 seconds in
the afternoon, so test it on the day; if it's fast, drop `--cached` and add
`--timeout 60`.

---

## Built-in demo insurance (why this won't die on stage)

1. **Provider failover chain.** Kimi is served by both ai& and Doubleword,
   so if one is slow the agent fails over automatically and prints
   `[failover]`. **This already fired in testing** — ai& stopped answering
   mid-run, Doubleword picked it up, and the run completed. The final
   fallback is your *own* Nosana GPU, which nobody else is queuing for.
   Chain: `ai& → Doubleword → Moonshot → your Nosana GPU`. Configured in
   [agent.py](agent.py) → `PROVIDERS`.
2. **Script caching.** Every script Kimi writes is saved to
   `cached_simulation.py`. `--cached` reuses it instantly, so a slow API can
   never strand a rehearsal or the live demo. The pipeline says on screen
   when it's using the cache — it never fakes a live call.
3. **Graceful degrade everywhere.** If Oxylabs, Nosana, or the critic hiccup,
   the run continues and says so, rather than crashing.
4. **Record a fallback video** of a clean `py -u biosimulate.py` run before
   3:45 PM. A recording scores as "complete"; a frozen live demo doesn't.

---

## 2-minute demo script

**0:00–0:20 — The pain.**
"Meet Dr. Priya, a biostatistician at a mid-size pharma company. Before her
drug candidate can enter Phase II in Japan, she needs months of
population-variation modelling — data locked behind privacy law and
scattered public registries. BioSimulate does it with synthetic cohorts, in
under a minute."

**0:20–0:40 — The trigger.**
Run `py -u biosimulate.py`. "Right now **Oxylabs** is pulling live published
research on this drug straight from Europe PMC — 836 papers — through a
residential proxy."

**0:40–1:10 — The multi-thread.**
"That goes to **Kimi**. K2.6 reviews the plan first and flags anything
statistically unsound — a Kimi that checks Kimi's work. Meanwhile **Nosana**'s
GPU network is inventing synthetic patient cohorts, live." *(point at the
Nosana sample patients on screen; pull up the Nosana explorer)*

**1:10–1:40 — The Daytona climax.**
"Kimi's simulation code fans out across **Daytona** sandboxes — one per
region, in parallel." *(if running `--fault`)* "Watch — the Japan cohort just
hit a malformed data field and crashed. Because we never run untrusted AI
code on our own machine, Daytona catches it, sends the error back to Kimi,
Kimi patches it, and it re-runs in the same sandbox. Green."

**1:40–1:55 — The reveal.**
Point at the comparison table. "Same drug, same dose — 71% predicted efficacy
in one population, 22% in another. A 49-point gap, from synthetic data, in
under a minute. Every cohort disposable, auditable, and privacy-safe by
design."

**1:55–2:00 — The close.**
"Months of population modelling, down to under a minute. Built on Oxylabs,
Kimi, Nosana, and Daytona."

---

## Say this clearly, every time

Every patient is **synthetic** — invented by a model. No real patient record
is ever read, stored, or transmitted. The population parameters are
**illustrative demo approximations, not clinical reference values**, and this
is a **modelling demo, not medical advice**. (Our own critic model will point
this out on stage — lean into it; it shows scientific honesty.)
