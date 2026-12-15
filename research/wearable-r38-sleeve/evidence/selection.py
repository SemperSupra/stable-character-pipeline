"""Shortlist for a synthetic trial only. Selection never reads the challenge."""
import math
from robust.experiment import CUTS


def measure(row):
    values = (row["hoop"], row["gap"], row["tracking_um"])
    if any(type(x) not in (int,float) or not math.isfinite(x) for x in values):
        raise ValueError("nonfinite metric")
    if row["hoop"] < 0 or row["tracking_um"] < 0:
        raise ValueError("negative absolute metric")
    if row["tracking_um"] >= 10 or row["gap"] <= .001:
        return None   # no resolved positive gap at the 1 µm tolerance
    return row["hoop"]


def choose(training):
    if set(training)!=set(CUTS):
        raise ValueError("incomplete cohort")
    bounds = {}
    for method, trials in training.items():
        if set(trials)!={"on","shift"}:
            raise ValueError("unexpected training motion")
        peaks = [measure(x) for x in trials.values()]
        if None not in peaks:
            bounds[method]=max(peaks)
    return min(bounds, key=lambda x:(bounds[x],x)) if bounds else None, bounds


def evaluate(rows,shape):
    def row(method,motion):
        return rows[f"match-{shape}-{method}-{motion}-corrected"]
    selected, bounds = choose({m:{v:row(m,v) for v in ("on","shift")} for m in CUTS})
    scores = {m:measure(row(m,"challenge")) for m in CUTS}
    valid = {m:x for m,x in scores.items() if x is not None}
    best = min(valid,key=lambda x:(valid[x],x)) if valid else None
    regret = valid[selected]-valid[best] if selected in valid else None
    return dict(shape=shape,selected=selected,worst_training_pct=bounds,
                challenge_pct=scores,challenge_best=best,regret_points=regret,
                physical_fit="unqualified")
