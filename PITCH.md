# Team: Adaptive VARK Tutor

## Problem
Maya, 14, keeps failing photosynthesis quizzes — not because she can't learn it,
but because every textbook is the same wall of prose. One-size-fits-all material
mistakes her *format* mismatch for a *comprehension* gap, and she learns to call
herself bad at science.

## Approach
The agent detects a learner's VARK style, pulls source facts from Wikipedia, then
**re-renders them in that style** — ASCII diagrams (visual), dialogue + mnemonics
(auditory), structured prose (reading/writing). It quizzes and names the
*misconception* behind wrong answers, not just the score. A JSON profile persists
style + weak spots, re-taught next session.

## Why it scales
Haiku (~1/15th Opus cost) handles ~80% of calls — classify, quiz, grade, reshape;
Opus runs only the explanation. Cached prompt, flat-JSON memory, no DB: cents per
learner per topic at 1M scale.

## Ambition
The bet isn't the diagrams — it's the misconception loop. As models improve,
diagnosis sharpens each session at the same cost: not just *what* a learner
missed, but *why*. Quality compounds; the bill doesn't.
