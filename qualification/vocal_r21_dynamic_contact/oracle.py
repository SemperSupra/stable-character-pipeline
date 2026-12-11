#!/usr/bin/env python3
"""Separate independent policy/structural critic for original-source BVH evidence.
The BVH geometry measurements are an *observational* proxy, not tissue contact.
"""
if not __debug__:
    raise RuntimeError('optimized Python disables R21-A proxy intersection evidence checks')
import copy
import hashlib
import json
import math
from pathlib import Path
import sys

SHA = 'c610b197e8a4e7c1968c17aa20a704e149153fc9b7e16c370fd7e7945e2afb7a'
PARTS = ('R03_UpperLip', 'R03_LowerLip', 'R03_UpperTeeth', 'R03_Tongue', 'R03_Straw', 'R03_Cup', 'R03_Jaw')
TARGETS = PARTS[1:]


def check(good, reason):
    if not good:
        raise AssertionError(reason)


def bbox_distance(a, b):
    return max(abs(x - y) for x, y in zip(a, b))


def policy(r):
    check(r['schema'] == 'vocal_r21_native_dynamic_proxy_contact.v0' and r['status'] == 'MEASURED_PROXY_BVH_ONLY', 'STATUS')
    check(r['source_fixture_sha256'] == SHA and r['actor'] == 'fictional_actor_a'
          and r['rights'] == 'ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC', 'SOURCE')
    check(r['anatomy'] == 'UNVERIFIED' and r['material'] == 'UNMEASURED'
          and r['contact'] == 'UNKNOWN' and r['airway_pressure_flow'] == 'UNMEASURED', 'BIOLOGY_FALSE_POSITIVE')
    check(type(r['sample_rate_hz']) is int and r['sample_rate_hz'] == 48000
          and type(r['fps_num']) is int and r['fps_num'] == 24 and type(r['fps_den']) is int and r['fps_den'] == 1, 'CLOCK')
    check(tuple(r['parts']) == PARTS and tuple(r['pairs']) == TARGETS, 'COMPONENTS')
    check(len(r['original']) == len(r['derived']) == 48, 'FRAMES')
    total = {'original': 0, 'derived': 0, 'new_overlap_cells': 0, 'removed_overlap_cells': 0}
    near_new = 0
    for i, (src, dst) in enumerate(zip(r['original'], r['derived'])):
        check(type(src['frame']) is int and src['frame'] == dst['frame'] == i + 1, 'FRAME_ID')
        check(type(src['source_sample_index']) is int and type(dst['source_sample_index']) is int
              and src['source_sample_index'] == dst['source_sample_index'] == i*2000, 'PCM_SAMPLE_CLOCK')
        check(math.isfinite(src['purse']) and 0 <= src['purse'] <= 1 and abs(src['purse']-dst['purse']) < 1e-6, 'SHAPE_TIMING')
        check(src['volume_key'] is None and type(dst['volume_key']) is float and math.isfinite(dst['volume_key']), 'DIFFERENT_SOURCE_MODEL')
        for name in PARTS:
            a = src['parts'][name]; b = dst['parts'][name]
            check(type(a['vertex_count']) is int and type(b['vertex_count']) is int
                  and a['vertex_count'] >= 4 and a['vertex_count'] == b['vertex_count']
                  and a['triangle_count'] == b['triangle_count'] and a['triangle_count'] >= 4, 'TOPOLOGY')
            check(len(a['bbox']) == len(b['bbox']) == 6 and all(type(x) is float and math.isfinite(x) for x in a['bbox']+b['bbox']), 'FINITE_BBOX')
            check(all(a['bbox'][j] <= a['bbox'][j+1] for j in (0,2,4)), 'SOURCE_BOUNDS')
            check(all(b['bbox'][j] <= b['bbox'][j+1] for j in (0,2,4)), 'DERIVED_BOUNDS')
            if name != 'R03_UpperLip':
                check(bbox_distance(a['bbox'], b['bbox']) < 1e-5, 'UNRELATED_COMPONENT_MOVED_'+name)
        check(len(src['pairs']) == len(dst['pairs']) == len(TARGETS), 'PAIR_COUNT')
        for j, name in enumerate(TARGETS):
            x, y = src['pairs'][j], dst['pairs'][j]
            check(x['other'] == y['other'] == name, 'PAIR_IDENTITY')
            check(type(x['triangle_intersection_pairs']) is int and type(y['triangle_intersection_pairs']) is int
                  and 0 <= x['triangle_intersection_pairs'] < 40000 and 0 <= y['triangle_intersection_pairs'] < 40000, 'TRIANGLE_PAIR_NUMBER')
            check(x['target_triangle_count'] == src['parts']['R03_UpperLip']['triangle_count']
                  and y['target_triangle_count'] == dst['parts']['R03_UpperLip']['triangle_count']
                  and x['other_triangle_count'] == src['parts'][name]['triangle_count']
                  and y['other_triangle_count'] == dst['parts'][name]['triangle_count'], 'PAIR_TOPOLOGY')
            check(type(x['sampled_min_vertex_surface_distance']) is float
                  and type(y['sampled_min_vertex_surface_distance']) is float
                  and math.isfinite(x['sampled_min_vertex_surface_distance'])
                  and math.isfinite(y['sampled_min_vertex_surface_distance'])
                  and x['sampled_min_vertex_surface_distance'] >= 0
                  and y['sampled_min_vertex_surface_distance'] >= 0, 'DISTANCE_METRIC')
            total['original'] += x['triangle_intersection_pairs']
            total['derived'] += y['triangle_intersection_pairs']
            if y['triangle_intersection_pairs'] > 0 and x['triangle_intersection_pairs'] == 0:
                total['new_overlap_cells'] += 1
            if x['triangle_intersection_pairs'] > 0 and y['triangle_intersection_pairs'] == 0:
                total['removed_overlap_cells'] += 1
            if y['sampled_min_vertex_surface_distance'] < x['sampled_min_vertex_surface_distance'] - 0.001:
                near_new += 1
    return {'native_frames': 48, 'compared_source_pairs': 48*len(TARGETS),
            'source_triangle_pair_intersections': total['original'],
            'derived_triangle_pair_intersections': total['derived'],
            'new_intersection_cells': total['new_overlap_cells'],
            'removed_intersection_cells': total['removed_overlap_cells'],
            'proximity_cells_closer_by_0p001_world_units': near_new,
            'contact_status': 'HOLD_PROXY_BVH_INTERSECTIONS_NOT_PHYSICAL_CONTACT',
            'collision_free': 'UNVERIFIED'}


