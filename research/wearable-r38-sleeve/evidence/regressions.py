"""Bounded predicates for the three archived experiments. No production promotion."""
from attachment import require
import design
from robust import experiment


def check(summary):
    rows = summary["rows"]
    fixed = {m:0 for m in experiment.CUTS}
    direct, corrected = [], []
    for shape in design.SHAPES:
        for v in experiment.MOTIONS:
            def get(cut, rim="fixed"):
                return rows[f"fit-{shape}-{cut}-{v}-{rim}"]
            fixed[min(fixed,key=lambda m:get(m)["hoop"])] += 1
            a,b = get("minimax","follow"),get("minimax","corrected")
            direct.append(a)
            corrected.append(b)
            require(not a["tracking_pass"] and b["tracking_pass"], "rotating rim contrast")
            if v=="on" or (shape=="full" and v=="shift"):
                for m in ("profile","adaptive"):
                    before = rows[f"{shape}-{m}-{v}"]
                    require(before["history"]==get(m)["history"], "changed baseline trace")
    require(all(x["gap"]>0 for k,x in rows.items() if not k.endswith("-off")), "sampled gap")
    require(all(rows[f"{s}-profile-off"]["gap"]<0 for s in design.SHAPES), "negative control")
    require(all(x["station4_gap_mm"]<0<x["best_gap_mm"] for x in summary["fits"]), "shift")
    require(rows["fit-full-minimax-shift-corrected"]["hoop"] >
            rows["fit-full-minimax-shift-follow"]["hoop"], "tracking cannot certify strain")
    worse = sum(x["hoop"]>y["hoop"] for x,y in zip(corrected,direct))
    require(worse==5 and fixed=={"profile":3,"adaptive":4,"minimax":2}, "ranking drift")
    require(summary["material"]["allowable_strain"] is None, "no allowable strain")
    require(all(x["tracking_pass"] for k,x in rows.items() if k.startswith("match-")),
            "matched rim control")
    require([r["selected"] for r in summary["selection"]]==["minimax"]*3 and
            [r["challenge_best"] for r in summary["selection"]]==["profile","minimax","adaptive"],
            "unseen location contrast")
    return dict(cases=len(rows),frames=sum(len(r["history"]) for r in rows.values()),
                direct_rim_pass=sum(t["tracking_pass"] for t in direct),
                corrected_rim_pass=sum(t["tracking_pass"] for t in corrected),
                peak_corrected_error_um=max(t["tracking_um"] for t in corrected),
                worse_hoop_after_correction=worse,fixed_cuff_lowest_peak_counts=fixed,
                matched_pass=sum(r["tracking_pass"] for k,r in rows.items() if k.startswith("match-")),
                selection=summary["selection"],physical_fit="unqualified")
