# Code Walkthrough v2 — Daytona HackSprint Starter (Read on the Commute ☕)

This walks through every part of the starter repo in plain English. No prior
knowledge assumed. Read top to bottom — it follows the same order as the code.
At the end: a glossary, a 5-question self-test, and an FAQ.

**The one-sentence summary of the whole app:**
> You type a task in English → Kimi (an AI) writes Python code for it →
> Daytona runs that code in a safe throwaway cloud computer → if it crashes,
> Kimi reads the error and fixes it → repeat until it works.

**What changed in v2 (if you read v1):** the agent now builds ONE sandbox per
task and reuses it across retries (faster, fewer credits), installs libraries
once with a timeout, times each attempt, picks the longest code block from
Kimi's reply, and `main.py` accepts a task straight from the terminal.

---

## Part 0 — The supporting files (quick ones first)

### `requirements.txt`
```
openai>=1.0.0
daytona
python-dotenv
```
A shopping list of libraries. `pip install -r requirements.txt` downloads:

- **openai** — the library for talking to AI models. Surprise: we use it to
  talk to *Kimi*, not OpenAI. Kimi copied OpenAI's "language", so the same
  library works — we just give it a different address.
- **daytona** — the official library for creating and controlling sandboxes.
- **python-dotenv** — a tiny helper that reads your `.env` file (where your
  secret keys live) and makes them available to the program.

### `.env.example`
```
DAYTONA_API_KEY=your_daytona_key_here
KIMI_API_KEY=your_kimi_key_here
NOSANA_ENDPOINT=
```
API keys are like passwords for services. You never write passwords directly
inside code (anyone who sees the code sees your password). Instead they live
in a separate file called `.env` that stays on your machine only.

This file is just a *template* — copy it to `.env` and paste real keys in.
`NOSANA_ENDPOINT` stays empty until hackathon day, because you only get that
URL after deploying a model on Nosana's website.

---

## Part 1 — `agent.py`, the brain of the whole app

Five sections: **imports & setup**, **the Brain (Kimi)**, **the Hands
(Daytona)**, **the Muscle (Nosana)**, and **the Loop** that ties them together.

### Section 1: Imports and setup

```python
import os
import re
import time
from dotenv import load_dotenv
from openai import OpenAI
from daytona import Daytona
```
Line by line:
- `import os` — lets Python read "environment variables" (that's where your
  keys end up after loading `.env`). Think of it as reading the sticky notes
  on your computer.
- `import re` — "regular expressions", a mini-language for finding patterns in
  text. Used for one job: cutting the code out of Kimi's chatty reply.
- `import time` — *(new in v2)* a clock, so we can measure how long each
  attempt takes. "It fixed itself in 9 seconds" is a great demo line.
- `from dotenv import load_dotenv` — imports the function that reads `.env`.
- `from openai import OpenAI` — imports the client we'll use to talk to Kimi.
- `from daytona import Daytona` — imports the client for making sandboxes.

```python
load_dotenv()
```
Opens your `.env` file and loads every key inside it into the program's
environment. Without this line, the program wouldn't know your passwords and
every API call would fail with "unauthorized".

### Section 2: The BRAIN — Kimi

```python
kimi = OpenAI(
    api_key=os.environ["KIMI_API_KEY"],
    base_url="https://api.moonshot.ai/v1",
)
```
Creates our connection to Kimi. Two things to notice:

- `os.environ["KIMI_API_KEY"]` — fetches the key that `load_dotenv()` loaded.
  Square brackets mean "this MUST exist" — if you forgot the key, the program
  crashes right here with a clear error. That's *good*: fail fast at startup,
  not mysteriously later.
- `base_url=...` — the trick. The OpenAI library normally talks to OpenAI's
  servers. This line says "actually, send everything to Moonshot's address."
  Because Kimi speaks the same protocol, everything else just works.

```python
def ask_kimi(messages):
    response = kimi.chat.completions.create(
        model="kimi-k2.6",
        messages=messages,
    )
    return response.choices[0].message.content
```
A small helper so the rest of the code can just say "ask Kimi this".

