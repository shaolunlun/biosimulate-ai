"""
biosimulate.py -- BioSimulate AI, built on the agent.py scaffold.

THE PITCH IN ONE SENTENCE
    Predict how a drug's effectiveness varies between populations, using
    SYNTHETIC patient cohorts only -- no real patient data, ever.

WHY THAT'S HARD TODAY
    Population-variation modelling needs patient data that is fragmented,
    privacy-locked and slow to license. So teams wait months.

THE PIPELINE (each sponsor does one job that it alone can do)
    1. Oxylabs    EYES    -- live published research for the compound
    2. Nosana     MUSCLE  -- GPU synthesises the fake patient cohorts
    3. Doubleword CRITIC  -- reviews the plan BEFORE any code runs
    4. ai&        CODER   -- writes the simulation script
    5. Daytona    HANDS   -- one sandbox PER REGION, running in parallel;
                             any crash goes back to ai& and re-runs in the
                             SAME sandbox until it goes green

    "One model checks another model's work, on someone else's GPU, inside
     disposable computers we throw away."

SAY THIS OUT LOUD IN THE DEMO
    Every patient here is synthetic -- invented by a model. No real patient
    record is read, stored or transmitted. The population parameters are
    illustrative approximations chosen for a demo, not clinical reference
    values. This is a modelling toy, not medical advice.

RUN IT
    py -u biosimulate.py
    py -u biosimulate.py --fault      <- stages the self-healing demo moment
    py -u biosimulate.py --compound codeine
"""

import argparse
import concurrent.futures
import json
import os
import re
import sys
import threading
import time

from openai import OpenAI

# Reuse the sponsor plumbing already built and verified in agent.py.
import agent
from agent import (
    ask_brain,            # ai&      -> writes the code
    prepare_sandbox,      # Daytona  -> a throwaway cloud computer
    run_code,             # Daytona  -> run code inside it
    destroy_sandbox,      # Daytona  -> bin it afterwards
    scrape_with_oxylabs,  # Oxylabs  -> live web data via residential proxy
    run_on_nosana,        # Nosana   -> open model on a rented GPU
    extract_code,
)


# --- TIME BUDGET ----------------------------------------------------------
# A demo slot is two minutes. Every network call here is capped so the whole
# run stays inside that, even when the shared sponsor APIs are crawling.
# Nothing waits indefinitely; a slow step is skipped or failed over, loudly.
BRAIN_TIMEOUT = 20      # per inference provider, before failing over
CRITIC_TIMEOUT = 15     # fail over quickly rather than spending the whole
                        # budget waiting on one congested provider
SCRAPE_TIMEOUT = 15     # Oxylabs
GPU_TIMEOUT = 20        # Nosana sample generation
MAX_TRIES = 2           # one crash + one live patch = the demo beat

# The reviewer model on Doubleword. Chosen by benchmarking every model the
# platform offers on this exact review: this one answered in ~4s with a
# substantive critique, while several larger models timed out.
CRITIC_MODEL = "deepseek-ai/DeepSeek-V4-Flash"

# Printing from several threads at once turns into confetti without a lock.
_print_lock = threading.Lock()


def console_safe(text):
    """
    Windows terminals often can't print every character a model produces
    (a stray en-dash is enough). Losing your best demo moment to an
    encoding error is not acceptable, so swap anything unprintable for '?'.
    """
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    return str(text).encode(encoding, errors="replace").decode(encoding, errors="replace")


def say(message):
    """Thread-safe print, so the parallel fan-out stays readable on stage."""
    with _print_lock:
        print(console_safe(message), flush=True)


