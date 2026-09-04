# Projects and Generation History

Milestone 11 adds persistent local creative projects. A project is a human-readable directory under `FASHIONLAB_PROJECTS_DIR` (default `~/.fashionlab/projects`).

```text
<project-id>/
├── project.json
├── assets/
│   ├── inputs/
│   └── outputs/<generation-id>/
├── generations/<generation-id>.json
└── thumbnails/<generation-id>/
```

Source images are decoded through FashionLab image validation, EXIF-corrected, metadata-stripped, and stored as normalized PNG assets. Generated outputs are copied into project-owned storage so history does not depend on temporary API job output folders. Thumbnails are WebP previews.

Each generation records the provider ID/revision, requested settings, actual provider, seeds, metrics, warnings, metadata, source asset references, output assets, and lineage fields. `parent_generation_id`, `reproduced_from`, and `duplicated_from` preserve non-destructive history.

## Recipes

Recipes can be exported as YAML or JSON. They contain workflow/settings and project-local asset references, not embedded private image bytes.

```text
GET /api/v1/projects/{project}/generations/{generation}/recipe?format=yaml
```

## Reproduce, branch, duplicate

- **Reproduce** reruns the stored generation with the stored source images and recorded provider/settings. The new result becomes a child generation.
- **Branch** reruns the stored inputs with explicit overrides and a branch label.
- **Duplicate** copies the existing history/output record without running inference again.
- **Compare** returns two generation records and the web UI can show their persistent outputs side by side.

Reproduction records the provider revision from the original run. If the exact model revision/runtime is no longer installed, the provider may fail to load; FashionLab does not silently substitute a different model unless the stored request explicitly enabled fallback.

## Privacy

Project assets are local by default. Deleting a project removes its project-owned normalized source images, outputs, thumbnails, and generation metadata. Temporary job outputs remain managed separately by the API job subsystem.
