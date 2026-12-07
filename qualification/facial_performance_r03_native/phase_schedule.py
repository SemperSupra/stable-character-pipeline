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