def mutate_checks(r):
    mutants = [
        ('false_source', lambda x: x.__setitem__('source_fixture_sha256', '0'*64)),
        ('false_actor', lambda x: x.__setitem__('actor', 'alpha')),
        ('false_anatomy', lambda x: x.__setitem__('anatomy', 'VERIFIED')),
        ('false_contact', lambda x: x.__setitem__('contact', 'CERTIFIED')),
        ('missing_pair', lambda x: x['derived'][7]['pairs'].pop()),
        ('false_time', lambda x: x['derived'][5].__setitem__('source_sample_index', 10001)),
        ('bool_time', lambda x: x['original'][0].__setitem__('source_sample_index', False)),
        ('moved_cup', lambda x: x['derived'][10]['parts']['R03_Cup']['bbox'].__setitem__(0, x['derived'][10]['parts']['R03_Cup']['bbox'][0]+0.1)),
        ('nan_distance', lambda x: x['derived'][10]['pairs'][0].__setitem__('sampled_min_vertex_surface_distance', float('nan'))),
        ('fake_intersection', lambda x: x['original'][10]['pairs'][0].__setitem__('triangle_intersection_pairs', -1)),
    ]
    for name, effect in mutants:
        x = copy.deepcopy(r)
        effect(x)
        try: policy(x)
        except AssertionError: pass
        else: raise AssertionError('MUTANT_FALSE_PASS_'+name)
    return len(mutants)


def main():
    if len(sys.argv) != 4:
        raise SystemExit('usage: oracle.py <native-contact.json> <original.blend> <derived.blend>')
    path, original, derived = map(Path, sys.argv[1:])
    r = json.loads(path.read_text())
    check(r['original_blend_sha256'] == hashlib.sha256(original.read_bytes()).hexdigest()
          and r['derived_blend_sha256'] == hashlib.sha256(derived.read_bytes()).hexdigest(), 'SOURCE_BLEND_BYTES')
    report = policy(r)
    report['mutants_rejected'] = mutate_checks(r)
    report['schema'] = 'vocal_r21_dynamic_contact_readback.v0'
    print('PASS_R21_A_NATIVE_PROXY_BVH_POLICY', json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    main()