- `messages` is the conversation so far, as a list. Each message is a little
  dictionary like `{"role": "user", "content": "do X"}`. Roles matter:
  - `"system"` = standing instructions ("you are a coding agent…")
  - `"user"` = things we say to it
  - `"assistant"` = things it said back (we save these so it remembers)
- `kimi.chat.completions.create(...)` — the actual internet call.
- `model="kimi-k2.6"` — which brain to use. Swap in `"kimi-k2.7-code"`
  (their coding specialist) by changing this one string.
- `return response.choices[0].message.content` — the reply comes back wrapped
  in packaging; this line unwraps it down to the plain text.

### Section 3: The HANDS — Daytona *(restructured in v2)*

```python
daytona = Daytona()
```
Creates the Daytona client. No key in the parentheses? On purpose — the
library automatically looks for `DAYTONA_API_KEY` in the environment, which
`load_dotenv()` already set up.

v2 splits the sandbox work into three tiny functions instead of one big one.
Why? Because in v1 we built a **new** sandbox for every retry. That meant a
3-attempt fix = 3 computers created, 3 rounds of installs. Now we build ONE
computer, reuse it for all attempts, and delete it at the end. Faster and
cheaper.

```python
def prepare_sandbox(packages=None):
    sandbox = daytona.create()
    if packages:
        sandbox.process.exec(
            "pip install " + " ".join(packages),
            timeout=120,
        )
    return sandbox
```
- `daytona.create()` — **the most important line in the file.** Asks Daytona's
  cloud for a brand-new, empty, isolated computer — its own filesystem, memory,
  everything — walled off from your laptop. Ready in a fraction of a second.
  This is why you can run AI-written code without fear: worst case, the code
  trashes a computer that gets thrown away minutes later.
- `if packages:` — only install libraries if a list was given.
- `" ".join(packages)` — turns `["pandas", "requests"]` into `"pandas requests"`.
- `sandbox.process.exec(..., timeout=120)` — types a terminal command *inside
  the sandbox*. The `timeout=120` *(new in v2)* means: if the install takes
  more than 2 minutes, abort with an error instead of hanging forever. At a
  hackathon, a silent hang is the deadliest bug — you lose 20 minutes staring
  at nothing. A loud failure you can react to.

```python
def run_code(sandbox, code):
    result = sandbox.process.code_run(code)
    success = (result.exit_code == 0)
    return success, result.result
```
- Takes an *existing* sandbox plus Kimi's code, and executes it there.
- **Exit code**: every program that finishes reports a number. `0` is the
  universal computer signal for "no problems". Anything else = it crashed.
  So `success` becomes `True` or `False` — that single number is how our
  program *knows* whether the AI's code worked, without a human reading it.
- `result.result` — the text the code printed. ⚠️ Daytona quirk: the output
  is on `.result`, **not** `.stdout`. Classic time-waster; now you know.

```python
def destroy_sandbox(sandbox):
    try:
        sandbox.delete()
    except Exception:
        daytona.remove(sandbox)
```
Throws the computer away. Different versions of the Daytona library name this
differently (`delete` vs `remove`), so if the first name doesn't exist we try
the other. Belt and braces.

### Section 4: The MUSCLE — Nosana (a stub for now)

```python
def run_on_nosana(prompt):
    endpoint = os.environ.get("NOSANA_ENDPOINT")
    if not endpoint:
        return "Nosana endpoint not set yet -- skipping the GPU step."
    raise NotImplementedError("Wire this up to your deployed Nosana model.")
```
- A "stub" = a placeholder that exists so the structure is ready, but isn't
  finished — because it *can't* be yet. Nosana works by you deploying a model
  on their website, which then gives you a URL. No URL, nothing to call.
- `os.environ.get(...)` — note `.get()` this time, not square brackets.
  `.get()` means "fetch it if it exists, give me `None` if not" — no crash.
  We use it because this key being missing is *expected* for now. (Compare:
  the Kimi key used square brackets because missing it is a real error.)
