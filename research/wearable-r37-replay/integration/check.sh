#!/usr/bin/env bash
# Stage the frozen R11 module away from the caller's sources. Reproduce the old
# false accepts separately, then run only the corrected package on real captures.
set -euo pipefail
dir="$(cd "$(dirname "$0")" && pwd)"
r11="$(cd "$1" && pwd)"
export DRAPE_EVIDENCE="$(cd "$2" && pwd)"
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off
test -s "$DRAPE_EVIDENCE/receipt.json"
r30="$dir/../../wearable-r30-direct-qualification-20261211/contract_test.go"
test "$(git hash-object "$r11/boundary/boundary.go")" = e6b71a3997a3d6027061a28e71033b9f50ecb817
test "$(git hash-object "$r11/go.mod")" = 9f3eae588597ce8167b1a0d7e3ca9c70d2a276a7
test "$(git hash-object "$r30")" = 3e7ee0858597845b8fc688e1d7dcf93264141944
stage="$(mktemp -d)"
trap 'rm -rf -- "$stage"' EXIT
mkdir "$stage/boundary" "$stage/historical"
cp "$r11/go.mod" "$stage"
cp "$r11/boundary/boundary.go" "$stage/boundary"
cp -R "$dir/timeline" "$stage"
cp "$r30" "$dir/timeline/testdata/r30_predecessor_test.go" "$stage/historical"
cd "$stage"
go version
if go test -count=1 -run '^TestR30RejectsPredecessor$' ./historical > red.log 2>&1; then
  echo "Historical fault unexpectedly absent" >&2
  exit 1
fi
cat red.log
test "$(grep -c 'accepted invalid predecessor' red.log)" = 5
go test -count=1 -cover -v ./timeline
go vet ./timeline
