"""Canonical fractions curriculum + the misconceptions kids actually have.

This is the knowledge base behind the `search_curriculum` tool. It is small on
purpose: each unit pairs the *correct* mental model with the documented
misconception that produces wrong answers. The tutor grounds its corrections
here instead of inventing an explanation on the fly — so two students with the
same root error get the same research-backed fix.

Sources: classic math-education literature on rational-number reasoning
(e.g. "whole-number bias", "gap thinking" in equivalence).
"""
from __future__ import annotations

# Each unit: the canonical model a learner should hold, plus the specific
# misconception that masquerades as it. `cue` words help fuzzy lookup.
CURRICULUM: list[dict] = [
    {
        "concept": "comparing-fractions",
        "cues": ["bigger", "smaller", "compare", "greater", "less", "which is more"],
        "canonical": (
            "For unit fractions, the LARGER the denominator the SMALLER the "
            "piece: 1/8 < 1/4 because the whole is cut into more, tinier pieces."
        ),
        "misconception": (
            "Whole-number bias: the student reads the denominator like a counting "
            "number, so 8 > 4 makes them say 1/8 > 1/4."
        ),
        "fix": (
            "Anchor to a concrete whole (a pizza). Cut one into 4, one into 8. "
            "Let them see the eighth is the smaller slice. Then generalise."
        ),
    },
    {
        "concept": "equivalent-fractions",
        "cues": ["equal", "same", "equivalent", "simplify", "reduce", "2/4", "1/2"],
        "canonical": (
            "Multiplying numerator AND denominator by the same number renames the "
            "fraction without changing its value: 1/2 = 2/4 = 3/6."
        ),
        "misconception": (
            "Additive (gap) thinking: the student adds the same number to top and "
            "bottom (1/2 -> 2/3) and thinks the value is unchanged."
        ),
        "fix": (
            "Show that 1/2 and 2/3 are different sizes on a number line. Contrast "
            "'+1 to each' (changes value) with 'x2 to each' (keeps value)."
        ),
    },
    {
        "concept": "adding-fractions",
        "cues": ["add", "plus", "sum", "1/2 + 1/3", "common denominator"],
        "canonical": (
            "You can only add fractions once the pieces are the same size — find a "
            "common denominator first, then add numerators only."
        ),
        "misconception": (
            "Add-across: the student adds numerators and denominators straight "
            "(1/2 + 1/3 = 2/5), treating them as two separate whole numbers."
        ),
        "fix": (
            "Use a bar split into sixths. Show 1/2 = 3/6 and 1/3 = 2/6, so the sum "
            "is 5/6 — visibly more than a half, which 2/5 is not."
        ),
    },
]


def search_curriculum(query: str) -> dict | None:
    """Return the curriculum unit whose concept or cue words best match `query`.

    Deliberately dumb keyword matching — the intelligence lives in the model,
    not in a vector DB we don't have time to build.
    """
    q = query.lower()
    best, best_score = None, 0
    for unit in CURRICULUM:
        score = sum(cue in q for cue in unit["cues"])
        score += 2 * (unit["concept"] in q)
        if score > best_score:
            best, best_score = unit, score
    return best