- On the day: deploy Whisper / image-gen / an open LLM on Nosana, paste the
  URL into `.env`, replace the `raise` line with a ~3-line web request (the
  shape is in the code comments).

### Section 5: The LOOP — where it becomes an "agent"

```python
def solve(task, packages=None, max_tries=3):
```
The main function. Give it a task in English; optionally a list of libraries
the code will need *(new in v2 — callers never touch sandbox internals)*; and
it gets up to 3 attempts.

```python
    messages = [
        {"role": "system", "content": (
            "You are a coding agent. Write a SINGLE self-contained Python "
            "script that solves the user's task and prints the answer. "
            "Reply with ONLY the code, no explanation."
            + (f" You may use these pre-installed libraries: {', '.join(packages)}."
               if packages else "")
        )},
        {"role": "user", "content": task},
    ]
```
Builds the starting conversation:
- The **system** message is Kimi's job description. Every phrase earns its
  place: "SINGLE self-contained script" (runs standalone in a fresh process),
  "prints the answer" (printing is how results get OUT of the sandbox),
  "ONLY the code" (less chatter to strip away).
- *(New in v2)* if you passed packages, we **tell Kimi which libraries are
  pre-installed**. Otherwise it might write code using a library that isn't
  there and waste an attempt discovering that. Small line, real win.
- The **user** message is your actual task.
- Crucially, this list *grows* as attempts fail — that's the agent's memory.

```python
    print("Preparing sandbox...")
    sandbox = prepare_sandbox(packages)
```
Build the one shared computer, install everything once, up front.

```python
    output = ""
    try:
        for attempt in range(1, max_tries + 1):
            print(f"\n--- Attempt {attempt} ---")
            started = time.time()
```
- `output = ""` — holds the latest result, so we can return whatever we got
  even if all attempts fail.
- The `for` loop counts 1, 2, 3. (Python's `range(1, 4)` stops *before* 4 —
  a famous quirk.)
- `started = time.time()` *(new in v2)* — note the clock time now, so we can
  report how long the attempt took.
- The `try:` here guarantees the `finally:` at the very bottom runs no matter
  what — that's where the sandbox gets deleted. Even if the program crashes
  mid-loop, no leaked sandbox, no wasted credits.

```python
            reply = ask_kimi(messages)
            code = extract_code(reply)
            print("Kimi wrote this code:\n", code)
```
1. Send the whole conversation to Kimi, get its reply.
2. Cut the pure code out of the reply (explained below).
3. Show it on screen so you can watch what the AI is attempting.

```python
            success, output = run_code(sandbox, code)
            elapsed = time.time() - started
            print(f"Sandbox output ({elapsed:.1f}s):\n", output)
```
Hand the code to the Hands, get back the True/False verdict and the printed
text (or error). `elapsed:.1f` formats the seconds to 1 decimal — so your
terminal (and your demo audience) sees `Sandbox output (2.3s):`.

