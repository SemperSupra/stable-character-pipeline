#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
checkpoint=77e4e4b0482f67d61e800e01ff89ecccb13b5d3c
sources=research/wearable-r20-solver-contact-render-20261210
test "$(git -C public rev-parse "$checkpoint^{commit}")" = "$checkpoint"
git -C public show "$checkpoint:$sources/evaluate.py" > evaluate_r20.py
git -C public show "$checkpoint:$sources/probe.cpp" > probe_r20.cpp
test "$(git hash-object evaluate_r20.py)" = a60cae96c8ca0f43e9efe161b300f0d9a8dd2a63
test "$(git hash-object probe_r20.cpp)" = 8d6459719a2e500d88d7f017e8e6219ab7da9aa3
python3 -B fixture.py stage
g++ -std=c++17 -O3 -DNDEBUG -Wall -Wextra -Wpedantic -Werror -fno-fast-math -ffp-contract=off swept_filter.cpp -o swept_filter
label="${1:-capture}"
cpu="${R24_CPU:-6}"
taskset -c "$cpu" ./swept_filter fixture.txt "$label"
python3 -B fixture.py verify "$label"
sha256sum run.sh fixture.py swept_filter.cpp fixture.txt "$label"-{candidate-ids.txt,controls.txt,counts.tsv,timing.tsv,summary.json}
