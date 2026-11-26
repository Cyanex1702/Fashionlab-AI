# MILESTONE 20 — GOOGLE COLAB

## MILESTONE COMPLETED

Milestone 20 adds a reusable Google Colab workflow around FashionLab Core and the existing lightweight Gradio UI.

## What was added

- `notebooks/FashionLab-Colab.ipynb`.
- Pre-install Python/GPU/runtime inspection.
- Release-wheel upload installation path for the current source handoff.
- Optional source/PyPI install modes without inventing a release URL.
- Shared `fashionlab.notebooks` runtime/workspace helpers.
- FashionLab Hardware Advisor output in the notebook.
- Explicit FASHN VTON runtime installation at the pinned upstream commit.
- Provider load/model weight setup through the normal `ModelProvider` adapter.
- Reused `build_demo(lab)` Gradio UI with inline rendering.
- Public Gradio sharing disabled by default.
- Colab native person/garment upload example.
- Direct `FashionLab.try_on()` example.
- Persistent-for-runtime output folder under `/content/fashionlab-work/outputs`.
- Colab native file download helper.
- Multiple-variation ZIP download path.
- `docs/colab.md`.
- Notebook structure/compilation tests.

## Architecture decisions

The notebook contains orchestration only. It does not import or reproduce `TryOnPipeline`, CatVTON, optimizer, model router, or provider internals.

The current release wheel is the default install source because FashionLab is not assumed to be published to PyPI or a new public repository. This makes the delivered notebook runnable with the delivered artifact rather than a fictitious URL.

Model runtime installation is separate from FashionLab installation. This preserves the existing trust boundary around executable third-party model Python.

`GRADIO_SHARE=False` is the privacy default. Users may explicitly change it if their hosted runtime requires a public tunnel.

## Tests added

Coverage verifies:

- valid notebook schema;
- every code cell compiles as Python;
- GPU preflight is present;
- FashionLab installation/version contract is present;
- explicit model runtime install/load is present;
- Gradio reuse is present;
- Colab uploads are present;
- real Core `lab.try_on()` call is present;
- outputs are materialized/downloadable;
- no Next.js requirement;
- no duplicated provider pipeline implementation.

## Known limitations

- I could not execute a genuine hosted Colab session during these checks.
- Colab resource availability/quotas are dynamic and outside FashionLab control.
- Real FASHN model loading/inference still requires Internet/model weights and an appropriate runtime GPU.
- A private inline Gradio app may behave differently across future Colab policy/runtime changes; public sharing remains opt-in.

## How to run

Upload/open:

```text
notebooks/FashionLab-Colab.ipynb
```

Set the Colab runtime to GPU, then run the notebook top-to-bottom. The default installation flow asks for the FashionLab release wheel included with this handoff.

## Next milestone

Milestone 21 — Kaggle notebook.

## Verification

Final working-tree verification before packaging:

```text
pytest                     219 passed
compileall                 PASS
Colab notebook schema      PASS
Colab code-cell compile    PASS
Gradio Blocks construction PASS
FashionLab version         0.0.22
Milestone                  21 (combined release)
```

No hosted Colab GPU/model inference is claimed from this non-Colab verification runner.
