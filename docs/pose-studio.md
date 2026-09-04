# Pose Studio

Milestone 14 adds a provider-neutral pose layer that feeds the Milestone 13 Control Stack instead of creating a separate conditioning API.

## Included

- normalized `PoseDocument` / `PoseKeypoint` contracts;
- nine editable pose presets;
- pose rendering and non-destructive joint edits;
- optional DWPose reference extraction through an explicitly installed local runtime;
- `/api/v1/pose/presets`, `/api/v1/pose/extract`, and `/api/v1/pose/edit`;
- **Lab → Pose Studio** web surface.

The pose extractor is optional. FashionLab does not install or execute a pose repository just because the app starts. If the optional runtime is unavailable, preset/reference pose workflows continue to work and the API returns a clear runtime error for extraction.

The default extraction integration targets Easy DWPose when installed. The original DWPose project remains the upstream research implementation; all third-party runtime/model terms remain upstream.
