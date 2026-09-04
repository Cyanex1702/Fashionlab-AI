# MILESTONE 21 — KAGGLE

## MILESTONE COMPLETED

Milestone 21 adds the Kaggle hosted-notebook workflow while continuing to reuse FashionLab Core and the same Gradio UI.

## What was added

- `notebooks/FashionLab-Kaggle.ipynb`.
- Kaggle runtime/GPU preflight.
- Automatic discovery of the FashionLab release wheel under `/kaggle/input`.
- Explicit source/PyPI alternatives.
- Writable FashionLab workspace under `/kaggle/working/fashionlab-work`.
- Hardware Advisor + recommended settings output.
- Explicit selected-model runtime installation/loading.
- Clear Internet-disabled/resource-attachment failure guidance.
- Reused inline Gradio interface with public sharing disabled.
- `/kaggle/input` image discovery for direct Core inference.
- Direct `FashionLab.try_on()` example.
- Output persistence under `/kaggle/working`.
- IPython file links for generated outputs.
- Local Jupyter notebook added alongside the hosted notebooks because the master architecture also requires `FashionLab-Local.ipynb` and no later dedicated local-notebook milestone exists.
- `docs/kaggle.md` and updated notebook README.
- Shared notebook helper and notebook contract tests.

## Architecture decisions

Kaggle-specific behavior is limited to installation/input/output orchestration. Model acquisition, hardware selection, preprocessing, AUTO optimization, inference, and image writing remain in the FashionLab package.

The notebook does not try to bypass Kaggle's Internet restrictions. Users must enable Internet for an interactive runtime installation or attach required runtime/model resources ahead of time.

Generated files are written under `/kaggle/working` so they participate in Kaggle's notebook output workflow.

## Tests added

Coverage verifies:

- valid Kaggle notebook schema;
- code-cell compilation;
- `/kaggle/input` and `/kaggle/working` behavior;
- explicit model runtime installation/loading;
- Gradio reuse;
- Core inference reuse;
- output/download flow;
- local-Jupyter notebook reuse;
- no duplicated provider implementations.

## Known limitations

- The current runner is not a Kaggle hosted session, so no Kaggle GPU allocation or saved-version execution is claimed.
- Internet-disabled Kaggle sessions need pre-attached model/runtime resources.
- Real VTON weights/runtimes are not available in this verification environment, so no fake hosted inference image is reported.

## How to run

Create/open a Kaggle Notebook, attach the FashionLab release wheel as an input, enable a GPU accelerator, and import/open:

```text
notebooks/FashionLab-Kaggle.ipynb
```

Run top-to-bottom. Generated files are saved below `/kaggle/working/fashionlab-work/outputs`.

## Next milestone

Milestone 22 — authenticated remote GPU mode.

## Verification

Final working-tree verification before packaging:

```text
pytest                     219 passed
compileall                 PASS
Kaggle notebook schema     PASS
Kaggle code-cell compile   PASS
Local Jupyter schema       PASS
Wheel build                PASS
Wheel notebook import      PASS
Core heavy-import isolation PASS
FashionLab version         0.0.22
Milestone                  21
```

No hosted Kaggle GPU/model inference is claimed from this non-Kaggle verification runner.