# =========================================================================
# POPULATION PARAMETERS
# =========================================================================
# These live in code ON PURPOSE.
#
# We do NOT ask a language model to recall pharmacogenomic frequencies --
# a small model will happily invent them, and inventing science is worse
# than not doing it. (Our own critic model caught exactly this during
# development.) These are illustrative, order-of-magnitude figures for a
# demo, loosely reflecting that CYP2D6 poor/fast-metaboliser prevalence
# genuinely does differ between ancestral populations.
#
# Not clinical reference values. Swap in sourced numbers before this is
# ever more than a demo.
POPULATION_PARAMS = {
    "East Asian":       {"mean_age": 54, "mean_weight_kg": 62, "fast_metabolizer_fraction": 0.13},
    "Western European": {"mean_age": 57, "mean_weight_kg": 78, "fast_metabolizer_fraction": 0.29},
    "South Asian":      {"mean_age": 52, "mean_weight_kg": 68, "fast_metabolizer_fraction": 0.21},
    "West African":     {"mean_age": 51, "mean_weight_kg": 74, "fast_metabolizer_fraction": 0.17},
    "Japanese":         {"mean_age": 59, "mean_weight_kg": 60, "fast_metabolizer_fraction": 0.11},
    "Han Chinese":      {"mean_age": 55, "mean_weight_kg": 64, "fast_metabolizer_fraction": 0.14},
    "Southeast Asian":  {"mean_age": 51, "mean_weight_kg": 61, "fast_metabolizer_fraction": 0.15},
    "Nordic":           {"mean_age": 58, "mean_weight_kg": 81, "fast_metabolizer_fraction": 0.31},
    "Mediterranean":    {"mean_age": 56, "mean_weight_kg": 75, "fast_metabolizer_fraction": 0.26},
    "Latin American":   {"mean_age": 50, "mean_weight_kg": 72, "fast_metabolizer_fraction": 0.22},
    "Middle Eastern":   {"mean_age": 53, "mean_weight_kg": 76, "fast_metabolizer_fraction": 0.24},
    "African American": {"mean_age": 54, "mean_weight_kg": 79, "fast_metabolizer_fraction": 0.19},
}
_GENERIC = {"mean_age": 55, "mean_weight_kg": 70, "fast_metabolizer_fraction": 0.20}


def resolve_region(region):
    """
    Look up a region's parameters, ignoring capitalisation.

    If we don't have figures for it we still run -- but we say so loudly.
    Silently substituting generic numbers would make two different regions
    produce identical results, and a comparison of two identical cohorts
    looks like a working demo while being completely meaningless.
    """
    for known, params in POPULATION_PARAMS.items():
        if known.lower() == region.strip().lower():
            return known, dict(params), True

    say(f"[warn] No parameters on file for '{region}'. Using generic adult "
        f"values -- this cohort will NOT be meaningfully different from any "
        f"other unknown region. Known regions: {', '.join(POPULATION_PARAMS)}")
    return region, dict(_GENERIC), False


# =========================================================================
# STEP 1 -- THE EYES: live published research, fetched through Oxylabs
# =========================================================================
def fetch_research(compound):
    """
    Search Europe PMC -- a real, public biomedical literature registry --
    for what's actually published about how this drug behaves differently
    between populations. Fetched through Oxylabs' residential proxy, so
    the registry sees an ordinary browser rather than a datacentre.

    Returns (summary_text, hit_count).
    """
    query = f"{compound} AND CYP2D6 AND pharmacogenomics"
    url = (
        "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
        f"?query={requests_quote(query)}&format=json&pageSize=5"
    )
    say(f"[Oxylabs] searching live published research for '{compound}'...")

    try:
        raw = scrape_with_oxylabs(url, timeout=SCRAPE_TIMEOUT)
        data = json.loads(raw)
        hits = data.get("hitCount", 0)
        papers = [
            r.get("title", "").rstrip(".")
            for r in data.get("resultList", {}).get("result", [])
            if r.get("title")
        ]
        if papers:
            say(f"[Oxylabs] {hits:,} papers match; pulled the top {len(papers)}.")
            return (
                f"{hits} published papers relate {compound} to CYP2D6 "
                "pharmacogenomics. Most recent titles:\n- "
                + "\n- ".join(papers[:5]),
                hits,
            )
    except Exception as e:
        say(f"[Oxylabs] live search unavailable ({type(e).__name__}); using cached context.")

    # Graceful degrade: a demo must never die because a registry blinked.
    return (
        f"No live literature retrieved for {compound}; proceeding from "
        "general published pharmacology for this compound class.",
        0,
    )


def requests_quote(text):
    """Tiny URL-encoder so we don't need another import at the top."""
    from urllib.parse import quote
    return quote(text)


