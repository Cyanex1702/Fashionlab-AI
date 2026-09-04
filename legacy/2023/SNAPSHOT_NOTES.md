# Legacy Snapshot Notes

The original user-supplied ZIP was available to the conversation but was not mounted into the execution filesystem used to build this artifact. To avoid blocking Milestone 0, the legacy audit and source preservation were reconstructed from the matching public upstream repository `Cyanex1702/Virtual_Try_on_FashionGenAi` on its `main` branch.

Preserved here:

- historical README/behavior summary
- Apache-2.0 license file
- historical dependency list
- `main/main.py`
- `main/base_dataset.py`
- `main/utils/saving_utils.py`
- U2Net network implementation and package export

The U2Net file is a source-preserving functional transcription of the upstream implementation. Comments/blank-line formatting may differ from upstream, but the module/class topology and computation are retained. No model checkpoint, generated output, repository `.git` history, or binary asset was copied into this build because those bytes were not available in the execution environment.

This tree is excluded from FashionLab's modern lint/type-check/package path and must not be imported by `src/fashionlab/`.
