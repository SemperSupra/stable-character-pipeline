"""Audit R33 rows and the selected retrospective truss variant.

Input is the R33_DIRECTIONAL JSON line only, stripped of log prefix, trailing
space removed and one LF appended. Source SemperSupra/stable-character-pipeline
job 149997275014 at d380e975392161c14e9b39b564dfc7b69bf6f942.
These data drove model selection. None of the estimates are fresh native runs.
"""
import hashlib
import json
from pathlib import Path
import truss

FILE_SHA = "d66a6bbedeae0fee74b960b3cceb2b390e73ad6b2753b503e90118fe5a86dc2f"


def audit():
    raw = Path(__file__).with_name("original-r33.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != FILE_SHA:
        raise ValueError("unexpected historical rows")
    data = json.loads(raw)
    result = {"fixed": [], "directional_candidate": [], "linear_estimate": []}
    by_case = {}
    for row in data["rows"]:
        g = tuple(row["geometry"])
        mode = row["mode"]
        key = (g, row["load"], mode)
        if key in by_case or not row["settled"]:
            raise ValueError("duplicate or unsettled")
        by_case[key] = row
        target = row["load"] * data["training_slope"]
        ratio = row["observed_strain"] / target
        if target != row["predicted"] or abs(ratio - 1) != row["relative_error"]:
            raise ValueError("prediction")
        result[mode].append(abs(ratio - 1))
        if mode == "fixed":
            result["linear_estimate"].append(abs(ratio * truss.BASE / truss.setting(*g) - 1))
    return {k: {"count": len(v), "max_rel_error": max(v), "within_5pct": sum(e <= .05 for e in v)}
            for k, v in result.items()}


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