# =========================================================================
# STEP 2 -- THE MUSCLE: Nosana's GPU synthesises the fake patients
# =========================================================================
def generate_synthetic_samples(region, compound, n_samples=3):
    """
    Ask the open model on YOUR rented Nosana GPU to invent example synthetic
    patient records for this region.

    Note what this is and isn't: the GPU is doing GENERATION (inventing
    plausible fake records), not RECALL (stating medical facts). That's the
    job a model is actually good at, and it keeps invented numbers out of
    the scientific parameters.

    These sample records are shown in the demo, so the GPU's output is
    visibly on screen -- and the full cohort is synthesised from the same
    shape inside the sandbox.
    """
    say(f"[Nosana] GPU synthesising sample patients: {region}...")

    prompt = (
        "You are a test-data generator for software testing. Generate "
        f"{n_samples} FICTIONAL example patient records for a simulation. "
        "These are fake test fixtures -- not real people, not medical advice.\n"
        f"Population: {region} adults enrolled in a {compound} trial.\n"
        "Reply with ONLY a JSON array. Each object exactly:\n"
        '{"id": "SYN-001", "age": <int>, "sex": "F" or "M", '
        '"weight_kg": <number>, "metabolizer": "normal" or "fast"}'
    )

    try:
        reply = run_on_nosana(prompt, timeout=GPU_TIMEOUT)
        match = re.search(r"\[.*\]", reply, re.DOTALL)
        if match:
            samples = json.loads(match.group(0))
            good = [
                s for s in samples
                if isinstance(s, dict) and isinstance(s.get("age"), (int, float))
            ]
            if good:
                say(f"[Nosana] {region}: GPU returned {len(good)} synthetic records.")
                return good[:n_samples]
    except Exception as e:
        say(f"[Nosana] {region}: GPU call issue ({type(e).__name__}).")

    say(f"[Nosana] {region}: no usable GPU output; cohort still synthesised in-sandbox.")
    return []


def build_cohort(region, compound, n_patients, samples):
    """Assemble the cohort spec that the simulation will be run against."""
    canonical, params, known = resolve_region(region)
    params["region"] = canonical
    params["parameters_on_file"] = known
    params["compound"] = compound
    params["n_patients"] = n_patients
    params["synthetic"] = True              # the label travels with the data
    params["gpu_samples"] = samples
    return params


# =========================================================================
# STEP 3 -- THE CRITIC: Doubleword reviews the plan before we run
# =========================================================================
def review_plan(compound, cohorts, research_context):
    """
    A SECOND model, on a different platform, reads the plan before a
    single line of code runs
    and flags anything statistically unsound -- underpowered cohorts,
    implausible parameters, unsupported conclusions.

    On stage this is the "the AI checks its own homework" beat. During
    development this genuinely caught a bad cohort before it ever ran.
    """
    if "DOUBLEWORD_API_KEY" not in os.environ:
        return None

    say("[Doubleword] pre-flight review of the statistical plan...")

    # Don't ship the sample records into the review -- the plan is what's
    # under review, and it keeps the prompt small and fast.
    slim = [{k: v for k, v in c.items() if k != "gpu_samples"} for c in cohorts]

    messages = [
            {
                "role": "system",
                "content": (
                    "You are a senior biostatistician reviewing a simulation "
                    "plan BEFORE it runs. At most 3 short bullets, concrete "
                    "and specific. Flag underpowered cohorts, implausible "
                    "parameters, or conclusions the design cannot support. "
                    "All cohorts are synthetic, so do not raise patient "
                    "privacy. End with exactly one line: "
                    "'VERDICT: proceed' or 'VERDICT: proceed with caution'."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Compound: {compound}\n\n"
                    f"Live literature context:\n{research_context}\n\n"
                    f"Synthetic cohort parameters:\n{json.dumps(slim, indent=2)}\n\n"
                    "Plan: for each region synthesise the cohort with "
                    "inter-individual variation in age and weight, model "
                    "exposure as dose/weight with doubled clearance in fast "
                    "metabolisers, and report the percentage of the cohort "
                    "reaching the therapeutic threshold.\n\n"
                    "Review this plan."
                ),
            },
    ]

    # Doubleword is this step's designated sponsor, so try it first and give
    # it the whole critic budget. If it's saturated, fall back to the shared
    # failover chain rather than losing the review entirely -- every provider
    # in that chain is a real sponsor endpoint, and we report which one
    # actually answered.
    try:
        critic = OpenAI(
            api_key=os.environ["DOUBLEWORD_API_KEY"],
            base_url="https://api.doubleword.ai/v1",
            timeout=CRITIC_TIMEOUT,
            max_retries=0,        # hidden retries would triple that wait
        )
        response = critic.chat.completions.create(
            model=CRITIC_MODEL, messages=messages
        )
        return response.choices[0].message.content, "Doubleword"
    except Exception:
        say("  [failover] Doubleword busy -- routing the review elsewhere...")
        text = ask_brain(messages, timeout=BRAIN_TIMEOUT)
        # Report who ACTUALLY answered. The fallback may be our small Nosana
        # model rather than the sponsor platform; claiming otherwise would be a
        # lie a judge could catch.
        return text, (agent.last_provider or "fallback provider")


