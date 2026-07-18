"""
agent.py -- the core self-correcting AI agent for Daytona HackSprint. (v2)

The whole idea in one sentence:
    An LLM writes Python code  ->  Daytona runs it safely  ->  if it breaks,
    the LLM reads the error and fixes it  ->  run again, until it works.

Five sponsor tools, five jobs:
    - ai&        = the BRAIN  (writes and fixes the code)
    - Daytona    = the HANDS  (runs the code in a safe, throwaway computer)
    - Oxylabs    = the EYES   (fetches live web pages via residential proxies)
    - Nosana     = the MUSCLE (an open model on a GPU you rented)
    - Doubleword = the VOICE  (explains the final solution in plain English)

v2 improvements over v1:
    - ONE sandbox per task, reused across retry attempts (faster + cheaper)
    - packages installed once, with a timeout so a hung install can't stall you
    - solve() takes a `packages` argument, so callers never touch internals
    - extract_code() picks the longest code block if Kimi returns several
    - each attempt is timed (nice stat to say out loud in a live demo)
"""

import os
import re
import time
import requests
from dotenv import load_dotenv
from openai import OpenAI
from daytona import Daytona

# Load the API keys from your .env file into the program.
load_dotenv()


# --- The BRAIN: ai& --------------------------------------------------------
# ai& speaks the same protocol as OpenAI, so we use the OpenAI library and
# just point it at ai&'s address. It hosts Kimi's coding specialist model.
if "AIAND_API_KEY" not in os.environ:
    raise SystemExit(
        "Missing AIAND_API_KEY -- open your .env file and add a line like:\n"
        "    AIAND_API_KEY=your-key-here"
    )

# Kimi's models are served by MORE THAN ONE of our sponsors. That's a gift:
# on hackathon day every team hammers the same endpoints, and a saturated
# provider should not be able to stop the demo. So we list the providers in
# preference order and fail over to the next one if a call is slow or errors.
#
# Same model family either way, so the agent behaves the same whichever
# answers -- we just note which one did, and say so on screen.
PROVIDERS = [
    # (label,        base_url,                      env var,              model)
    ("ai&",        "https://api.aiand.com/v1",     "AIAND_API_KEY",      "moonshotai/kimi-k2.7-code"),
    ("Doubleword", "https://api.doubleword.ai/v1", "DOUBLEWORD_API_KEY", "moonshotai/Kimi-K2.6"),
    # Direct-to-Moonshot is DELIBERATELY LEFT OUT: that account is suspended
    # for insufficient balance, so including it only burns a timeout on the
    # way to a provider that works. Put it back if you top the account up:
    # ("Moonshot", "https://api.moonshot.ai/v1", "KIMI_API_KEY", "kimi-k2.6"),
]

# Which provider actually answered last -- handy to narrate in the demo.
last_provider = None


def ask_brain(messages, timeout=20):
    """
    Send a conversation to Kimi and get its reply text back.

    Tries each provider in turn. Raises only if EVERY provider fails.

    The timeout is deliberately SHORT. On a hackathon afternoon the shared
    endpoints get saturated, and waiting two minutes on a stalled provider
    is far worse than failing over to a healthy one in twenty seconds.
    Raise it with --timeout if the APIs are responsive on the day.
    """
    global last_provider
    failures = []

    for label, base_url, env_var, model in PROVIDERS:
        if env_var not in os.environ:
            continue
        try:
            client = OpenAI(
                api_key=os.environ[env_var],
                base_url=base_url,
                timeout=timeout,
                # The SDK retries twice by DEFAULT, which silently turns a
                # 20s timeout into a 60s stall. We have our own failover, so
                # one honest attempt per provider is what we want.
                max_retries=0,
            )
            response = client.chat.completions.create(model=model, messages=messages)
            last_provider = label
            return response.choices[0].message.content
        except Exception as e:
            failures.append(f"{label} ({type(e).__name__})")
            print(f"  [failover] {label} did not answer -- trying the next provider...")

    # LAST RESORT: our own GPU on Nosana.
    #
    # This one is rented by us and nobody else, so it stays responsive even
    # when the shared sponsor APIs are saturated -- which is exactly what
    # happens on a hackathon afternoon. The model is much smaller, so treat
    # its output as "better than nothing", not as good as Kimi.
    if os.environ.get("NOSANA_ENDPOINT"):
        try:
            print("  [failover] falling back to our own Nosana GPU "
                  "(smaller model, lower quality)...")
            reply = ask_nosana_chat(messages, timeout=max(timeout, 30))
            last_provider = "Nosana GPU (fallback)"
            return reply
        except Exception as e:
            failures.append(f"Nosana ({type(e).__name__})")

    raise RuntimeError("Every inference provider failed: " + ", ".join(failures))


