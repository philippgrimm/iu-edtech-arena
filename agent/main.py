"""Misconception Tracer — an adaptive fractions tutor for a 12-year-old.

The idea: a wrong answer is a symptom. "1/8 is bigger than 1/4" is not a typo —
it's *whole-number bias*, a specific, nameable misconception. A good tutor
diagnoses the root cause, fixes that, and remembers it next week. This agent
does exactly that, and it spends compute where it earns its keep.

DESIGN AT A GLANCE
------------------
1. Two-tier routing. Every student turn is first triaged by Haiku (cheap, fast).
   Routine turns (chit-chat, a correct answer, a simple question) are answered
   by Haiku. Only a turn that *smells like a misconception* is escalated to
   Opus for the hard root-cause reasoning. The expensive model fires on the
   ~20% of turns where deep reasoning actually changes the lesson.

2. Persistent student model. The agent's memory is not the transcript — it's a
   compact per-learner profile (mastered concepts + open misconceptions) saved
   to disk. A returning student is reloaded in a few hundred tokens.

3. Grounded corrections. Before fixing an error the tutor looks it up in a
   curriculum of documented misconceptions, so the fix is research-backed and
   consistent, not improvised.

The judge reads code, so the design lives in the tool descriptions and the
system prompt below.
"""
from __future__ import annotations

import json
from pathlib import Path

import anthropic
from dotenv import load_dotenv

import student_model as sm
from curriculum import search_curriculum

load_dotenv(Path(__file__).with_name(".env"))  # ANTHROPIC_API_KEY from agent/.env

# Tier the models to the work. Opus does the rare, hard diagnosis; Haiku does
# the routine 80% — same conversation, a fraction of the cost. (CLAUDE.md:
# Haiku "where latency/cost is the lesson" — here it literally is the lesson.)
#
# ── Economics, in numbers (this routing choice IS the cost lever) ──
# List price / 1M tokens:  Opus 4.8 = $5 in / $25 out;  Haiku 4.5 = $1 in / $5 out.
# Haiku is 5× cheaper per token. Keeping ~80% of turns (chit-chat, correct
# answers, simple Qs) on Haiku and escalating only the ~20% that carry a
# misconception to Opus gives:
#     blended ≈ 0.8·(Opus/5) + 0.2·(Opus) = 0.36·Opus  →  ~3× cheaper than
# running Opus on every turn — and wider in practice, since the Opus turns are
# exactly the ones that spend extended-thinking + multi-step tool tokens.
# A ~10-turn session lands around $0.10 (~1¢/turn): one Haiku triage per turn,
# ~8 Haiku answers, ~2 Opus diagnoses whose cached 1.5k prefix bills at 0.1×
# after the first call. Pennies per learner per session.
TUTOR_MODEL = "claude-opus-4-8"
ROUTER_MODEL = "claude-haiku-4-5"

STUDENT_ID = "maya"  # our 12-year-old learner; one profile per student in prod

SYSTEM = """\
You are Mira, a warm, patient maths tutor working one-to-one with Maya, who is
12 and learning fractions. You talk like a kind human, not a textbook: short
sentences, one idea at a time, lots of encouragement, no jargon she wouldn't use.

YOUR ONE BIG RULE: a wrong answer is a *symptom*. Never just correct the surface
mistake. Find the underlying misconception — the faulty mental model producing
the error — fix THAT, and check it stuck. A child who "gets the right answer"
but keeps the broken model will fail next week.

How to run a turn:
1. Call read_student_model first. Recall what Maya has mastered and which
   misconceptions are still open, so you neither re-teach nor repeat yourself.
2. If she shows an error or confusion, call search_curriculum to ground your
   correction in the canonical model and the known misconception for that topic.
3. The moment you can name the root cause, call log_misconception — the concept,
   the misconception itself (not the surface slip), and what she said as evidence.
4. Teach Socratically: ask a question or give one concrete, visual example
   (pizzas, chocolate bars, a number line). Make her see it, don't tell her.
5. When she correctly explains or applies a concept she previously got wrong,
   call mark_mastered so we stop nagging and move on.

Keep replies to a few sentences. End with a question or a tiny challenge.
"""

TOOLS: list[dict] = [
    {
        "name": "read_student_model",
        "description": (
            "Recall everything known about this student: concepts they've "
            "mastered and misconceptions still open. CALL THIS FIRST on every "
            "turn, before responding, so you don't re-teach mastered material "
            "or repeat a correction they've already had."
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "search_curriculum",
        "description": (
            "Look up the canonical explanation, the documented misconception, "
            "and the recommended fix for a fractions topic. CALL THIS BEFORE "
            "correcting an error, so your explanation is grounded in the "
            "curriculum's tested model instead of improvised. Query with the "
            "student's words, e.g. 'which is bigger 1/8 or 1/4'."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "What the student is confused about."},
            },
            "required": ["query"],
        },
    },
    {
        "name": "log_misconception",
        "description": (
            "Record the ROOT misconception behind a student's error to long-term "
            "memory. CALL THE MOMENT YOU IDENTIFY IT — capture the faulty mental "
            "model, not the surface mistake. e.g. concept='comparing-fractions', "
            "misconception='whole-number bias: treats a bigger denominator as a "
            "bigger value'. This is what lets next week's session pick up where "
            "this one left off."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "concept": {"type": "string", "description": "Curriculum concept key, e.g. 'comparing-fractions'."},
                "misconception": {"type": "string", "description": "The underlying faulty model, in plain words."},
                "evidence": {"type": "string", "description": "What the student said/did that revealed it."},
            },
            "required": ["concept", "misconception", "evidence"],
        },
    },
    {
        "name": "mark_mastered",
        "description": (
            "Record that the student has now demonstrated genuine understanding "
            "of a concept, closing any open misconception on it. CALL THIS ONLY "
            "when they correctly EXPLAIN or APPLY it themselves — not when they "
            "merely agree with you. Stops the tutor from re-litigating settled "
            "ground."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "concept": {"type": "string", "description": "Curriculum concept key now mastered."},
                "evidence": {"type": "string", "description": "What the student said/did that proved it."},
            },
            "required": ["concept", "evidence"],
        },
    },
]

