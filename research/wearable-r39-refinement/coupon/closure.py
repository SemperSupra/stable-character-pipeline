"""Screen cross-table amplitude identities in an independent plaited-jersey study."""
import json

# Jovanović et al. (2022), DOI 10.3390/ma15196512, Tables 5, 6, 7.
# Wale then course. Each tuple holds static-test target, unrecovered elongation,
# and elastic elongation from cycle five. Units are hundredths of one percent.
TRIPLES = {
    "NE":   ((2176,  430, 1770), (3232, 660, 2540)),
    "WE14": ((5824, 1380, 4420), (5080, 550, 4550)),
    "WE16": ((9022, 3110, 7390), (6460, 110, 7190)),
    "WE17": ((10524,1780, 7120), (7340, 630, 5870)),
    "CE32": ((9532, 1480, 8020), (6540, 680, 5820)),
    "CE38": ((10703,2990, 7710), (7708, 880, 6820)),
    "CE43": ((11916,3300, 8600), (8732, 700, 8000)),
}


def audit():
    # Allow a target rounded to the nearest whole percent and reporting of
    # each component to 0.1 percentage points. This is a screening assumption.
    out = []
    for code, pair in TRIPLES.items():
        for axis, (target, lost, elastic) in zip(("wale", "course"), pair, strict=True):
            residual = lost + elastic - target
            out.append(dict(sample=code, axis=axis, target_pct=target/100,
                            reconstructed_pct=(lost+elastic)/100,
                            residual_points=residual/100,
                            quarantine=abs(residual) > 60))
    return dict(doi="10.3390/ma15196512", tolerance_points=.60, cycle=5, rows=out,
                quarantined=sum(x["quarantine"] for x in out), used_in_fit=False)


if __name__=="__main__":
    print(json.dumps(audit(), sort_keys=True))