# --- The VOICE: Doubleword --------------------------------------------------
def explain_with_doubleword(task, code, output):
    """
    After the agent's code finally works, ask a SECOND model (hosted by
    Doubleword) to explain the solution in plain English -- a nice touch
    for the demo, and a clearly separate job for a second sponsor.

    Returns the explanation text, or None if the key isn't set up.
    """
    if "DOUBLEWORD_API_KEY" not in os.environ:
        return None

    voice = OpenAI(
        api_key=os.environ["DOUBLEWORD_API_KEY"],
        base_url="https://api.doubleword.ai/v1",
        timeout=60,      # never let a hung request eat demo time
    )
    response = voice.chat.completions.create(
        model="moonshotai/Kimi-K2.6",
        messages=[
            {
                "role": "system",
                "content": (
                    "You explain code results to a non-programmer in 2-3 "
                    "short, friendly sentences. No jargon, no code."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"The task was: {task}\n\n"
                    f"This code solved it:\n{code}\n\n"
                    f"It printed:\n{output}\n\n"
                    "Explain what was done and what the answer means."
                ),
            },
        ],
    )
    return response.choices[0].message.content


# --- The HANDS: Daytona ----------------------------------------------------
# Daytona() automatically reads DAYTONA_API_KEY from your environment.
daytona = Daytona()


def prepare_sandbox(packages=None):
    """
    Create ONE fresh, isolated sandbox and (optionally) install libraries
    into it -- once. We reuse this sandbox for every retry attempt, which
    is much faster and cheaper than building a new computer per attempt.
    """
    sandbox = daytona.create()          # a brand-new cloud computer, sub-second
    if packages:
        # Run "pip install ..." INSIDE the sandbox, with a 120s time limit
        # so a stuck download can never eat your hackathon time.
        sandbox.process.exec(
            "pip install " + " ".join(packages),
            timeout=120,
        )
    return sandbox


def run_code(sandbox, code, timeout=60):
    """
    Run one piece of Python code inside an existing sandbox.

    Returns (success, output):
        success = True if the code ran with no error (exit code 0)
        output  = whatever the code printed, or the error message

    The timeout matters more than it looks. The SDK defaults to waiting
    FOREVER, so one AI-written infinite loop would hang the whole demo with
    no way out. A timeout turns that into an ordinary error that the
    self-correcting loop can read and fix.
    """
    try:
        result = sandbox.process.code_run(code, timeout=timeout)
    except Exception as e:
        # A timeout (or any execution fault) is just another failure for the
        # agent to learn from -- hand it back like any other error.
        return False, f"{type(e).__name__}: {e}"
    success = (result.exit_code == 0)
    return success, result.result       # note: output is on .result, NOT .stdout


def destroy_sandbox(sandbox):
    """Throw the sandbox away. Handles both SDK spellings of 'delete'."""
    try:
        sandbox.delete()
    except Exception:
        daytona.remove(sandbox)


# --- The EYES: Oxylabs ------------------------------------------------------
def scrape_with_oxylabs(url, timeout=20):
    """
    Fetch a live web page through Oxylabs' residential proxy network.

    Why a proxy? Websites often block requests coming from cloud servers.
    Oxylabs routes our request through a real home internet connection in
    the US, so the website sees a normal visitor and answers normally.

    Returns the raw page text (HTML). Feed it into a task like:
        solve(f"Here is a webpage:\\n{html}\\nExtract every product price.")
    """
    user = os.environ.get("OXYLABS_USER")
    pw = os.environ.get("OXYLABS_PASS")
    if not (user and pw):
        return "Oxylabs credentials not set -- skipping the scraping step."

    proxy = f"http://customer-{user}-cc-US:{pw}@pr.oxylabs.io:7777"
    response = requests.get(
        url,
        proxies={"http": proxy, "https": proxy},
        timeout=timeout,
    )
    response.raise_for_status()      # crash loudly if the site said no
    return response.text


