# Legacy Snapshot Notes

This snapshot preserves the 2023 implementation from the main branch of the public upstream repository, [Cyanex1702/Virtual_Try_on_FashionGenAi](https://github.com/Cyanex1702/Virtual_Try_on_FashionGenAi).

Preserved here:

- historical README/behavior summary
- Apache-2.0 license file
- historical dependency list
- `main/main.py`
- `main/base_dataset.py`
- `main/utils/saving_utils.py`
- U2Net network implementation and package export

The U2Net file is a source-preserving functional transcription of the upstream implementation. Comments/blank-line formatting may differ from upstream, but the module/class topology and computation are retained. The snapshot contains source and documentation only. Model checkpoints, generated outputs, Git history, and binary assets are outside its scope.

This tree is excluded from FashionLab's modern lint/type-check/package path and must not be imported by `src/fashionlab/`.
