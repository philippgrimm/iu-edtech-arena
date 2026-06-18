# Plan: Adaptive VARK Tutor

## Context

EdTech Arena hackathon (60 min). The judge reads **code + `PITCH.md`** and scores 0–100 on
**Impact, Architecture, Economics, Ambition** (400 total). Runtime output is *not* evaluated —
so every change must make the *design* legible: clear system prompt, well-named tools whose
descriptions say *when* to call them, sensible model choices, and a tight pitch.

The starter `agent/main.py` is a working but naive tutor (`SYSTEM = "You are a tutor."`,
empty `TOOLS`, stub `handle_tool`). We turn it into a personalized tutor that (1) detects how the
learner learns (VARK: Visual / Auditory / Reading-writing), (2) teaches any topic using Wikipedia
as source, reshaped into the learner's style, (3) quizzes and grades for *misconceptions*, and
(4) persists a profile so it re-teaches weak spots across sessions.

## Scaffold facts (verified)

- Entry point `agent/main.py:27` `run()` already drives a correct multi-tool loop
  (`client.messages.create(... thinking={"type":"adaptive"} ...)`, appends `resp.content`,
  dispatches `tool_use` blocks through `handle_tool`, loops until `stop_reason != "tool_use"`).
  **Keep this loop.**
- `client` is currently local to `run()` (`agent/main.py:28`). The Haiku-backed tool helpers need
  a client too → promote to a **module-level** `client = anthropic.Anthropic()` (after the existing
  `load_dotenv` at `agent/main.py:14`), and have `run()` use it.
- `SYSTEM` is passed as a plain string (`agent/main.py:41`). `cache_control` requires `system` to be
  a **list of text blocks**, so the call site changes to
  `system=[{"type":"text","text":SYSTEM,"cache_control":{"type":"ephemeral"}}]`.
- `requirements.txt` = `anthropic>=0.92.0`, `python-dotenv>=1.0.0`. **No new deps** — Wikipedia via
  stdlib `urllib.request`, audio via stdlib `subprocess` + macOS `say` (guarded no-op elsewhere,
  including this Linux box).
- `PITCH.md` exists as a 3-section stub (Problem / Approach / Why it scales) — must be filled.

## Flow

```
                 ┌─────────────── agent/main.py run() loop (unchanged) ───────────────┐
 learner ──▶ Opus 4.8 (TEACH_MODEL, cached SYSTEM, adaptive thinking)                  │
            │   │ emits tool_use blocks → handle_tool dispatch table                   │
            │   ▼                                                                       │
            │  classify_style ─┐                                                        │
            │  generate_quiz   ├─▶ FAST_MODEL = Haiku 4.5  (cheap, no thinking)         │
            │  grade_quiz     ─┘   (~80% of calls)                                      │
            │  fetch_wikipedia ──▶ urllib → REST summary API (+ optional Haiku reshape) │
            │  save_profile / load_profile ──▶ agent/learner_profile.json (memory)     │
            │  speak_aloud ──▶ subprocess `say` (macOS; no-ops if missing)              │
            └──────────────────────────────────────────────────────────────────────────┘
       Opus explains in the learner's style; Haiku does routine classify/quiz/grade.
```

## Changes — `agent/main.py`

1. **Model constants** (replace `MODEL` at `agent/main.py:16`):
   ```python
   TEACH_MODEL = "claude-opus-4-8"   # deep, style-adapted explanation
   FAST_MODEL  = "claude-haiku-4-5"  # classify / summarize / quiz / grade
   ```
   Main loop uses `TEACH_MODEL`. (Both IDs verified current.)

2. **Module-level client** after `load_dotenv(...)`:
   ```python
   client = anthropic.Anthropic()
   ```
   `run()` drops its local `client = ...` and references the module one; helpers use it too.

3. **`SYSTEM` prompt** — replace the stub so the design is legible. Describe the loop
   (detect style → fetch source → explain in style → quiz → save → re-teach weak spots) and give
   concrete per-style rendering rules:
   - **Visual:** ASCII diagrams, spatial layout, tables, analogies you can "see".
   - **Auditory:** conversational dialogue, mnemonics, rhythm, read-aloud phrasing.
   - **Reading-writing:** structured prose, definitions, bullet lists, summaries.
   Tell the model to call `load_profile` first and re-teach weak spots from quiz history.
   Marked cacheable via the list-of-blocks form above. (Honest caveat: the prompt likely sits under
   Opus's ~4096-token cache minimum, so `cache_control` may not produce runtime cache hits — it is
   there to make the caching strategy *legible* for the Economics lens, which is what's scored.)

4. **`TOOLS`** — dicts with `name`, `description` (say *when* to call), `input_schema`:
   - `classify_style` — when the learner describes how they like to learn; returns `visual|auditory|reading`. (Haiku.)
   - `fetch_wikipedia` — when factual source material on a topic is needed. stdlib `urllib.request`
     GET on `https://en.wikipedia.org/api/rest_v1/page/summary/<topic>` (URL-encode topic, set a
     `User-Agent`, parse `extract` from JSON); optional Haiku reshape to the learner's level.
   - `generate_quiz` — after explaining, to check understanding; returns 3 questions. (Haiku.)
   - `grade_quiz` — score answers and name the *misconception* behind wrong ones. (Haiku.)
   - `save_profile` / `load_profile` — persist/read style + quiz history at
     `agent/learner_profile.json` (`pathlib.Path(__file__).with_name("learner_profile.json")` + `json`).
   - `speak_aloud` (bonus) — `subprocess.run(["say", text])`, wrapped in try/except so it no-ops
     when `say` is absent (true on this Linux env).

5. **`handle_tool`** — dispatch dict mapping name → helper. Haiku-backed helpers call
   `client.messages.create(model=FAST_MODEL, max_tokens=..., messages=[...])` and **omit `thinking`**
   (adaptive thinking targets 4.6+/Opus and `effort` errors on Haiku — keep these calls plain).
   Return strings (the loop already wraps them as `tool_result`). Unknown tool → keep a clear fallback string.

## Changes — `PITCH.md`

Fill all three stub sections, ≤150 words total, hitting all four criteria:
- **Problem (Impact):** a student who bounces off one-size-fits-all material; name the VARK mismatch concretely.
- **Approach (Architecture):** tool loop + JSON memory + Haiku/Opus split, one paragraph.
- **Why it scales (Economics):** Haiku for ~80% of calls (classify/quiz/grade), Opus only for the
  explanation, cached system prompt, per-learner JSON profile → cents per learner.
- **Ambition (one line):** quiz-driven misconception detection + re-teaching compounds as models improve.

## Verification (runtime is NOT scored — keep it light)

1. **Syntax/imports:** `python -m py_compile agent/main.py` from `/home/user/repo` (no API key needed).
2. **Code review against rubric:** SYSTEM is concrete and per-style; each TOOL description says *when*;
   model split is visible (`TEACH_MODEL`/`FAST_MODEL`); `cache_control` present; profile path correct.
3. **Optional live run** *(only if `ANTHROPIC_API_KEY` is set)*: `python agent/main.py`, describe a
   style, ask "teach me photosynthesis"; confirm style classified, Wikipedia fetched, explanation
   rendered in style, quiz offered, `agent/learner_profile.json` written; re-run to confirm the
   profile loads (no re-asking). `speak_aloud` no-ops cleanly here (no `say`).
4. **`PITCH.md`:** all sections filled, ≤150 words, all four criteria addressed.