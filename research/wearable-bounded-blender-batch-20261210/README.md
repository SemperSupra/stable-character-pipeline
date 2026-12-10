# Bounded public Blender batches

The [owning DLE](https://github.com/SemperSupra/stable-character-pipeline/issues/650#issuecomment-7588057231) records exact source, measurements and failures. The tests use complete original R11 cloth cases with verified Blender 5.2.5 build `5f2fd03c4701`. Their outputs stay in local scratch.

## Runner and process lifetimes

A standard public Actions job gets a fresh runner. Inside one job, stage and verify Blender and the approved public inputs once. Run the predeclared cases with separate scratch outputs, case and job budgets, and receipt validation. Group small cases to amortize setup. Use matrix jobs for larger independent cases. A dependency cache can make later jobs start faster. It carries files and has its own lifecycle. Let the active job finish when its bounded batch completes. Queue subsequent batches as new runs. [Runner lifecycle](https://docs.github.com/en/actions/how-tos/manage-runners/github-hosted-runners/use-github-hosted-runners) · [Dependency caching](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching) · [Actions terms](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features#actions)

Reuse of a warmed runner and reuse of a Blender process have different effects. A fresh Blender child can share the staged binary and original input bytes while getting an isolated process and its own complete simulation cache. A persistent Blender process needs demonstrated state isolation and a stop rule after failures. Preserve time order within each bake under either model.

## Managed rendering

Flamenco is Blender Studio's render manager. Its Manager distributes tasks to Workers. The built-in Blender render jobs support frame ranges and chunks, and mixed-platform paths can be mapped via variables. Use shared storage reachable by the Manager and Workers and bind the actual Blender build and source data. Keep protected data authority and physical simulation acceptance in the existing project DLE and operator path. For stateful cloth, prepare a full validated bake before distributing independent render frames. [Blender Studio setup](https://studio.blender.org/tools/studio-setup/flamenco_setup) · [Built-in job types](https://flamenco.blender.org/usage/job-types/builtin/) · [Shared storage](https://flamenco.blender.org/usage/shared-storage/)

Keep the [existing one-case canary](../wearable-long-runs-20261210/README.md#standard-public-actions-canary) as the first hosted check. Expand to a short fixed list only within an admitted workflow assignment and after the one-case receipt is reconciled. A long-lived render queue belongs on a separately admitted worker venue with explicitly scoped inputs and storage. This source checkpoint changes no workflow or managed service.


## Rehearse a prepared job

Use a public Git clone containing `340e2f7bebd5a7d8b1a840a84bcec53ff3e25775`. Set `BLENDER` to the verified Linux binary. From this directory, choose an available Linux CPU and use a new scratch output. The rehearsal builds fresh independent references, runs the fixed n16/n24 batch from one prepared venue, and independently audits each case. Its deliberate negative controls cover a case failure, a child deadline and missing evidence.

```bash
scratch=$(mktemp -d)
python3 -B batch.py --repo "$(git rev-parse --show-toplevel)" \
  --blender "$BLENDER" --cpu 6 --out "$scratch/prepared-job"
```

The local test measures verification and staging of a Blender executable already present. The hosted canary measures actual acquisition separately. The test case and batch deadlines are part of the receipt. An incomplete case stays outside the successful output census.

## Test reuse of a Blender process

Use the [previous pinned thread measurement](../wearable-long-runs-20261210/README.md#local-thread-measurement) to stage `bench_threads.py` and regenerate its exact n16/n24 geometry and scalar references in scratch. That recipe names the reference directory `timings`. Copy `reuse_r11.py` beside the staged `bench_threads.py` while retaining the same R11/R3 input paths. Choose two permitted CPU IDs on different reported cores.

```bash
cp reuse_r11.py "$scratch/"
python3 -B "$scratch/reuse_r11.py" --blender "$BLENDER" \
  --prior "$scratch/timings" --cpus 0,2 --out "$scratch/reuse"
```

The replay tests both resolution orders in fresh and reused processes. It aborts a chronological case in a disposable process and verifies that the partial cache cannot become a successful receipt. A deliberately persistent callback is used to distinguish resetting the scene from clearing process state. The wrapped Blender process explicitly removes the known injected callback before the recovery fixture. Use fresh child processes for general batches.
