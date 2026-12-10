# R17 follow-on experiments

Original public fixtures for the [numerical DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7583778625). The paired design checks additive identifiability and prescribed motion. The contact controls check bounded affine projected trajectories. The Blender replay captures the original cylinder and sleeve before testing a linear projected circle model.

## Stage exact inputs

Run from the root of this checkout using Bash, Git and Python. The design check used Python 3.12.10 and NumPy 2.5.4. The contact controls use the standard library. The native replay used headless Blender 5.2.5 LTS on Linux.

```bash
set -euo pipefail
scratch=$(mktemp -d)
cp research/wearable-r17-follow-on-20261210/*.py "$scratch/"
a=d9ca34a99f48439dc70bff4aaa0cc6f66bfaaa48
b=586488819fe88cb6c0f9d964b1aa7d932b6f05d9
native=d95ab9ad90094db7926d3e321fda2298aee5b7eb
git fetch --no-tags origin "$a" "$b" "$native"

copy_blob() {
    local ref="$1" source="$2" output="$3" expected="$4"
    mkdir -p "$(dirname "$output")"
    git show "$ref:$source" > "$output"
    test "$(git hash-object "$output")" = "$expected"
}

copy_blob "$a" research/wearable-r16-native-rebracket-20261210/target.py "$scratch/r16_target.py" e198a2321be6d9c0cf71432d602f05354f9a8e86
copy_blob "$a" research/wearable-r15-native-target-holdout-20261210/target.py "$scratch/r15_target.py" 18b648d2565222722ac71b736cb384dc6d91ee06
copy_blob "$a" research/native-cloth-coupled-holdout/holdout.py "$scratch/holdout.py" c99d406366a495c63da3f20735bc419ff6c99a92
copy_blob "$a" research/native-blender-sew-plane-20261209/coupon_directional.py "$scratch/coupon_directional.py" 4df5a38581e4e3cb1594a3c5255deb935e85725e

body=research/garment-r11-native-body-anchor-20261210/native_body_anchor.py
sleeve=research/garment-r3-material-load-uv-contact-20261210/native_sleeve.py
contact=research/wearable-r16-rational-equilibrium-energy-20261210/contact.py
copy_blob "$native" "$body" "$scratch/$body" 270492a3e65e09878630c0e019624e3874294b16
copy_blob "$native" "$sleeve" "$scratch/$sleeve" fdd960723710a76a6e7451e7a2a6d5c788ce6d3d
copy_blob "$b" "$contact" "$scratch/$contact" c76bce5496713dcb6598e47da642451bb576a5e3
cp "$scratch/$contact" "$scratch/contact.py"
cd "$scratch"

python -B design.py > design.json
python -B contact.py > exact-baseline.json
python -B run_uncertainty.py > bounded-contact.json
```

## Capture and project the Blender fixture

Verify the SHA-256 of the official Linux x64 archive against `6a93f1316ea794dec3027129fbc05f48b368184be25a8f993dd0301a6020a204`. Set `BLENDER` to the extracted executable and run in the scratch directory.

```bash
for n in 16 24; do
    "$BLENDER" --background --disable-autoexec --threads 2 --python-exit-code 12 \
        --python replay_r11.py -- capture "$n" "native-$n.json"
    python -B replay_r11.py project "native-$n.json" "projected-$n.json"
done
```

The native capture covers all 72 integer frames for each collision and visibility case. The replay treats measured endpoint coordinates and modeled circle radii as exact binary observations and interpolates between them. The circle uses the mean measured body radius. Projected clearance concerns the stated model and sample interval. The test does not bound interpolation error against the native solver, certify continuous 3D collision, or establish fit on a person.
