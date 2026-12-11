"""N03D-G R1 source-only temporal diagnostic composition, not a physical acceptance gate.

This additive screen is deliberate, bounded and non-promoting. Its exact sample
period, full-edge speed and fixed sample count apply to the current *synthetic*
143@24 fixture. Do not equate this evidence with source-native 360@60 control,
shoe support geometry, anatomical truth or continuous collision detection.
"""

import math
from gate import SIDES, decide

SCHEMA = 'scp.n03d-g.source-only-temporal-screen.v1'


def inspect(obs, *, expected_hz=24, expected_count=143, max_edge_mps=5.0):
    """Return typed diagnostic result retaining the original narrow verdict.

    This is NOT a source-frame/phase admission contract. Subframe and material
    point requirements cannot be inferred from centroid 24Hz samples.
    """
    if type(expected_hz) is not int or expected_hz <= 0:
        raise ValueError('INVALID_SYNTHETIC_CLOCK_PLAN')
    if type(expected_count) is not int or expected_count < 2:
        raise ValueError('INVALID_SYNTHETIC_SAMPLE_COUNT')
    if type(max_edge_mps) not in (int, float) or not math.isfinite(max_edge_mps) or max_edge_mps <= 0:
        raise ValueError('INVALID_SYNTHETIC_EDGE_SCREEN')
    base = decide(obs)
    screen_reasons = set()
    partitions = []
    for actor in obs['actors']:
        for side in SIDES:
            points = actor['sides'][side]['samples']
            clock_ok = len(points) == expected_count and all(
                abs((p['t_s'] - points[0]['t_s']) - i / expected_hz) <= 1e-8
                for i, p in enumerate(points)
            )
            if not clock_ok:
                screen_reasons.add('CLOCK_GRID_NOT_SOURCE_PLAN_24HZ')
            speeds = [
                math.hypot(b['xy_m'][0] - a['xy_m'][0],
                           b['xy_m'][1] - a['xy_m'][1]) / (b['t_s'] - a['t_s'])
                for a, b in zip(points, points[1:])
            ]
            max_observed_speed = max(speeds)
            if not math.isfinite(max_observed_speed) or max_observed_speed > max_edge_mps:
                screen_reasons.add('ALL_PHASE_EDGE_SPEED_GT_SYNTHETIC_SCREEN')
            partitions.append({
                'actor': actor['actor'],
                'side_partition': side,
                'clock_grid_exact': clock_ok,
                'max_observed_all_edge_speed_mps': max_observed_speed,
            })
    issues = sorted(screen_reasons)
    return {
        'schema': SCHEMA,
        'status': ('HOLD_NARROW' if not base['contact_metrics_pass_narrow'] else
                   'REJECT_DIAGNOSTIC' if issues else 'PASS_STRUCTURAL_ONLY'),
        'upstream_status': base['status'],
        'upstream_fail_reasons': base['fail_reasons'],
        'source_only_screen_reasons': issues,
        'source_only_partitions': partitions,
        'source_frame_phase_verified': False,
        'native_shoe_material_support_verified': False,
        'subframe_collision_verified': False,
        'actual_ground_force_verified': False,
        'physical_gait_accepted': False,
        'mvp_accepted': False,
        'release_authorized': False,
    }
