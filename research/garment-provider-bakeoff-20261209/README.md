# Original synthetic garment donor RDT&E, three independent workcells

**Authority:** public numerical DLE [#650](https://github.com/SemperSupra/stable-character-pipeline/issues/650), subordinate to private wardrobe owner #113. This is donor research, not a second wardrobe controller, new asset admission, character fitting, production model, or release.

- **FormFabric** pinned at `nodemode-dev/formfabric@6f2bc5e477f7dbdeae3f6e63ca01156b8ab584f8`; source LICENSE Apache-2.0. Test actual standalone Python CLI catalog, size, text-to-pattern JSON and invalid-input refusal, without running its Rust cloth engine. Third-party dependencies and any sample assets require separate rights review.
- **FashionCraft** pinned at `opopina/fashioncraft@b9f9be7bf355fc027e6ee4cd750047cbc7cb304f`; source LICENSE MIT. Test actual no-GPU `fashioncraft-reference` headless 3-step CPU solver, finite summary/mesh and invalid threads. The source's MakeHuman bundled core claims CC0; do not generalize to third-party community assets or claim full dependency rights.
- **Go analytic negative control:** 72 frames of concentric cylinder-layer clearances, 24 independent morphology/thickness/spacing treatments, six intentional penetrations, five nonfinite/invalid hostile inputs, body-expansion/layer-order/zero-contact cases. This is a simple cross-sectional analytic witness, **NOT** arbitrary triangle collision, fabric dynamics or body/character fitting.

All CI uses isolated **free public** `ubuntu-24.04` runners, exact upstream commit checkout, no private assets or weights, no secrets, read-only checkout, no artifact uploads. Source code is not vendored or modified; Rust evaluation is upstream-only (no new Rust pipeline implementation).

Run local source-only controls: `cd research/garment-provider-bakeoff-20261209 && go test -count=1 -v ./... && go vet ./...`. See `.github/workflows/garment-provider-bakeoff-20261209.yml` for two independent native donor jobs and the Go control.

Acceptance requires terminal exact-head GHA receipts and adversarial checks. No CI run means **NOT RUN**, not PASS. Native donor smoke does not qualify 3D seam interchange, numerical cloth calibration, material properties, source-specific fit, continuous/self contact, privacy, interface parity or rights by asset. Keep the #912 high peak strain and #929 workflow admission blockers separate. Reconcile results to existing DLE #650 and private #113; no merge/release/housekeeping by this experiment.
