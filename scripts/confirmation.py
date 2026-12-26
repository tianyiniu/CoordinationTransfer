"""Confirm screened edits using the complete search split, including the screening batch."""

from statistics import mean


def compare(search_keys, before, after):
    """Use paired task means, giving each problem one vote regardless of swarm size."""
    if not before or before.keys() != after.keys() or set(search_keys) != before.keys():
        raise ValueError("Confirmation requires paired scores for the entire search split")
    parent, child = mean(before.values()), mean(after.values())
    # Compare the primary metric only. Keep rejected scores for later analysis.
    return dict(before=parent, after=child, scores=after, passed=child - parent > 1e-12)