# =========================================================================
# STEP 4 -- THE CODER: ai& writes the simulation script
# =========================================================================
# A tight spec keeps the generated code deterministic -- which matters when
# you have to reproduce the run live, and when you record a fallback video.
#
# The script is written ONCE and reused for every region: the cohort is
# injected at a placeholder. Same logic everywhere is better science and
# one LLM call instead of N.
_PLACEHOLDER = "__COHORT_JSON__"

_SIM_SPEC = f"""\
Write a SINGLE self-contained Python script for a synthetic cohort
simulation. Follow these requirements EXACTLY:

1. Begin with these two lines, character for character:
import json
COHORT = json.loads(r'''{_PLACEHOLDER}''')

2. Use ONLY the Python standard library -- no numpy, no pandas, nothing that
   needs installing. Use the random module with random.seed(42) so results
   are reproducible.

3. Synthesise COHORT["n_patients"] fictional patients:
   - age    = random.gauss(COHORT["mean_age"], 8)
   - weight = random.gauss(COHORT["mean_weight_kg"], 12), floored at 35
   - a random COHORT["fast_metabolizer_fraction"] share are fast metabolisers

4. Model exposure for a fixed {{dose_mg}} mg dose:
       exposure = {{dose_mg}} / weight
   Fast metabolisers clear the drug twice as fast, so halve their exposure.

5. Efficacy = the percentage of patients whose exposure >= {{threshold}}.

6. Print EXACTLY ONE line at the end -- a JSON object, nothing after it:
{{{{"region": ..., "n_patients": ..., "predicted_efficacy_pct": <1 decimal>,
  "fast_metabolizer_pct": <1 decimal>, "mean_exposure": <3 decimals>}}}}

Reply with ONLY the code. No explanation, no commentary.
"""


# Demo insurance. On hackathon day every team hammers the same sponsor
# APIs, and a slow inference call at 4:00 PM should not be able to kill
# your demo. The last generated script is cached here; if the live call
# is slow or fails, we fall back to it and SAY SO on screen rather than
# pretending the call happened.
_CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "cached_simulation.py")


def write_simulation_code(dose_mg=40, threshold=0.55, use_cache_first=False):
    """
    Ask the coding model for the simulation script, once.

    Returns (messages, code). The code still contains the cohort
    placeholder -- each region substitutes its own data into it.
    """
    spec = _SIM_SPEC.format(dose_mg=dose_mg, threshold=threshold)
    messages = [
        {
            "role": "system",
            "content": (
                "You are a coding agent. You write correct, minimal, "
                "self-contained Python. Reply with ONLY code."
            ),
        },
        {"role": "user", "content": spec},
    ]

    if use_cache_first:
        cached = load_cached_code()
        if cached:
            say("[cache] using the previously generated simulation script "
                "(--cached: no live code generation this run).")
            return messages, cached

    say("[ai&] writing the simulation script...")
    started = time.time()
    try:
        code = extract_code(ask_brain(messages, timeout=BRAIN_TIMEOUT))
        say(f"[ai&] script written ({time.time() - started:.1f}s, "
            f"{len(code.splitlines())} lines).")
        save_cached_code(code)
        return messages, code
    except Exception as e:
        say(f"[ai&] live call failed ({type(e).__name__}).")
        cached = load_cached_code()
        if cached:
            say("[cache] falling back to the last generated script.")
            return messages, cached
        raise


