# Scoring Playbook — How to Max the Daytona HackSprint Rubric

The rubric has 4 criteria. Assume roughly equal weight, so sponsor usage is
~25% of your score — the easiest 25% to bank, because it's fully under your
control before the day even starts.

---

## 1. The four criteria, and the tactic for each

### Criterion 1: Completeness — "did they ship an MVP?"
Judges reward *one flow that visibly works end-to-end*, not breadth.

**Tactics:**
- Get the thin loop (Kimi → Daytona → result) green by ~12:15. Everything
  after that is bonus.
- Feature freeze at 3:45. The last 45 minutes belong to the demo, not code.
- Pre-record a successful run as a fallback video. A recording scores as
  "complete"; a frozen live demo scores as "unfinished".
- Cut scope by deleting *inputs*, not *steps*: support one website, one file
  type, one prompt pattern — but keep the full pipeline alive.

### Criterion 2: Innovation — "is the idea novel?"
Judges see many "chatbot with a wrapper" projects. Novelty comes from doing
what only became possible recently.

**Tactics:**
- Lead with a capability, not a category: "an agent that *fixes its own
  code*", "an agent that *deploys a live app*", "one prompt → *50 sandboxes
  working in parallel*".
- The self-correction loop already in your scaffold IS the innovation story —
  show attempt 1 failing and attempt 2 succeeding *on stage*. Failure
  becoming success live is more memorable than success alone.
- If you can afford it time-wise, a parallel fan-out moment (even 10
  sandboxes with a live counter) reads as "production-grade", which is the
  event's whole theme.

### Criterion 3: Real-life problem solving — "is there real pain?"
This is scored in the first 20 seconds of your pitch, not in your code.

**Tactics:**
- Name a specific person and their pain in one sentence: "Marketing analysts
  spend 3 hours a week copying competitor prices into spreadsheets by hand."
- Ideally, the pain is one a judge or sponsor engineer personally has.
  Developer pains (flaky scrapers, eval drudgery, deploy friction) land well
  with this crowd.
- End the demo with the "so what": time saved, errors avoided, money saved.
  One number beats three adjectives.

### Criterion 4: Sponsored product usage — "did they integrate the sponsors?"
The bankable one. Full breakdown below — but the core rule:

> **A sponsor integration scores when it's load-bearing.** If you could
> delete it and the demo still works, judges can tell.

---

## 2. Sponsor-by-sponsor integration menu

Three tiers per sponsor: 🥉 minimum (compliance), 🥈 solid (clearly
load-bearing), 🥇 impressive (what winners do). Aim for 🥈 on all three
required tools before attempting any 🥇.

### Daytona (title sponsor — weight it heaviest)
- 🥉 Run one AI-generated script in a sandbox. *(Your scaffold already does
  this.)*
- 🥈 The self-correcting loop: error → Kimi fix → re-run in the SAME sandbox.
  Say the phrase "we never run untrusted AI code on our own machine" — that's
  Daytona's own pitch, spoken back to their engineers.
- 🥇 One of:
  - **Preview URL on stage** — the agent builds a web app inside the sandbox,
    exposes the port, and you open the live URL in front of judges.
  - **Fan-out** — spin up N sandboxes in parallel (threads + `daytona.create()`
    per task) with a live "sandboxes: 1…10…25" counter on screen.
  - **Snapshots** — mention you pre-baked a snapshot with deps so sandboxes
    start instantly; judges from Daytona will notice you read their docs.

### Kimi / Moonshot
- 🥉 One chat completion. *(Scaffold does this.)*
- 🥈 Kimi as the *agent brain*: multi-turn memory, error-driven retries,
  structured JSON outputs routing between tools. Name-drop the model
  ("kimi-k2.7-code writes the fixes") in the demo.
- 🥇 Two Kimi roles in one pipeline: e.g. k2.7-code writes code while k2.6
  acts as a planner/critic that reviews results before showing the user.
  "A Kimi that checks Kimi's work" is a one-line crowd-pleaser.

### Nosana
The one most teams fake or skip — meaning it's the cheapest differentiation.
- 🥉 Deploy any template model and call it once.
- 🥈 A GPU task that *genuinely needs* a GPU and feeds the pipeline: Whisper
  transcription, image generation, an open LLM, or embeddings. The output
  must appear in your demo.
