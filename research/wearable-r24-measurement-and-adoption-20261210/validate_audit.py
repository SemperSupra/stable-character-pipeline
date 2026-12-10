"""Exercise the full R20 audit with the independent parser review's controls."""
from collections import Counter
import importlib.util
import json
from pathlib import Path
import sys
import tempfile


NATIVE_LABEL = "native:0-1:0:ee:0:0"
CLEAR = ("1", "1", "0", "inf", "1e-6", "0")
PRUNED = ("0", "0", "0", "inf", "1e-6", "0")
POSSIBLE = ("1", "1", "1", "0.5", "1e-6", "0")
ABOVE_TARGET = ("1", "1", "0", "inf", "2e-6", "0")


def altered(base, column, value):
    fields = list(base)
    fields[column] = value
    return tuple(fields)


def matrix(overflow_case):
    fixtures = {
        "valid": {
            "clear": CLEAR,
            "pruned": PRUNED,
            "possible": POSSIBLE,
            "above_target": ABOVE_TARGET,
        },
        "existing_reject": {
            "finite_clear_time": altered(CLEAR, 3, "0.3"),
            "shrinking_padding": altered(CLEAR, 1, "0"),
            "nan_possible_time": altered(POSSIBLE, 3, "nan"),
        },
        "malformed": {
            "candidate_2": altered(CLEAR, 0, "2"),
            "padded_empty": altered(PRUNED, 1, ""),
            "possible_2": altered(CLEAR, 2, "2"),
            "possible_false": altered(CLEAR, 2, "false"),
            "negative_infinity_clear_time": altered(CLEAR, 3, "-inf"),
            "nan_achieved": altered(CLEAR, 4, "nan"),
            "infinite_achieved": altered(CLEAR, 4, "inf"),
            "negative_achieved": altered(CLEAR, 4, "-1e-6"),
            "zero_achieved": altered(CLEAR, 4, "0"),
            "nan_error": altered(CLEAR, 5, "nan"),
            "infinite_error": altered(CLEAR, 5, "inf"),
            "negative_error": altered(CLEAR, 5, "-1e-6"),
        },
    }
    if overflow_case:
        fixtures["wire_overflow"] = {"overflow_as_clear_time": altered(CLEAR, 3, "1e999")}
    return fixtures


def verify(module_path, overflow_case):
    spec = importlib.util.spec_from_file_location("r20_audit", module_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    case = module.Case(NATIVE_LABEL, "ee", (), tolerance=1e-6)
    module.all_cases = lambda _: iter((case,))
    outcomes = {}
    counts = {}
    failures = []
    with tempfile.TemporaryDirectory(prefix="r24-audit-", dir=module_path.parent) as scratch:
        path = Path(scratch) / "one.tsv"
        for group, fixtures in matrix(overflow_case).items():
            counts[group] = Counter()
            for name, fields in fixtures.items():
                row = (NATIVE_LABEL, "ee", *fields)
                path.write_text(chr(9).join(row) + chr(10), encoding="ascii")
                try:
                    evidence = module.audit(path, None)
                    json.dumps(evidence, allow_nan=False)
                except (RuntimeError, ValueError) as error:
                    counts[group]["rejected"] += 1
                    outcomes[name] = dict(outcome="rejected", message=str(error))
                    if group == "valid":
                        failures.append(name)
                    continue

                stats = evidence["counts"]["native_all"]
                counts[group]["accepted"] += 1
                outcomes[name] = dict(
                    outcome="accepted", audit_failures=len(evidence["failures"]),
                    candidate=stats["candidate"], padded_candidate=stats["padded_candidate"],
                    possible=stats["possible"], precision_above_target=stats["precision_above_target"],
                )
                if group != "valid" or evidence["failures"]:
                    failures.append(name)
                elif (
                    stats["queries"] != 1
                    or stats["candidate"] != (fields[0] == "1")
                    or stats["padded_candidate"] != (fields[1] == "1")
                    or stats["possible"] != (fields[2] == "1")
                    or stats["precision_above_target"] != (name == "above_target")
                ):
                    failures.append(name)
    print(json.dumps(dict(counts=counts, failures=failures, outcomes=outcomes), sort_keys=True))
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(verify(Path(sys.argv[1]).resolve(), "--overflow" in sys.argv[2:]))
