# R19 clock and sensitivity refinement

Run from the root of this checkout using Bash, Git and Python. Set `BLENDER` to the verified Linux Blender 5.2.5 LTS executable. The [R18 runtime and checksums](../wearable-r18-native-controls-20261210/README.md#source-and-runtime) remain in force. See the [R19 numerical DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7584364714) for the observed results.

## Stage original sources

```bash
set -euo pipefail
scratch=$(mktemp -d)
cp research/wearable-r19-clock-refinement-20261210/*.py "$scratch/"
r18=64d4c488985f4b22ad17a3e6eeaccf5466aeb54c
coupon=d9ca34a99f48439dc70bff4aaa0cc6f66bfaaa48
r11=d95ab9ad90094db7926d3e321fda2298aee5b7eb
git fetch --no-tags origin "$coupon" "$r11"

copy_blob() {
    local ref="$1" source="$2" output="$3" expected="$4"
    mkdir -p "$(dirname "$output")"
    git show "$ref:$source" > "$output"
    test "$(git hash-object "$output")" = "$expected"
}

base=research/native-blender-sew-plane-20261209
copy_blob "$coupon" "$base/coupon.py" "$scratch/coupon.py" 81b891ae25d61068afca8ad6f563786e24a615e0
copy_blob "$coupon" "$base/coupon_directional.py" "$scratch/coupon_directional.py" 4df5a38581e4e3cb1594a3c5255deb935e85725e
copy_blob "$coupon" "$base/screen.py" "$scratch/screen.py" 7ce72b04fa1088b698ed7bcbc81fbbe8815486b9

prior=research/wearable-r18-native-controls-20261210
copy_blob "$r18" "$prior/native_pair.py" "$scratch/native_pair.py" 0d5c880ae5a19892d25c02dbda06793c87762c9d
copy_blob "$r18" "$prior/betweenframes.py" "$scratch/betweenframes_r18.py" 9cb6ea760fa0bbf2968c9f13c9c9720111b926a6
git show "$r18:$prior/polygon_section.py" > "$scratch/polygon_section.py"
test "$(sha256sum "$scratch/polygon_section.py" | cut -d' ' -f1)" = 12017a2eb4f16ed5e63e0269a1afc1f8accc12d3e956782199fd0b229dcade90

driver=research/garment-r11-native-body-anchor-20261210/native_body_anchor.py
sleeve=research/garment-r3-material-load-uv-contact-20261210/native_sleeve.py
copy_blob "$r11" "$driver" "$scratch/$driver" 270492a3e65e09878630c0e019624e3874294b16
copy_blob "$r11" "$sleeve" "$scratch/$sleeve" fdd960723710a76a6e7451e7a2a6d5c788ce6d3d
cd "$scratch"

native() {
    "$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 --python "$@"
}
```

## Execute and compare

```bash
# Coupon, with a freshly reproduced historical receipt
native native_pair.py
mv receipt.json r18_receipt.json
native small_bracket.py

# Sleeve, with a freshly reproduced baseline and frozen playback
native "$driver" -- 16 > original-verified.log 2>&1
cp original-verified.log original-first.log
native betweenframes_r18.py -- betweenframes-final.json
native clock.py -- clock-final
python3 -B verify_clock.py clock-final-summary.json clock-final-positions.json
python3 -B clock_sections.py clock-final-positions.json polygon_section.py > sections.json

# Solver-clock control without contact
native ballistic_clock.py -- ballistic-final.json
```

The coupon separates bracket-width effects from observation-window effects using matched baseline prefixes. Its full-horizon uncertainty result remains a separate control. The sleeve advances fresh integer caches with the same render duration and modeled solver clock. Keeping quality fixed changes the numerical step size across clocks. Polygon results score sampled edges against the same evaluated body section. None of these comparisons bounds the continuous cloth trajectory.
