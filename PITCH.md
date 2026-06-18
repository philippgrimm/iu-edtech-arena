# Team: Misconception Tracer

## Problem
A 12-year-old says "1/8 > 1/4." Not a slip — it's *whole-number bias*, a known
faulty model. Fixing the answer leaves the model intact, so it resurfaces. The
lever: diagnose the misconception *beneath* the error, and remember it.

## Approach
Each turn is triaged by **Haiku** — routine turns it answers; a misconception
signal escalates to **Opus** for root-cause diagnosis. Opus grounds the fix in a
curriculum of documented misconceptions, then writes it to a persistent
per-student model (`log_misconception` / `mark_mastered`), so the next session
resumes mid-diagnosis. The memory *is* that distilled model — not the transcript.

## Why it scales
Cost follows reasoning: ~80% of turns stay on Haiku (≈10× cheaper than
Opus-everywhere). The Opus diagnosis turns prompt-cache the ~1.5k-token
system+tools prefix across tool round-trips (verified: 1502 tokens/call); memory
reloads in a few hundred tokens. Model-agnostic — smarter models sharpen the
diagnosis for free.
