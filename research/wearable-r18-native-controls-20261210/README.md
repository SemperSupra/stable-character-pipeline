# R18 native controls

These experiments use original public geometry in checksum-verified Blender 5.2.5 LTS on local CPU. The [R18 numerical DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7584091550) records the observed results and first failures.

## Source and runtime

Run from the root of this checkout using Bash, Git and Python. Set `BLENDER` to the verified Linux executable. The official archive SHA-256 is `6a93f1316ea794dec3027129fbc05f48b368184be25a8f993dd0301a6020a204`. The tested executable SHA-256 is `aad8ce949a2e411cbf84eb993a68e2191b39a28a0f63c6dc9e1ca4f4a3a9fbd7`.

```bash
set -euo pipefail
scratch=$(mktemp -d)
cp research/wearable-r18-native-controls-20261210/*.py "$scratch/"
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

driver=research/garment-r11-native-body-anchor-20261210/native_body_anchor.py
sleeve=research/garment-r3-material-load-uv-contact-20261210/native_sleeve.py
copy_blob "$r11" "$driver" "$scratch/$driver" 270492a3e65e09878630c0e019624e3874294b16
copy_blob "$r11" "$sleeve" "$scratch/$sleeve" fdd960723710a76a6e7451e7a2a6d5c788ce6d3d
cd "$scratch"
```

## Run the native controls

```bash
"$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
    --python native_pair.py
"$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
    --python "$driver" -- 16 > original-first.log 2>&1
"$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
    --python betweenframes.py -- betweenframes-final.json
```

The native coupon writes `receipt.json`. The main 7×9 experiment uses a two-row clamp and retains the one-row comparison. Its singular-value check uses the observed repeat and two tail-window envelope on this fixture.

The subframe experiment writes `betweenframes-final.json`. The receipt distinguishes the live noninterference failure from the successful measured cache readback. The command exits zero when it reproduces the failure and the independent controls pass.

## Check the shape approximation

Generate `native-16.json` and `native-24.json` using the [R17 capture instructions](../wearable-r17-follow-on-20261210/README.md#capture-and-project-the-blender-fixture). Then run:

```bash
python -B polygon_section.py /path/to/native-16.json /path/to/native-24.json > section.json
```

The section comparator verifies a vertical polygonal prism and that sampled cloth stays within its height. It compares exact clipping against the native polygon with the mean-radius circle at integer frames. The small depth bound applies to the subgroup that the circle test marked as penetrating with nonpenetrating endpoint vertices. The sampled result does not qualify moving 3D surfaces.