def load_cached_code():
    """Read the last known-good generated script, if there is one."""
    try:
        with open(_CACHE_FILE, "r", encoding="utf-8") as f:
            code = f.read().strip()
        return code if _PLACEHOLDER in code else None
    except OSError:
        return None


def save_cached_code(code):
    """Remember this script so a slow API can never strand the demo."""
    if _PLACEHOLDER not in code:
        return          # not reusable across regions; don't cache it
    try:
        with open(_CACHE_FILE, "w", encoding="utf-8") as f:
            f.write(code)
    except OSError:
        pass


def inject_cohort(code, cohort):
    """Drop this region's cohort data into the shared script."""
    payload = {k: v for k, v in cohort.items() if k != "gpu_samples"}
    blob = json.dumps(payload)
    if _PLACEHOLDER in code:
        return code.replace(_PLACEHOLDER, blob)
    # Fallback: the model dropped the placeholder. Rewrite the COHORT line.
    return re.sub(r"^COHORT\s*=.*$", f"COHORT = json.loads(r'''{blob}''')",
                  code, count=1, flags=re.MULTILINE)


# =========================================================================
# STEP 5 -- THE HANDS: one Daytona sandbox per region, with self-healing
# =========================================================================
def start_sandboxes_early(regions):
    """
    Start building the sandboxes IMMEDIATELY, in the background.

    Building a sandbox depends on nothing else in the pipeline, so there is
    no reason to sit and wait for it at the end. We kick them off at the
    very start and collect them when the code is ready. On a 2-minute demo
    clock, this overlap is the difference between comfortable and frantic.
    """
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=max(len(regions), 1))
    # No packages to install: the simulation is standard-library only, so a
    # sandbox is ready in about a second instead of waiting on pip.
    futures = {r: pool.submit(prepare_sandbox) for r in regions}
    say(f"[Daytona] pre-building {len(regions)} sandboxes in the background...")
    return futures, pool


def discard_unused_sandboxes(sandbox_futures):
    """
    Safety net for your credits.

    If the pipeline falls over before the fan-out (say the code-writing
    call fails), these pre-built sandboxes would otherwise sit there
    running and billing. Bin any that were actually created.
    """
    for region, future in sandbox_futures.items():
        try:
            sandbox = future.result(timeout=120)
        except Exception:
            continue                     # never got built; nothing to clean
        try:
            destroy_sandbox(sandbox)
            say(f"[Daytona] {region}: unused sandbox destroyed.")
        except Exception:
            say(f"[Daytona] {region}: could not auto-destroy the sandbox -- "
                "check your Daytona dashboard.")


def simulate_region(cohort, base_code, base_messages, sandbox_future,
                    max_tries=MAX_TRIES):
    """
    Run ONE region's simulation in its OWN disposable Daytona sandbox.

    If the script crashes, the error goes straight back to the model, it
    patches it, and we re-run in the SAME sandbox. That loop is the most
    demoable thing in this project: a failure fixing itself, live.
    """
    region = cohort["region"]
    sandbox = sandbox_future.result()       # already building since startup
    say(f"[Daytona] {region}: sandbox ready.")

    messages = list(base_messages)
    code = inject_cohort(base_code, cohort)
    reply = None

    try:
        for attempt in range(1, max_tries + 1):
            started = time.time()
            success, output = run_code(sandbox, code)
            elapsed = time.time() - started

            if success:
                say(f"[Daytona] {region}: GREEN on attempt {attempt} ({elapsed:.1f}s).")
                return parse_result(output, region)

            last_line = ((output or "").strip().splitlines() or ["(no output)"])[-1]
            say(f"[Daytona] {region}: FAILED attempt {attempt} -> {last_line}")

            if attempt == max_tries:
                break

            say(f"[ai&] {region}: reading the error, patching...")
            if reply is not None:
                messages.append({"role": "assistant", "content": reply})
            messages.append({
                "role": "user",
                "content": (
                    f"This script:\n{code}\n\n"
                    f"failed with:\n{output}\n\n"
                    "The upstream cohort data contains a malformed or "
                    "non-numeric field. Make the script defensive: coerce "
                    "bad values, and where a value cannot be recovered fall "
                    "back to a PHYSIOLOGICALLY PLAUSIBLE default for an "
                    "adult patient (about 70 kg body weight, about 55 years "
                    "of age). Never default a body weight or age to zero -- "
                    "a script that runs and prints a nonsense number is "
                    "worse than one that crashes. Keep every other "
                    "requirement identical, and keep printing the same "
                    "single JSON line. Reply with ONLY the corrected code."
                ),
            })
            reply = ask_brain(messages, timeout=BRAIN_TIMEOUT)
            # Re-inject the cohort. Models often hand back the script with the
            # __COHORT_JSON__ placeholder restored, and running that would fail
            # on the placeholder instead of on the real bug. inject_cohort is
            # idempotent, so this is safe either way.
            code = inject_cohort(extract_code(reply), cohort)
            say(f"[ai&] {region}: patch written, re-running in the "
                "SAME sandbox...")

        say(f"[Daytona] {region}: gave up after {max_tries} attempts.")
        return None
    finally:
        # Whatever happened, never leave a sandbox burning your credits.
        destroy_sandbox(sandbox)
        say(f"[Daytona] {region}: sandbox destroyed.")