- 🥇 Show the Nosana dashboard/explorer with your job running on the
  decentralized network during the demo ("this inference is running on
  someone's GPU on the Nosana network right now").
- ⚠️ Deploy EARLY (right after lunch at the latest). Decentralized GPU
  scheduling can take time to spin up — don't discover that at 4:00 PM.

### Oxylabs (bonus — not required, but on the rubric's spirit)
- 🥈 Use the Web Scraper API as the *front* of your pipeline: live data in →
  Kimi analyzes → Daytona executes. This literally enacts the event blurb
  ("real AI applications need to scrape live data").
- Your scaffold now has a `scrape_with_oxylabs()` stub ready to wire up.
- Only add this after the three required tools are 🥈 — a fourth sponsor at
  the cost of a broken third is a net loss.

### ai& and Doubleword (sponsors without build credits)
You're not expected to integrate these — the event names Daytona, Kimi, and
Nosana as the build stack. Two honest ways they can still earn you goodwill:
- If your pitch touches data residency / self-hosted inference, note that
  your architecture could swap its inference layer for a platform like
  Doubleword (self-hosted) or ai& (Japan-resident) — one sentence, max. It
  shows you understand the production theme without faking an integration.
- Talk to their engineers at networking. That's not points; it's better.
- **Do not** bolt on a fake call to a sponsor you didn't really use. Judges
  who work at these companies can smell it, and it risks your credibility on
  the integrations that ARE real.

---

## 3. Say the integrations out loud (the demo script)

Judges can't score what they don't notice. In a 2-minute demo, the sponsor
usage must be *narrated*, not implied. A beat-by-beat script:

- **0:00–0:20 — the pain.** "Meet Sarah, an analyst. She spends 3 hours a
  week doing X by hand."
- **0:20–0:40 — the ask.** Type the prompt live. "Watch what happens."
- **0:40–1:20 — the magic, narrated by sponsor:**
  - "**Kimi** just wrote this analysis code…"
  - "…which runs in a **Daytona sandbox** — a disposable cloud computer, so
    untrusted AI code never touches our machine…"
  - "…it failed — watch — the error goes back to Kimi, it fixes itself,
    re-runs — green. Nine seconds."
  - "…the heavy lifting — [transcription / image gen / open-model inference]
    — runs on a GPU from the **Nosana** network. Here's the job live on
    their explorer."
- **1:20–1:45 — the result.** The chart / live URL / artifact, full screen.
- **1:45–2:00 — the close.** "Sarah's 3 hours are now 40 seconds. Built on
  Daytona, Kimi, and Nosana. Next: [one sentence]."

Rehearse ×3. Assign the narration to your best speaker, not necessarily the
person driving the keyboard.

---

## 4. Self-scorecard — grade yourselves at 3:45 PM

Score each 0–2 (0 = no, 1 = partly, 2 = solidly). 20+ / 26 = contender.

| # | Check | 0–2 |
|---|---|---|
| 1 | One flow runs end-to-end live, right now, on demand | |
| 2 | Fallback recording of a successful run exists | |
| 3 | The pain is nameable in ONE sentence with a specific person | |
| 4 | The demo has a visible "only possible now" moment (self-fix / fan-out / live deploy) | |
| 5 | Daytona is load-bearing (delete it → demo breaks) | |
| 6 | Kimi is load-bearing | |
| 7 | Nosana does a real GPU task whose output appears in the demo | |
| 8 | Each sponsor is NAMED out loud in the script | |
| 9 | Demo fits in 2:00 (timed, not guessed) | |
| 10 | The close states a concrete benefit (a number) | |
| 11 | Bonus: Oxylabs feeds live web data into the pipeline | |
| 12 | Bonus: a Daytona doc-level feature used (preview URL / snapshot / fan-out) | |
| 13 | Bonus: Nosana dashboard shown live | |

Anything scored 0 in rows 1–8 is your next 30 minutes of work. Rows 11–13
are only worth doing once 1–10 are all 2s.

---

## 5. The three highest-leverage score moves, ranked

1. **Show a failure fixing itself live.** Covers Innovation + Daytona + Kimi
   in one 15-second moment, and it's already built into your scaffold.
2. **Make Nosana real, early.** Most teams won't; a genuine GPU job with its
   dashboard on screen is instant separation on the sponsor criterion.
3. **Narrate the sponsors by name.** Zero engineering cost, directly scored.
   The difference between "they used our stuff" and "did they use our stuff?"
   is one rehearsed sentence per sponsor.
