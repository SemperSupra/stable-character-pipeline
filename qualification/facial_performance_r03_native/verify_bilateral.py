"""Independent readback of fictional R03 bilateral screen (stdlib only).
Rank unsigned sampled cap distances, not physical contact or treatment choice.
"""
import argparse
import copy
import hashlib
import itertools
import json
import math
from pathlib import Path
import zipfile

LIPS = ('upper', 'lower')
LEVELS = ((-.04, 0., .04), (-.025, 0., .025), (-.04, 0., .04))
DESIGN = tuple(itertools.product(*LEVELS))
ZERO = (0., 0., 0.)


def require(ok, code):
    if not ok:
        raise ValueError(code)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def assess(packet, witness, blend_raw, witness_raw):
    require(packet['schema'] == 'scp.r03.bilateral_factor_screen.v0', 'SCHEMA')
    require(packet['blend_sha256'] == witness['blend_sha256'] == digest(blend_raw)
            and packet['witness_sha256'] == digest(witness_raw)
            and packet['source_fixture_sha256'] == witness['source_fixture_sha256'], 'BINDING')
    require(packet['treatment_selected'] is False and packet['physical_contact'] == 'UNKNOWN'
            and packet['physical_or_activity_acceptance'] is False, 'EPISTEMIC')
    require(packet['factors'] == ['prop_z_m', 'prop_y_m', 'jaw_x_rad']
            and packet['levels'] == [list(x) for x in LEVELS], 'DESIGN')
    # This qualification is deliberately scoped to the pinned nine-frame fixture.
    samples = tuple(range(24000, 42000, 2000))
    expected = set(itertools.product(samples, DESIGN))
    rows = {}
    for r in packet['records']:
        key = (r['sample'], tuple(r['factors']))
        require(key in expected and key not in rows, 'COVERAGE')
        require(set(r['lips']) == set(LIPS), 'LIPS')
        for lip in LIPS:
            m = r['lips'][lip]
            lo, hi, count = m['min_m'], m['max_m'], m['overlap_candidates']
            require(type(lo) in (float, int) and type(hi) in (float, int)
                    and math.isfinite(lo) and math.isfinite(hi) and 0 <= lo <= hi
                    and type(count) is int and count >= 0, 'METRIC')
        rows[key] = r['lips']
    require(set(rows) == expected, 'COVERAGE')
    for sample in samples:
        original = witness['observations'][sample//2000]['lip_observations']
        for lip in LIPS:
            m, w = rows[sample, ZERO][lip], original[lip]
            require(abs(m['min_m']-w['sampled_cap_min_distance_m']) <= 1e-6
                    and abs(m['max_m']-w['sampled_cap_max_distance_m']) <= 1e-6
                    and m['overlap_candidates'] == w['triangle_overlap_candidate_count'], 'BASELINE')
    summaries = []
    for f in DESIGN:
        summaries.append({'factors': list(f), 'worst_sampled_min_m': {
            lip: max(rows[s, f][lip]['min_m'] for s in samples) for lip in LIPS},
            'overlap_candidate_frames': {
            lip: sum(rows[s, f][lip]['overlap_candidates'] > 0 for s in samples) for lip in LIPS}})
    require(packet['summary'] == summaries, 'SUMMARY')
    def dominates(a, b):
        x, y = a['worst_sampled_min_m'], b['worst_sampled_min_m']
        return all(x[l] <= y[l] for l in LIPS) and any(x[l] < y[l] for l in LIPS)
    baseline = summaries[DESIGN.index(ZERO)]
    return {'baseline': baseline, 'nondominated': [r for r in summaries if not any(
        dominates(other, r) for other in summaries)], 'improves_baseline': [r for r in summaries
        if dominates(r, baseline)], 'records': len(rows), 'physical_contact': 'UNKNOWN',
        'treatment_selected': False, 'physical_or_activity_acceptance': False}


def controls(p, w, b, raw):
    cases = [('BINDING', lambda x: x.update(blend_sha256='0'*64)),
             ('EPISTEMIC', lambda x: x.update(treatment_selected=True)),
             ('COVERAGE', lambda x: x['records'].pop()),
             ('COVERAGE', lambda x: x['records'].append(x['records'][0])),
             ('METRIC', lambda x: x['records'][0]['lips']['upper'].update(min_m=float('nan'))),
             ('SUMMARY', lambda x: x['summary'].reverse()),
             ('BASELINE', lambda x: next(r for r in x['records'] if r['factors']==[0,0,0])['lips']['upper'].update(min_m=0.0, max_m=0.0))]
    for expected, mutate in cases:
        candidate = copy.deepcopy(p)
        mutate(candidate)
        try:
            assess(candidate, w, b, raw)
        except ValueError as exc:
            require(str(exc) == expected, 'WRONG_REJECTION:'+str(exc))
        else:
            raise ValueError('CONTROL_ACCEPTED:'+expected)
    return len(cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    args = parser.parse_args()
    with zipfile.ZipFile(args.archive) as z:
        require(len(z.namelist()) == len(set(z.namelist())) and z.testzip() is None, 'ARCHIVE')
        b = z.read('synthetic_face_r03.blend')
        raw = z.read('evaluated_surface_observation.json')
        w = json.loads(raw)
        p = json.loads(z.read('bilateral_factor_screen.json'))
    result = assess(p, w, b, raw)
    result['controls_passed'] = controls(p, w, b, raw)
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
