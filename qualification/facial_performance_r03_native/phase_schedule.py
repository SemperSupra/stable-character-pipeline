"""Original synthetic prop schedule, NOT physical contact or measured activity."""
def prop_bounds(fixture):
    if (fixture["rights"] != "ORIGINAL_SELF_AUTHORED_PUBLIC_SYNTHETIC"
        or fixture["audio_hz"] != 48000 or fixture["duration_samples"] != 96000):
        raise ValueError("PROP_SOURCE")
    keys = [(p, a) for p in ("approach", "retreat") for a in ("start", "end")]
    found = {}
    for row in fixture["observations"]:
        key = (row["phase"], row["anchor"])
        if key not in keys or row["modality"] != "video" or row["origin"] != "source_annotated":
            continue
        sample = row["sample"]
        if key in found or type(sample) is not int or sample % 2000 or not 0 <= sample < 96000:
            raise ValueError("PROP_ANCHOR")
        found[key] = sample
    if set(found) != set(keys):
        raise ValueError("PROP_MISSING")
    bounds = tuple(found[k] for k in keys)
    if not bounds[0] < bounds[1] <= bounds[2] < bounds[3]:
        raise ValueError("PROP_ORDER")
    return bounds

def prop_fraction(sample, bounds):
    a, b, c, d = bounds
    if sample <= a or sample >= d:
        return 0.0
    if sample < b:
        return (sample-a)/(b-a)
    if sample <= c:
        return 1.0
    return (d-sample)/(d-c)


def lip_bounds(fixture):
    """Authored proxy target only; inferred sip/swallow cannot drive this schedule."""
    approach_start, approach_end, retreat_start, _ = prop_bounds(fixture)
    if fixture.get("schema") != "scp.face_activity_evidence.v0":
        raise ValueError("LIP_SCHEMA")
    wanted = {("video", "start"), ("image", "inside"), ("video", "end")}
    found = {}
    for row in fixture["observations"]:
        key = (row["modality"], row["anchor"])
        if row["phase"] != "lip_seal" or row["origin"] != "source_annotated" or key not in wanted:
            continue
        sample = row["sample"]
        if key in found or type(sample) is not int or sample % 2000 or not 0 <= sample < 96000:
            raise ValueError("LIP_ANCHOR")
        found[key] = sample
    if set(found) != wanted:
        raise ValueError("LIP_MISSING")
    start, inside, end = (found[k] for k in (("video","start"),("image","inside"),("video","end")))
    if not approach_end <= start < inside < end < retreat_start:
        raise ValueError("LIP_ORDER")
    return start, inside, end, retreat_start

def lip_fraction(sample, bounds):
    """Ramp to authored inside anchor, hold to end, assumed release to retreat."""
    a, b, c, d = bounds
    if sample <= a or sample >= d:
        return 0.0
    if sample < b:
        return (sample-a)/(b-a)
    if sample <= c:
        return 1.0
    return (d-sample)/(d-c)
