# Team: Misconception Tracer

## Problem
A 12-year-old says "1/8 > 1/4." Not a slip — it's *whole-number bias*, a known
faulty model. Fixing the answer leaves the model intact, so it resurfaces. The
lever: diagnose the misconception *beneath* the error, and remember it.

## Approach
Each turn is triaged by **Haiku** — routine turns it answers; a misconception
signal escalates to **Opus** for root-cause diagnosis. Opus grounds the fix in a
curriculum of documented misconceptions, then writes it to a persistent
per-student model (`log_misconception` / `mark_mastered`) — so the next session
resumes mid-diagnosis. The memory *is* that distilled model, not the transcript.

## Why it scales
Cost follows reasoning. Haiku is 5× cheaper per token than Opus ($1/$5 vs
$5/$25 per 1M), so routing ~80% of turns to Haiku makes the blend ~3× cheaper
than Opus-everywhere — ~a cent a turn. Opus turns prompt-cache the 1.5k prefix
(verified: 1502 tokens read at 0.1×); memory reloads in a few hundred tokens.
Model-agnostic — smarter models sharpen the diagnosis for free.
