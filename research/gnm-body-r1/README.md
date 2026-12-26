# GNM Body R1 — isolate the challenger before transfer

Owner numerical research #650. No incumbent source modification. Upstream code revision 69a73d4e70c0daacdb2af9e71cc8e52260868781; provider model repository google/gnm-v4 release commit prefix a834c08 (resolved to full commit in runner before download). Official model SHA256 manifest checked before loading. Apache 2.0 upstream code/model card. No private subjects, no generated meshes/model weights published, no production adoption. All jobs use standard free public Ubuntu.

A: neutral mesh, exact topology/index sanity, repeatability, body vs skeletal edit separation, bilateral femur length ratios, pose response, translation equivariance, static GLB counts/bounds. Frozen exploratory tolerances: repeat 1 µm, non-eye joint stability 1 µm, skeletal ratio 1e-4, translation 10 µm, GLB 1 µm. No assertion of anatomical accuracy, pose realism, contact, skinning export, full identity or physical validity. Pose positive and large-angle negative-space probes only.

B: independent stdlib request guard controls. Refuses collapsed bone scale, nonfinite, malformed dimensions, wrong render-joint count and bad index maps. No assertion that upstream itself rejects these cases. No dependency installation. Normal and optimized tests to avoid assert bypass.

C: later independently acquire/pin incumbent and anatomical reference, common bilateral landmarks, matched neutral poses, compare held-out measurements. Keep unsupported parameters as HOLD. No compare claim in R1. 