def parse_result(output, region):
    """Pull the JSON object the script printed on its last line."""
    for candidate in reversed(re.findall(r"\{[^{}]*\}", output or "")):
        try:
            result = json.loads(candidate)
            if "predicted_efficacy_pct" in result:
                result.setdefault("region", region)
                return result
        except json.JSONDecodeError:
            continue
    say(f"[warn] {region}: could not parse a result from the sandbox output.")
    return None


# =========================================================================
# THE ORCHESTRATOR
# =========================================================================
def run_pipeline(compound, regions, inject_fault=False, n_patients=2000,
                 use_cache=False):
    if not regions:
        raise SystemExit("No regions given. Try: --regions \"East Asian,Western European\"")

    started = time.time()

    print("=" * 70)
    print(f"  BioSimulate AI  --  {compound}")
    print(f"  Regions: {', '.join(regions)}")
    print("  Every patient is SYNTHETIC. No real patient records are used.")
    print("=" * 70 + "\n")

    # Sandboxes don't depend on anything else, so start them building NOW
    # and collect them once the code is ready.
    sandbox_futures, sandbox_pool = start_sandboxes_early(regions)

    # 1 + 2. EYES and MUSCLE run at the SAME TIME -- the literature search
    # and each region's GPU generation are independent, so there's no reason
    # to queue them up one behind the other on a two-minute clock.
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(regions) + 1) as pool:
        research_future = pool.submit(fetch_research, compound)
        sample_futures = {
            r: pool.submit(generate_synthetic_samples, r, compound)
            for r in regions
        }
        research, _ = research_future.result()
        cohorts = [
            build_cohort(r, compound, n_patients, sample_futures[r].result())
            for r in regions
        ]

    for cohort in cohorts:
        if cohort["gpu_samples"]:
            print(f"\n  Nosana GPU sample patients -- {cohort['region']} (synthetic):")
            for s in cohort["gpu_samples"]:
                print(console_safe(
                    f"    {s.get('id','SYN-?'):<9} {s.get('age','?'):>3}y  "
                    f"{s.get('sex','?')}  {s.get('weight_kg','?')}kg  "
                    f"{s.get('metabolizer','?')} metaboliser"))

    # Stage the self-heal moment on demand: corrupt one upstream field, the
    # way a real data feed occasionally does. The first run crashes on it,
    # and the model repairs the script live.
    if inject_fault:
        cohorts[0]["mean_weight_kg"] = "N/A"
        print(f"\n  [demo] Injected a malformed upstream field into "
              f"{cohorts[0]['region']}: mean_weight_kg = \"N/A\"")
    print()

    # 3. CRITIC -- before a single line of code runs
    try:
        reviewed = review_plan(compound, cohorts, research)
        if reviewed:
            review, reviewer = reviewed
            print(f"\n----- pre-flight review by {reviewer} -----")
            print(console_safe(review.strip()))
            print("----- end review -----\n")
    except Exception as e:
        say(f"(pre-flight review skipped: {type(e).__name__})\n")

    # 4. CODER -- one script, written once, used by every region
    try:
        base_messages, base_code = write_simulation_code(use_cache_first=use_cache)
    except Exception:
        # Don't leave the pre-built sandboxes running on your credits.
        say("[Daytona] no code to run -- cleaning up the pre-built sandboxes.")
        discard_unused_sandboxes(sandbox_futures)
        sandbox_pool.shutdown(wait=False)
        raise
    print()

    # 5. HANDS -- fan out, one sandbox per region, all at once
    say(f"[Daytona] fanning out across {len(cohorts)} parallel sandboxes...\n")
    results = []
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(cohorts)) as pool:
            futures = {
                pool.submit(simulate_region, c, base_code, base_messages,
                            sandbox_futures[c["region"]]): c
                for c in cohorts
            }
            for future in concurrent.futures.as_completed(futures):
                cohort = futures[future]
                try:
                    result = future.result()
                    if result:
                        results.append(result)
                except Exception as e:
                    say(f"[error] {cohort['region']}: {type(e).__name__}: {e}")
    finally:
        sandbox_pool.shutdown(wait=False)

    print()
    show_comparison(results, compound, time.time() - started)
    return results