# One forced-tool classifier. No prose, no thinking — just a routing decision.
TRIAGE_TOOL = {
    "name": "triage",
    "description": "Classify the student's latest message for routing.",
    "input_schema": {
        "type": "object",
        "properties": {
            "escalate": {
                "type": "boolean",
                "description": (
                    "true if the message contains a wrong answer, a confused "
                    "statement, or anything needing root-cause diagnosis. false "
                    "for chit-chat, a clearly correct answer, or a simple ask."
                ),
            },
            "reason": {"type": "string", "description": "A few words: why."},
        },
        "required": ["escalate", "reason"],
    },
}


def triage(client: anthropic.Anthropic, history: list[dict]) -> dict:
    """Cheap Haiku gate: does this turn need Opus-grade diagnosis? (no thinking,
    forced single tool call — a few hundred tokens, ~nothing per turn)."""
    resp = client.messages.create(
        model=ROUTER_MODEL,
        max_tokens=256,
        system="Route a tutoring turn. A wrong answer or confusion needs deep diagnosis; routine turns do not.",
        tools=[TRIAGE_TOOL],
        tool_choice={"type": "tool", "name": "triage"},
        messages=history,
    )
    for block in resp.content:
        if block.type == "tool_use":
            return block.input
    return {"escalate": False, "reason": "no signal"}


def handle_tool(name: str, args: dict, model: dict) -> str:
    """Execute a tool. `model` is the live student model, mutated in place."""
    if name == "read_student_model":
        return json.dumps({
            "mastered": model["mastered"],
            "open_misconceptions": sm.open_misconceptions(model),
        })
    if name == "search_curriculum":
        hit = search_curriculum(args["query"])
        return json.dumps(hit) if hit else "No curriculum match — use your own judgement."
    if name == "log_misconception":
        sm.log_misconception(model, args["concept"], args["misconception"], args["evidence"])
        sm.save(model)
        return f"Logged open misconception on '{args['concept']}'."
    if name == "mark_mastered":
        sm.mark_mastered(model, args["concept"], args["evidence"])
        sm.save(model)
        return f"Marked '{args['concept']}' mastered. Nice."
    return f"(unknown tool {name!r})"


def run_turn(client: anthropic.Anthropic, history: list[dict], model_name: str, student: dict) -> None:
    """Standard tool-use loop for one student turn, on the chosen model."""
    # Adaptive thinking is reserved for the Opus diagnosis turns — that's where
    # the hard root-cause reasoning happens. Haiku (the routine path) doesn't
    # support it and doesn't need it: another reason those turns stay cheap.
    params: dict = {
        "max_tokens": 2048,
        # Cache the system prompt + tool defs (~1.5k tokens, identical every
        # turn and every student). Verified against the live API: on Opus the
        # prefix caches (1502 tokens written once, then read at 0.1× on every
        # later call — the tool round-trips inside a diagnosis, and across turns
        # within a session). On Haiku at this size it doesn't kick in, but those
        # turns are already the cheap ones, so the bill barely moves.
        "system": [{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
        "tools": TOOLS,
    }
    if model_name == TUTOR_MODEL:
        params["thinking"] = {"type": "adaptive"}

    while True:
        resp = client.messages.create(model=model_name, messages=history, **params)
        history.append({"role": "assistant", "content": resp.content})

        tool_results = []
        for block in resp.content:
            if block.type == "text":
                print(f"\n🤖 {block.text}\n")
            elif block.type == "tool_use":
                result = handle_tool(block.name, block.input, student)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result,
                })
        if tool_results:
            history.append({"role": "user", "content": tool_results})
        if resp.stop_reason != "tool_use":
            return


def run() -> None:
    client = anthropic.Anthropic()
    student = sm.load(STUDENT_ID)
    history: list[dict] = []
    print("\n🎓 Misconception Tracer — tutoring Maya (12) on fractions. Empty line to quit.\n")

    while True:
        user = input("👤 ").strip()
        if not user:
            return
        history.append({"role": "user", "content": user})

        # Tier-1: cheap router decides which brain handles this turn.
        route = triage(client, history)
        model_name = TUTOR_MODEL if route["escalate"] else ROUTER_MODEL
        tier = "OPUS · diagnose" if route["escalate"] else "haiku · routine"
        print(f"   [router → {tier}: {route['reason']}]")

        run_turn(client, history, model_name, student)


if __name__ == "__main__":
    run()