# --- The MUSCLE: Nosana -----------------------------------------------------
def ask_nosana_chat(messages, timeout=120):
    """
    Send a full conversation to the model on YOUR rented Nosana GPU.

    The deployment runs Ollama, which speaks the same OpenAI protocol as
    everything else -- so this is the third time we reuse the same trick:
    same library, different address.
    """
    endpoint = os.environ["NOSANA_ENDPOINT"]
    gpu = OpenAI(
        api_key="ollama",                            # Ollama ignores the key
        base_url=endpoint.rstrip("/") + "/v1",
        timeout=timeout,
        max_retries=0,       # don't let hidden retries triple the wait
    )
    # Ask the server what model it's running, so this keeps working even if
    # you redeploy with a different one.
    model = gpu.models.list().data[0].id
    response = gpu.chat.completions.create(model=model, messages=messages)
    return response.choices[0].message.content


def run_on_nosana(prompt, timeout=30):
    """Ask the Nosana GPU model a single question. Returns its reply text."""
    if not os.environ.get("NOSANA_ENDPOINT"):
        return "Nosana endpoint not set yet -- skipping the GPU step."
    return ask_nosana_chat([{"role": "user", "content": prompt}], timeout=timeout)


# --- The LOOP: put the brain and the hands together ------------------------
def solve(task, packages=None, max_tries=3):
    """
    Give the agent a plain-English task. It will write code, run it, and
    fix its own mistakes until the code works (or it runs out of tries).

    packages: optional list of libraries the code will need, e.g. ["pandas"].
              They are installed ONCE into the shared sandbox up front.
    """
    # Keep a running conversation with the brain so it remembers past attempts.
    messages = [
        {
            "role": "system",
            "content": (
                "You are a coding agent. Write a SINGLE self-contained Python "
                "script that solves the user's task and prints the answer. "
                "Reply with ONLY the code, no explanation."
                + (
                    f" You may use these pre-installed libraries: {', '.join(packages)}."
                    if packages else ""
                )
            ),
        },
        {"role": "user", "content": task},
    ]

    # Build ONE sandbox for the whole job and reuse it across attempts.
    print("Preparing sandbox...")
    sandbox = prepare_sandbox(packages)

    output = ""
    try:
        for attempt in range(1, max_tries + 1):
            print(f"\n--- Attempt {attempt} ---")
            started = time.time()

            # 1) BRAIN: ask the LLM for code.
            reply = ask_brain(messages)
            code = extract_code(reply)
            print("The brain wrote this code:\n", code)

            # 2) HANDS: run that code in the shared Daytona sandbox.
            success, output = run_code(sandbox, code)
            elapsed = time.time() - started
            print(f"Sandbox output ({elapsed:.1f}s):\n", output)

            # 3) Done? Great. Otherwise tell the brain what broke, try again.
            if success:
                print(f"\n[OK] It worked on attempt {attempt}!")
                # Bonus: let Doubleword explain the win in plain English.
                # Wrapped in try/except so a hiccup here can NEVER break
                # an already-successful demo.
                try:
                    explanation = explain_with_doubleword(task, code, output)
                    if explanation:
                        print("\nDoubleword explains:\n" + explanation)
                except Exception as e:
                    print(f"(Doubleword explanation skipped: {e})")
                return output

            messages.append({"role": "assistant", "content": reply})
            messages.append({
                "role": "user",
                "content": (
                    f"That code failed with this error:\n{output}\n"
                    "Please fix it and reply with only the corrected code."
                ),
            })

        print(f"\n[X] Gave up after {max_tries} tries.")
        return output
    finally:
        # No matter what happened above, always clean up the sandbox.
        destroy_sandbox(sandbox)


def extract_code(text):
    """
    Pull the Python code out of Kimi's reply.

    Models sometimes return several ``` blocks (e.g. a usage example plus the
    real script). We grab ALL blocks and keep the longest one -- that's almost
    always the actual program. If there are no fences, assume it's all code.
    """
    blocks = re.findall(r"```(?:python)?\s*(.*?)```", text, re.DOTALL)
    if blocks:
        return max(blocks, key=len).strip()
    return text.strip()
