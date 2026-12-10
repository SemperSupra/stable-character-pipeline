# Placement and replay of public wearable long runs

This workcell covers original public fixtures. The [owning DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7587466452) records placements, measured results, commands and first failures. Local probes use the pinned public footwear rehearsal and the original R11 cloth fixture. Keep Blender caches and generated working files in scratch.

## Standard public Actions canary

Standard `ubuntu-24.04` public GitHub-hosted runners offer four vCPUs, 16 GB RAM and 14 GB SSD. The hosted per-job execution limit is six hours. Per-job capacity differs from aggregate matrix throughput. Compare reproducibility, job duration and setup overhead before attributing a speedup to the provider. [Standard runner specs](https://docs.github.com/en/actions/reference/runners/github-hosted-runners#standard-github-hosted-runners-for-public-repositories) · [Billing](https://docs.github.com/en/actions/concepts/billing-and-usage#about-billing-for-github-actions) · [Execution limits](https://docs.github.com/en/actions/reference/limits)

The existing [R11 public run](https://github.com/SemperSupra/stable-character-pipeline/actions/runs/48508102634) used `ubuntu-24.04` to acquire Blender once and replay independent n16 and n24 cloth cases. Both completed at head `d95ab9ad90094db7926d3e321fda2298aee5b7eb`. Its workflow binds the PR head and the R11 source paths. A new workload needs its own qualified target and assignment through the existing operator path.

The first canary is one public original n16 run at two Blender threads, with acquisition, setup and execution timed separately. The source reference is `d95ab9ad90094db7926d3e321fda2298aee5b7eb`, with script `research/garment-r11-native-body-anchor-20261210/native_body_anchor.py` and original sleeve blob `fdd960723710a76a6e7451e7a2a6d5c788ce6d3d`. The official Linux x64 archive SHA-256 is `6a93f1316ea794dec3027129fbc05f48b368184be25a8f993dd0301a6020a204`. Return the exact checkout, Blender build, observed thread budget, frame and case census, timing and first failure if present. Standard public CPU only, one job, an 18-minute cap matching the observed worker, original public inputs and a bounded receipt. Return the native run ID to the DLE before expanding to an independent n24 case or contact shards. [Existing Blender release checksums](https://download.blender.org/release/Blender5.2/blender-5.2.5.sha256)

Long cloth simulations divide by complete independent cases. Each case must advance its own frame and cache history. Long affine contact audits can use independent sections of a fixed request census, with exact coverage at the join and a restart budget tied to that immutable input. Placements for protected scenes and sources require the existing sovereign admission, custody and acceptance path.


## Local thread measurement

From this directory, stage the exact two public R11/R3 sources beside the probe. Fetch the pinned R11 revision into the local public Git clone first if needed. Set `BLENDER` to the verified Linux 5.2.5 build. The probe checks the exact source blobs, binary, frame census and physical-core affinity.

```bash
scratch=$(mktemp -d)
pin=d95ab9ad90094db7926d3e321fda2298aee5b7eb
cp bench_threads.py "$scratch/"
for path in research/garment-r11-native-body-anchor-20261210/native_body_anchor.py \
  research/garment-r3-material-load-uv-contact-20261210/native_sleeve.py; do
  mkdir -p "$scratch/$(dirname "$path")"
  git show "$pin:$path" > "$scratch/$path"
done
python3 -B "$scratch/bench_threads.py" --blender "$BLENDER" --cpus 0,2,4,6 --out "$scratch/timings"
```

Choose four available Linux CPU IDs with distinct reported core sibling groups. Preserve process startup and all chronological frames in the measurement. Receipt equality is checked within each geometry resolution.

## Artifact format and verification

First reproduce the [public footwear affine receipts](../wearable-footwear-rehearsal-20261210/README.md#audit-the-complete-affine-comparator-census) and set `AFFINE_DIR` to the directory containing `queries.txt`, `results.tsv` and `narrow-summary.json` whose raw queries and replies match the frozen rehearsal. The benchmark checks the two exact raw files and binds their hashes through the summary. Independently generated summaries can differ in their scene and timing dependencies. It uses standard GNU tar, gzip and xz. Run in spare CPU time and keep the archives local.

```bash
scratch=$(mktemp -d)
python3 -B artifacts.py --input "$AFFINE_DIR" --out "$scratch"
```

The timed comparisons use one compressor thread and count archive creation, integrity and verified restore separately. For equivalent input bytes, deterministic ustar with xz level 1 used the fewest transfer bytes. Prefer small digest-bearing receipts and independently reconstructible inputs when complete raw output transfer is unnecessary. A recipient can verify the exact archive and every restored file before using the data.

## Sharded affine replay and recovery

Use `AFFINE_DIR` from the exact published rehearsal and set `PROBE` to the pinned R20 executable. The staging step verifies the existing all-pairs oracle and registers four contiguous request ranges. Each covers two consecutive time windows on both sides. The join independently consumes the full oracle in the original row order. This experiment qualifies the frozen input and output, while a different fixture needs separate pins and a complete acceptance oracle.

```bash
scratch=$(mktemp -d)
work="$scratch/work"
python3 -B shard.py stage "$work" "$AFFINE_DIR/queries.txt" "$AFFINE_DIR/results.tsv" "$PROBE"
python3 -B shard.py run "$work" replay "$PROBE" --workers 2 --cpus 6,2 --attempt initial
python3 -B shard.py join "$work" replay "$AFFINE_DIR/results.tsv" --label full
```

Choose two available CPUs on different cores, or use one worker with one CPU. Staging and joining add overhead, and output verification remains part of the end-to-end time. A warm restart verifies existing results and runs missing shards. Broken bytes require explicit `--repair` and a fresh attempt label. Jobs on separate runners need independent scratch directories and a verified join of all four outputs.

To reproduce the fault evidence, use a completed, expendable scratch run with its own copied result files. The exercise deliberately removes and alters result shards, verifies rejection, and restores them by rerunning only the affected shards.

```bash
python3 -B exercise.py "$work" replay "$AFFINE_DIR/results.tsv" "$PROBE" --cpu 6
```
