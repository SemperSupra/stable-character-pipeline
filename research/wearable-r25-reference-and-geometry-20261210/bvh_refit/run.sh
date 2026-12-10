#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
checkpoint=084b4be7fc4130d0c59de94c4dd120f8411d0fe6
r24=research/wearable-r24-measurement-and-adoption-20261210
r20=research/wearable-r20-solver-contact-render-20261210
test "$(git -C public rev-parse "$checkpoint^{commit}")" = "$checkpoint"

pin() {
    local source="$1" output="$2" git_blob="$3"
    git -C public show "$checkpoint:$source" > "$output"
    test "$(git hash-object "$output")" = "$git_blob"
}
pin "$r24/fixture.py" fixture_r24.py 40c0c4bc2d66917cf1f5593701924fcaf970a949
pin "$r24/swept_filter.cpp" swept_filter_r24.cpp ff279870f4fc965a00a8d4bb1c41efcf192c04be
pin "$r20/evaluate.py" evaluate_r20.py e73a16be454bb0821e705168883cc4da649a6caa
python3 -B fixture_r24.py stage
printf '%s\n' '019e0c763731bbbbf8d017e68e4d782df44c68fea03f3a80c05f635b400c00b1  fixture.txt' | sha256sum --check
python3 -B summarize.py stage
g++ -std=c++17 -O3 -DNDEBUG -Wall -Wextra -Wpedantic -Werror -fno-fast-math -ffp-contract=off refit_study.cpp -o refit_study
label="${1:-capture}"
cpu="${R25_CPU:-6}"
taskset -c "$cpu" ./refit_study fixture.txt "$label"
python3 -B summarize.py verify "$label"
sha256sum run.sh refit_study.cpp summarize.py fixture.txt "$label"-{native-anchor.txt,candidate-ids.txt,controls.txt,counts.tsv,timing.tsv,summary.json}
