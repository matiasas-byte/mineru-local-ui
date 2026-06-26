from __future__ import annotations

from typing import Iterable


def score_for(value: object, *, clear: bool = True, corrected: bool = False, inferred: bool = False) -> float:
    if value in (None, "", []):
        return 0.0
    if corrected:
        return 0.8
    if inferred:
        return 0.6
    return 1.0 if clear else 0.4


def average(scores: Iterable[float]) -> float:
    values = [score for score in scores if score is not None]
    if not values:
        return 0.0
    return round(sum(values) / len(values), 4)
