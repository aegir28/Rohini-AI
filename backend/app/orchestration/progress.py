"""The progress of a run, weighted by how long its stages take.

Counting finished stages made the bar crawl: the specialist wait alone is about a third of a run, yet it is one stage of
eighteen. Each stage in `registry/workflows.yaml` has a `weight`: roughly the seconds it adds to a typical run (stages that
run alongside a longer one weigh 0, they add no waiting). Progress is the weight of the finished stages over the total.

This is real progress, not a timer: it moves only when something finishes. The database writes the same arithmetic in one
statement (`PostgresOrchestrationStore.set_step`); this function is the reference the tests hold it to.
"""

from collections.abc import Mapping

FINISHED = frozenset({"done", "warning", "skipped"})


def weighted_progress(
    statuses: Mapping[str, str],
    weights: Mapping[str, float],
    partial: Mapping[str, float] | None = None,
) -> float:
    """0..1. `statuses` maps a stage id to its status; `partial` gives a stage that is still running a share (0..1) of its
    own weight (the specialist wait counts each specialist as it finishes). With no weights at all it falls back to the
    share of finished stages, which is what the bar used to show."""
    total = sum(max(0.0, w) for w in weights.values())
    if total <= 0:
        return sum(1 for s in statuses.values() if s in FINISHED) / max(len(statuses), 1)
    done = sum(max(0.0, w) for node, w in weights.items() if statuses.get(node) in FINISHED)
    for node, share in (partial or {}).items():
        if statuses.get(node) not in FINISHED:
            done += max(0.0, weights.get(node, 0.0)) * min(1.0, max(0.0, share))
    return min(1.0, done / total)