def show_comparison(results, compound, elapsed):
    """The money shot: the synthetic cohorts, side by side."""
    print("=" * 70)
    print(f"  PREDICTED EFFICACY  --  {compound}  (synthetic cohorts)")
    print("=" * 70)

    if not results:
        print("  No regions completed successfully.")
        print("=" * 70)
        return

    # Stable ordering, so the on-stage output is identical every run.
    results.sort(key=lambda r: r["region"])

    print(f"  {'Region':<20}{'Efficacy':>11}{'Fast metab.':>14}{'Cohort':>11}")
    print("  " + "-" * 54)
    for r in results:
        print(f"  {r['region']:<20}"
              f"{r['predicted_efficacy_pct']:>10.1f}%"
              f"{r.get('fast_metabolizer_pct', 0):>13.1f}%"
              f"{r.get('n_patients', 0):>11,}")

    if len(results) >= 2:
        gap = abs(results[0]["predicted_efficacy_pct"]
                  - results[-1]["predicted_efficacy_pct"])
        print("  " + "-" * 54)
        print(f"  Predicted efficacy gap between populations: {gap:.1f} points")

    print(f"\n  {len(results)} parallel Daytona sandboxes, {elapsed:.1f}s end to end.")
    print("  Synthetic cohorts only. Illustrative parameters, not clinical")
    print("  reference values -- a modelling demo, not medical advice.")
    print("=" * 70)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="BioSimulate AI")
    parser.add_argument("--compound", default="tamoxifen",
                        help="drug/compound to model (default: tamoxifen)")
    parser.add_argument("--regions", default="East Asian,Western European",
                        help="comma-separated regions")
    parser.add_argument("--fault", action="store_true",
                        help="stage the self-healing demo moment")
    parser.add_argument("--patients", type=int, default=2000,
                        help="synthetic patients per cohort")
    parser.add_argument("--cached", action="store_true",
                        help="skip live code generation, reuse the last "
                             "generated script (fast, for rehearsals)")
    parser.add_argument("--timeout", type=int, default=BRAIN_TIMEOUT,
                        help="seconds to wait on each inference provider "
                             "before failing over (default: 20)")
    parser.add_argument("--list-regions", action="store_true",
                        help="show every region with parameters on file")
    args = parser.parse_args()

    if args.list_regions:
        print("Regions with population parameters on file:\n")
        for name, p in POPULATION_PARAMS.items():
            print(f"  {name:<18} age {p['mean_age']}, "
                  f"{p['mean_weight_kg']}kg, "
                  f"{p['fast_metabolizer_fraction']:.0%} fast metabolisers")
        print("\nAny two of these can be compared, e.g.:")
        print('  py -u biosimulate.py --compound codeine '
              '--regions "Japanese,Nordic"')
        raise SystemExit(0)

    # Let the operator loosen the clock if the APIs are healthy on the day.
    BRAIN_TIMEOUT = args.timeout

    run_pipeline(
        compound=args.compound,
        regions=[r.strip() for r in args.regions.split(",") if r.strip()],
        inject_fault=args.fault,
        n_patients=args.patients,
        use_cache=args.cached,
    )
