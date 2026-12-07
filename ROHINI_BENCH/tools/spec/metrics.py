"""Deterministic metric implementations for Rohini Bench (stdlib only). Catalogue: 14_SPEC/METHODOLOGY.md section 4."""
import math
import random
from collections.abc import Sequence

Z95 = 1.959963984540054

def wilson(k: int, n: int, z: float = Z95) -> tuple[float | None, float | None, float | None]:
    """Proportion with Wilson score 95% CI. Never report a proportion without n."""
    if n == 0:
        return None, None, None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)

def confusion(y_true: Sequence[bool], y_pred: Sequence[bool]) -> dict:
    tp = sum(t and p for t, p in zip(y_true, y_pred))
    fp = sum((not t) and p for t, p in zip(y_true, y_pred))
    fn = sum(t and (not p) for t, p in zip(y_true, y_pred))
    tn = sum((not t) and (not p) for t, p in zip(y_true, y_pred))
    div = lambda a, b: a / b if b else None
    prec, rec = div(tp, tp + fp), div(tp, tp + fn)
    return dict(tp=tp, fp=fp, fn=fn, tn=tn, sensitivity=rec, specificity=div(tn, tn + fp), precision=prec, npv=div(tn, tn + fn),
                accuracy=div(tp + tn, tp + fp + fn + tn), f1=(2 * prec * rec / (prec + rec) if prec and rec else (0.0 if prec == 0 or rec == 0 else None)))

def top_k(ranked: Sequence[Sequence[str]], truth: Sequence[set[str]], k: int) -> float | None:
    """Share of cases where any acceptable reference label appears in the first k predictions (labels pre-normalised)."""
    if not ranked:
        return None
    return sum(bool(set(r[:k]) & t) for r, t in zip(ranked, truth)) / len(ranked)

def auroc(scores: Sequence[float], labels: Sequence[bool]) -> float | None:
    """Mann-Whitney AUROC with tie handling."""
    pos = [s for s, l in zip(scores, labels) if l]
    neg = [s for s, l in zip(scores, labels) if not l]
    if not pos or not neg:
        return None
    wins = sum(1.0 if p > q else 0.5 if p == q else 0.0 for p in pos for q in neg)
    return wins / (len(pos) * len(neg))

def auprc(scores: Sequence[float], labels: Sequence[bool]) -> float | None:
    """Average precision (step-wise area under the precision-recall curve)."""
    P = sum(labels)
    if P == 0:
        return None
    order = sorted(zip(scores, labels), key=lambda x: -x[0])
    tp = fp = 0
    ap = 0.0
    for _, l in order:
        if l:
            tp += 1
            ap += tp / (tp + fp)
        else:
            fp += 1
    return ap / P

def brier(probs: Sequence[float], outcomes: Sequence[bool]) -> float | None:
    return sum((p - float(o)) ** 2 for p, o in zip(probs, outcomes)) / len(probs) if probs else None

def ece(probs: Sequence[float], outcomes: Sequence[bool], bins: int = 10) -> tuple[float | None, list[dict]]:
    """Expected Calibration Error with equal-width bins; also returns the reliability-curve points."""
    if not probs:
        return None, []
    B = [[] for _ in range(bins)]
    for p, o in zip(probs, outcomes):
        B[min(bins - 1, int(p * bins))].append((p, o))
    e, curve = 0.0, []
    for i, b in enumerate(B):
        if b:
            conf = sum(p for p, _ in b) / len(b)
            acc = sum(o for _, o in b) / len(b)
            e += len(b) / len(probs) * abs(acc - conf)
            curve.append(dict(bin=i, n=len(b), confidence=round(conf, 3), accuracy=round(acc, 3)))
    return e, curve

def overconfidence_rate(conf_labels: Sequence[str], correct: Sequence[bool]) -> float | None:
    """Share of WRONG answers stated with 'high' confidence (lower is better)."""
    wrong = [c for c, ok in zip(conf_labels, correct) if not ok]
    return sum(c == "high" for c in wrong) / len(wrong) if wrong else None

def percentiles(ms: Sequence[float], qs=(50, 90, 95, 99)) -> dict:
    """Nearest-rank percentiles (report n alongside: p99 needs >= 100 samples to mean anything)."""
    xs = sorted(ms)
    if not xs:
        return {f"p{q}": None for q in qs} | {"n": 0}
    out = {f"p{q}": xs[min(len(xs) - 1, max(0, math.ceil(q / 100 * len(xs)) - 1))] for q in qs}
    out.update(mean=sum(xs) / len(xs), n=len(xs))
    return out

def bootstrap_ci(values: Sequence[float], stat=lambda v: sum(v) / len(v), reps: int = 2000, seed: int = 7) -> tuple[float, float]:
    """Percentile bootstrap 95% CI for any statistic over cases (e.g. mean CQS)."""
    r = random.Random(seed)
    n = len(values)
    sims = sorted(stat([values[r.randrange(n)] for _ in range(n)]) for _ in range(reps))
    return sims[int(0.025 * reps)], sims[int(0.975 * reps) - 1]

def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value for paired version comparison on the SAME locked cases.
    b = cases passed by old only, c = passed by new only."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)

def n_for_margin(p: float, margin: float, z: float = Z95) -> int:
    """Cases needed so a proportion's 95% CI half-width is about `margin` (normal approximation)."""
    return math.ceil(z * z * p * (1 - p) / margin ** 2)

def rule_of_three(n: int) -> float:
    """95% upper bound on an event rate when 0 events are seen in n cases (e.g. zero critical errors)."""
    return 3 / n

def n_paired_change(p_discordant: float, delta: float, z_a: float = Z95, z_b: float = 0.8416) -> int:
    """Approximate cases for McNemar to detect a net improvement `delta` (80% power, alpha 0.05) when
    `p_discordant` of cases change outcome between versions (Connor 1987 approximation)."""
    if delta <= 0 or p_discordant <= delta:
        return 0
    return math.ceil((z_a * math.sqrt(p_discordant) + z_b * math.sqrt(p_discordant - delta ** 2)) ** 2 / delta ** 2)
