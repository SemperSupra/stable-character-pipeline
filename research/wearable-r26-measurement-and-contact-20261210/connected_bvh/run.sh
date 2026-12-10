#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
checkpoint=b8e0c49949eb809a5ac73f153b9f6278c6198279
path=research/wearable-r24-measurement-and-adoption-20261210/swept_filter.cpp
test "$(git -C public rev-parse "$checkpoint^{commit}")" = "$checkpoint"
git -C public show "$checkpoint:$path" > swept_filter_r24.cpp
test "$(git hash-object swept_filter_r24.cpp)" = ff279870f4fc965a00a8d4bb1c41efcf192c04be
python3 -B verify.py stage
g++ -std=c++17 -O3 -DNDEBUG -Wall -Wextra -Wpedantic -Werror -fno-fast-math -ffp-contract=off connected.cpp -o connected
label="${1:-capture}"
cpu="${R26_CPU:-6}"
taskset -c "$cpu" ./connected "$label"
python3 -B verify.py audit "$label"
sha256sum run.sh connected.cpp verify.py "$label"-{topology.tsv,positions.tsv,candidates.bin,controls.txt,counts.tsv,timing.tsv,summary.json}
