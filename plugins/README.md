# FashionLab Plugin SDK examples

FashionLab SDK API 1.0 examples live here:

- `sample_vton_plugin/` — `model_provider` example;
- `sample_control_plugin/` — `control_provider` example;
- `sample_processor_plugin/` — `control_processor` example.

Discovery is metadata-only. To inspect this repository's examples without executing them:

```python
from fashionlab import FashionLab
from pathlib import Path

lab = FashionLab(plugin_paths=[Path("plugins")])
print(lab.plugin_diagnostics())
```

Activation executes local Python and therefore requires explicit trust:

```python
lab.activate_plugin("sample-processor-plugin", trust_local_code=True)
```

See `docs/plugins.md` for the versioned manifest and SDK contract.
