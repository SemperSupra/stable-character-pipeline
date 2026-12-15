"""Frozen before observation, see numerical DLE #650 comment 7743163712."""
from truss import ANCHOR, BASE, setting

REGRESSION = ((8, 10, "alternating", "uniform"), (10, 8, "mirror", "uniform"),
              (7, 11, "single", "x"))
FRESH = ((9, 10, "alternating", "x"), (8, 11, "single", "z"),
         (11, 9, "mirror", "uniform"))


def plan():
    for load in (0, 4):
        yield dict(id=f"anchor_{load}", cohort="anchor", grid=list(ANCHOR),
                   variant="fixed", k=BASE, load=load)
    for name, grids, loads in (("regression", REGRESSION, (0, 3, 5)),
                               ("fresh", FRESH, (0, 2, 6))):
        for i, g in enumerate(grids):
            for variant, k in (("fixed", BASE), ("truss", setting(*g))):
                for load in loads:
                    yield dict(id=f"{name}_{i}_{variant}_{load}", cohort=name,
                               grid=list(g), variant=variant, k=k, load=load)
