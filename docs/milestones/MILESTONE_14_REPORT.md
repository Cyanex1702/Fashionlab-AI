# MILESTONE 14 REPORT — Pose Studio

## Status

Completed and carried forward in the combined Milestone 17 release.

## What was added

- normalized `PoseDocument` and `PoseKeypoint` contracts;
- nine built-in pose presets;
- pose rendering and preview;
- non-destructive joint editing;
- optional DWPose-compatible reference extraction behind a lazy runtime boundary;
- `FashionLab.pose_presets()`, `detect_pose()`, `render_pose()`, and `extract_pose_reference()`;
- pose preset/extract/edit FastAPI endpoints;
- Lab → Pose Studio Next.js surface.

## Architecture decisions

Pose data is stored in normalized coordinates so it is canvas-independent and serializable. Pose
conditioning feeds the generic control architecture from Milestone 13; it is not a second provider
API. Optional detector code is loaded only when extraction is requested.

## Known limitations

Real DWPose inference requires the optional detector runtime and model artifacts. Those assets are
not bundled by FashionLab and were not available on the release test machine.

## Verification

Pose presets, editing, rendering, DWPose normalization through injected detector data, API routes,
and UI contracts are included in the combined Python regression suite.

## Combined release regression

The pre-packaging Milestone 17 regression suite completed with **195 passing tests**, including Pose
Studio contracts and API/web integration.
