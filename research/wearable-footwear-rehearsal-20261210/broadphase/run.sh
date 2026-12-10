#!/usr/bin/env bash
set -euo pipefail

test "$#" -eq 2
geometry=$(realpath -- "$1")
label="$2"
[[ "$label" =~ ^[[:alnum:]_][[:alnum:]_.-]*$ ]]
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
checkpoint=8ce1a98d280a7fda407ea833f575e7e8fbf4fa52
source=research/wearable-r24-measurement-and-adoption-20261210/swept_filter.cpp
test "$(git -C public rev-parse "$checkpoint^{commit}")" = "$checkpoint"
git -C public show "$checkpoint:$source" > swept_filter_r24.cpp
test "$(git hash-object swept_filter_r24.cpp)" = ff279870f4fc965a00a8d4bb1c41efcf192c04be
python3 -B geometry.py stage "$geometry" "$label"
g++ -std=c++17 -O3 -DNDEBUG -Wall -Wextra -Wpedantic -Werror -fno-fast-math -ffp-contract=off footwear.cpp -o footwear
taskset -c "${FOOTWEAR_CPU:-6}" ./footwear "$label-input.txt" "$label"
python3 -B geometry.py audit "$geometry" "$label"
sha256sum run.sh footwear.cpp geometry.py "$label"-{input.txt,candidate-ids.tsv,counts.tsv,controls.txt,timing.tsv,summary.json}