```python
            if success:
                print(f"\n[OK] It worked on attempt {attempt}!")
                return output
```
Exit code was 0 → done. `return` ends the function immediately… but Python
still runs the `finally:` block on the way out, so cleanup is never skipped.
(Yes, `finally` even outruns `return`. That's its whole job.)

```python
            messages.append({"role": "assistant", "content": reply})
            messages.append({
                "role": "user",
                "content": (f"That code failed with this error:\n{output}\n"
                            "Please fix it and reply with only the corrected code."),
            })
```
**The self-correction magic — just two lines.** If we get here, the code
failed. We grow the conversation:
1. Add Kimi's own failed attempt (role "assistant") so it remembers exactly
   what it tried.
2. Add a new user message containing the *actual error text* and "fix it".

Next loop, `ask_kimi(messages)` sends this longer conversation — Kimi sees
its broken code *and* the error, and writes a repaired version. AIs are
genuinely good at fixing code when shown the real error message. This tiny
pattern is what turns "a script that calls an AI" into "an agent".

```python
        print(f"\n[X] Gave up after {max_tries} tries.")
        return output
    finally:
        destroy_sandbox(sandbox)
```
- The "gave up" lines only run if all 3 attempts failed.
- `finally: destroy_sandbox(sandbox)` — runs on **every** exit path: success,
  failure, or crash. The throwaway computer always gets thrown away.

### The little helper: `extract_code` *(smarter in v2)*

```python
def extract_code(text):
    blocks = re.findall(r"```(?:python)?\s*(.*?)```", text, re.DOTALL)
    if blocks:
        return max(blocks, key=len).strip()
    return text.strip()
```
The problem: even when told "code only", models often reply like:

    Here you go!
    ```python
    print("hello")
    ```

If we ran that whole thing as Python, "Here you go!" would crash it. So:
- `re.findall(...)` hunts for **every** ``` fenced block in the reply and
  captures the middle of each. (`re.DOTALL` lets a capture span many lines.)
- `max(blocks, key=len)` *(new in v2)* — if there are several blocks (models
  sometimes add a tiny "usage example" block alongside the real script), keep
  the **longest** one — almost always the actual program. v1 kept whichever
  came first, which could grab the wrong block.
- `.strip()` — shave blank lines off the ends.
- No fences at all? Assume the entire reply is code and use it as-is.

---

## Part 2 — `main.py`, the button you press *(upgraded in v2)*

```python
import sys
from agent import solve
```
- `sys` gives access to the **command line** — the words you typed after
  `python main.py`.
- `solve` is the one function all the machinery hides behind. On hackathon
  day your teammates only ever touch `solve(task)`.

```python
DEFAULT_TASK = (
    "Here is some sales data as text: "
    "'Alice,120\nBob,340\nCara,90\nDan,275'. "
    "Each line is 'name,revenue'. Print the total revenue "
    "and the name of the top seller."
)
```
- The parentheses let one long string span several lines; Python glues the
  pieces together. `\n` means "new line" — so the data is four lines.
- Chosen deliberately: solving it needs only built-in Python (no installs),
  so your *first ever* run has the fewest possible ways to fail.
  Expected answer: total **825**, top seller **Bob**.

```python
if __name__ == "__main__":
```
A standard Python idiom meaning: "only run the code below when someone runs
this file directly (`python main.py`), not when another file imports it."

```python
    if len(sys.argv) > 1:
        task = " ".join(sys.argv[1:])
    else:
        task = DEFAULT_TASK

    solve(task)
```
*(New in v2.)* `sys.argv` is the list of words typed on the command line.
Item 0 is always the script's own name (`main.py`); anything after that is
what you typed. So:

- `python main.py` → nothing extra typed → run the default demo.
- `python main.py count the vowels in hackathon` → those words get glued
  back together into one sentence and used as the task.

Meaning: you can now throw *any* task at your agent from the terminal without
opening an editor. Great for rapid experimenting on the day.

If a task needs a library: `solve(task, packages=["pandas"])`.

---

## The mental model to keep (30-second recap)

```
            you: a task in English
             │
             ▼
      prepare_sandbox() ────── build ONE throwaway cloud PC, install libs once
             │
   ┌── ask_kimi() ──────────── the BRAIN writes Python code
   │         │
   │         ▼
   │  extract_code() ───────── scissors: cut the longest code block out
   │         │
   │         ▼
   │  run_code(sandbox, …) ─── the HANDS run it on the SHARED sandbox
   │         │
   │    exit code 0? ──yes──► done → finally: destroy_sandbox() → answer
   │         │no
   └── append error to the conversation, loop (max 3 tries)

   run_on_nosana() ─────────── the MUSCLE (GPU), wired up on the day
```

Three ideas worth remembering, because they generalize to everything you'll
build at the hackathon:

1. **Sandbox = trust boundary.** You can run *anything* an AI writes, because
   the blast radius is a disposable computer.
2. **The conversation list is the agent's memory.** Append failures + errors,
   resend the whole thing → the model self-corrects.
3. **Exit code 0 = success.** That single number is how the program *knows*
   whether the AI's code worked, without a human reading it.

---

## Glossary — the 10 jargon words, in one line each

| Word | Plain meaning |
|---|---|
| **API key** | A password that proves to a service it's really you calling. |
| **Environment variable** | A named sticky note on your computer that programs can read (where keys live). |
| **Sandbox** | A disposable, isolated computer in the cloud. Nothing inside it can touch your laptop. |
| **Exit code** | The number a program reports when it finishes. 0 = fine, anything else = crashed. |
| **stdout / output** | Whatever a program prints. Our only window into what happened in the sandbox. |
| **LLM / model** | The AI brain (Kimi here). Takes a conversation in, gives text back. |
| **System / user / assistant roles** | The three voices in an AI conversation: standing orders, you, and the AI. |
| **Stub** | A deliberately unfinished placeholder function, ready to be wired up later. |
| **Regular expression (regex)** | A pattern language for finding text-inside-text (we use it to find code fences). |
| **try / finally** | Python for "attempt this, and *no matter what happens*, always run the cleanup." |

---

## Test yourself (5 questions — answers below, no peeking)

1. Why do we run Kimi's code in a Daytona sandbox instead of on your laptop?
2. The sandbox returns `exit_code == 2`. What does the loop do next?
3. Where does the sandbox's printed output live: `result.stdout` or `result.result`?
4. What are the *two* messages appended to the conversation after a failed
   attempt, and why does that make the next attempt better?
5. Why is the default demo task written to use only built-in Python?

<details>
<summary><b>Answers</b></summary>

1. Because the code was written by an AI and is untrusted. The sandbox is an
   isolated throwaway computer — if the code misbehaves, nothing of yours is
   touched, and the whole machine is deleted afterwards.
2. Non-zero exit code = failure, so `success` is `False`. The loop appends
   Kimi's failed code + the error message to the conversation and asks Kimi
   to fix it — up to the 3-try limit.
3. `result.result`. (`.stdout` doesn't exist here — a classic gotcha.)
4. (a) Kimi's own failed reply, as role "assistant", so it remembers what it
   tried; (b) a user message containing the *actual error text* plus "fix
   it". Seeing its own code next to the real error is exactly what lets the
   model repair it.
5. So the very first end-to-end run has zero extra dependencies — nothing to
   install means the fewest possible ways for your smoke test to fail.

</details>

---

## FAQ — confusions beginners actually hit

**Q: The code Kimi writes is just… a string of text? How does text become a
running program?**
Yes — until `sandbox.process.code_run(code)` it's just text, no different
from a shopping list. The sandbox is what turns text into action: it feeds
that text to the Python interpreter *inside the sandbox*. That's also why
it's safe to carry it around — text can't do anything until something runs it.

**Q: What stops Kimi and the sandbox ping-ponging forever?**
`max_tries=3`. The `for` loop physically cannot run a 4th time. Agents always
need a budget like this — otherwise a hard task could burn credits all day.

**Q: Does the sandbox remember anything between my tasks?**
No. `solve()` builds a fresh sandbox at the start and destroys it in
`finally`. Between *attempts within one task* the sandbox IS shared (v2), so
installed packages persist across retries — that's the speed win. Between
*tasks*, everything starts clean.

**Q: What if Kimi's code runs forever (an infinite loop)?**
The install step has `timeout=120`. For the code run itself, Daytona's
`code_run` also accepts a timeout in recent SDK versions — if you hit this on
the day, add `timeout=60` to the `code_run` call the same way. Worst case,
delete the sandbox; the loop dies with the computer. (That's the sandbox
mindset: you never have to win a fight against runaway code — you just
discard the machine it lives on.)

**Q: Why does the Kimi key use `os.environ["…"]` but Nosana uses
`os.environ.get("…")`?**
Square brackets = "must exist, crash loudly if not" — right for a key the app
can't work without. `.get()` = "optional, give me None if missing" — right
for Nosana, which stays unset until hackathon day.

**Q: Could I swap Kimi for a different model later?**
Yes, in two lines: change `base_url` and `model`. Anything that speaks the
OpenAI-compatible protocol (most providers now) drops straight in. That's the
payoff of using the standard library instead of a bespoke client.

Have a good commute — you now know this codebase better than most people
know code they wrote themselves. 🚀
