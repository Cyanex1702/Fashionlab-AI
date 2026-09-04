import json

from PIL import Image

from fashionlab.cli.main import main


def test_info_command(capsys, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("FASHIONLAB_HOME", str(tmp_path))
    exit_code = main(["info"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert exit_code == 0
    assert payload["milestone"] == 31
    assert payload["fashionlab_version"] == "0.0.32"


def test_doctor_creates_directories(capsys, monkeypatch, tmp_path) -> None:
    home = tmp_path / "fashionlab"
    monkeypatch.setenv("FASHIONLAB_HOME", str(home))
    exit_code = main(["doctor"])
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["status"] == "ok"
    assert (home / "cache").is_dir()


def test_invalid_environment_returns_configuration_error(capsys, monkeypatch) -> None:
    monkeypatch.setenv("FASHIONLAB_OFFLINE", "sometimes")
    exit_code = main(["info"])
    captured = capsys.readouterr()
    assert exit_code == 2
    assert "FashionLab error" in captured.err


def test_hardware_command_returns_profile_and_recommendation(capsys, monkeypatch, tmp_path) -> None:
    from fashionlab.hardware import (
        AccelerationBackend,
        CPUInfo,
        HardwareProfile,
        MemoryInfo,
        RuntimeInfo,
        StorageInfo,
    )

    profile = HardwareProfile(
        cpu=CPUInfo("Test CPU", 4, 8, "x86_64"),
        memory=MemoryInfo(16.0, 8.0),
        storage=StorageInfo(str(tmp_path), 100.0, 80.0),
        runtime=RuntimeInfo("TestOS", "1", "3.13", None, None, None),
        accelerators=(),
        preferred_backend=AccelerationBackend.CPU,
    )
    monkeypatch.setattr("fashionlab.app.detect_hardware", lambda cache_dir: profile)
    monkeypatch.setenv("FASHIONLAB_HOME", str(tmp_path))
    exit_code = main(["hardware"])
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["hardware"]["preferred_backend"] == "cpu"
    assert payload["recommendation"]["optimization_profile"] == "ECO"


def test_tryon_command_saves_mocked_result(capsys, monkeypatch, tmp_path) -> None:
    from PIL import Image

    from fashionlab.core.responses import GeneratedImage, GenerationResponse

    person = tmp_path / "person.png"
    garment = tmp_path / "garment.png"
    output = tmp_path / "result.png"
    Image.new("RGB", (40, 60), "white").save(person)
    Image.new("RGB", (30, 50), "black").save(garment)

    def fake_try_on(self, **kwargs):
        del self, kwargs
        return GenerationResponse(
            provider_id="fashn-vton-1.5",
            provider_revision="test-revision",
            outputs=[GeneratedImage(Image.new("RGB", (40, 60), "gray"), seed=7)],
        )

    monkeypatch.setattr("fashionlab.cli.main.FashionLab.try_on", fake_try_on)
    monkeypatch.setenv("FASHIONLAB_HOME", str(tmp_path / "home"))
    exit_code = main(
        [
            "tryon",
            "--person",
            str(person),
            "--garment",
            str(garment),
            "--category",
            "top",
            "--output",
            str(output),
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["status"] == "completed"
    assert payload["provider"] == "fashn-vton-1.5"
    assert output.is_file()


def test_models_command_lists_three_builtins(capsys, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("FASHIONLAB_HOME", str(tmp_path / "home"))
    exit_code = main(["models"])
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    by_id = {item["id"]: item for item in payload["models"]}
    assert {"fashn-vton-1.5", "catvton", "catv2ton"}.issubset(by_id)
    assert by_id["catvton"]["commercial_use"] is False
    assert by_id["catv2ton"]["maturity"] == "experimental"


def test_models_installed_command_is_empty_by_default(capsys, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("FASHIONLAB_HOME", str(tmp_path / "home"))
    exit_code = main(["models", "installed"])
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload == {"installed_models": []}


def test_models_inspect_cli_uses_manager(capsys, monkeypatch, tmp_path) -> None:
    from fashionlab.models import CompatibilityReport, ModelInspection

    inspection = ModelInspection(
        repo_id="owner/model",
        requested_revision=None,
        resolved_revision="a" * 40,
        library_name="diffusers",
        pipeline_tag="image-to-image",
        license_id=None,
        commercial_use=None,
        private=False,
        gated=False,
        total_size_bytes=1,
        files=(),
        safetensors_available=False,
        pickle_weights_present=False,
        python_files=(),
        remote_code_required=False,
        remote_code_files=(),
    )
    report = CompatibilityReport(
        repo_id="owner/model",
        task="image-to-image",
        library_name="diffusers",
        diffusers_status="detected",
        virtual_tryon_status="adapter-required",
        fashionlab_status="adapter-required",
        provider_id=None,
        local_loading=True,
        safetensors_available=False,
        remote_code_status="not-detected",
        recommended_vram_gb=None,
    )
    monkeypatch.setattr(
        "fashionlab.models.manager.ModelManager.inspect_huggingface",
        lambda self, repo_id, revision=None: inspection,
    )
    monkeypatch.setattr(
        "fashionlab.models.manager.ModelManager.compatibility", lambda self, value: report
    )
    monkeypatch.setenv("FASHIONLAB_HOME", str(tmp_path / "home"))
    exit_code = main(["models", "inspect", "owner/model"])
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["compatibility"]["fashionlab_status"] == "adapter-required"


def test_gradio_command_uses_lazy_launcher(capsys, monkeypatch, tmp_path) -> None:
    calls = {}

    def fake_launch_gradio(**kwargs):
        calls.update(kwargs)
        return None

    monkeypatch.setattr("fashionlab.gradio_ui.app.launch_gradio", fake_launch_gradio)
    monkeypatch.setenv("FASHIONLAB_HOME", str(tmp_path / "home"))
    exit_code = main(["gradio", "--host", "127.0.0.1", "--port", "9001"])
    assert exit_code == 0
    assert calls["host"] == "127.0.0.1"
    assert calls["port"] == 9001
    assert calls["share"] is False


def test_gradio_share_is_blocked_in_offline_mode(capsys, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("FASHIONLAB_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("FASHIONLAB_OFFLINE", "true")
    exit_code = main(["gradio", "--share"])
    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--share is unavailable" in captured.err


def test_tryon_cli_forwards_auto_optimization_controls(capsys, monkeypatch, tmp_path) -> None:
    from PIL import Image

    from fashionlab.core.responses import GeneratedImage, GenerationResponse
    from fashionlab.optimization import OptimizationProfile

    person = tmp_path / "person-opt.png"
    garment = tmp_path / "garment-opt.png"
    output = tmp_path / "result-opt.png"
    Image.new("RGB", (40, 60), "white").save(person)
    Image.new("RGB", (30, 50), "black").save(garment)
    seen = {}

    def fake_try_on(self, **kwargs):
        del self
        seen.update(kwargs)
        return GenerationResponse(
            provider_id="mock",
            provider_revision="rev",
            outputs=[GeneratedImage(Image.new("RGB", (40, 60), "gray"), seed=1)],
        )

    monkeypatch.setattr("fashionlab.cli.main.FashionLab.try_on", fake_try_on)
    monkeypatch.setenv("FASHIONLAB_HOME", str(tmp_path / "home-opt"))
    exit_code = main(
        [
            "tryon",
            "--person",
            str(person),
            "--garment",
            str(garment),
            "--category",
            "top",
            "--output",
            str(output),
            "--optimization-profile",
            "fast",
            "--no-auto-recovery",
            "--auto-fallback",
            "--max-retries",
            "4",
            "--vram-safety-margin-gb",
            "1.25",
        ]
    )
    assert exit_code == 0
    assert seen["optimization_profile"] is OptimizationProfile.FAST
    assert seen["auto_recovery"] is False
    assert seen["auto_fallback"] is True
    assert seen["max_retries"] == 4
    assert seen["safety_margin_gb"] == 1.25


def test_benchmark_command_runs_system_benchmark(capsys, monkeypatch, tmp_path) -> None:
    from fashionlab.benchmarks import BenchmarkKind

    monkeypatch.setenv("FASHIONLAB_HOME", str(tmp_path / "home-bench"))
    exit_code = main(["benchmark", "--iterations", "1"])
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["benchmark"]["kind"] == BenchmarkKind.SYSTEM.value
    assert payload["benchmark"]["provider_id"] is None
    assert payload["benchmark"]["summary"]["supported_resolutions"] == []


def test_benchmark_model_cli_forwards_real_inputs(capsys, monkeypatch, tmp_path) -> None:
    from fashionlab.benchmarks import BenchmarkKind, BenchmarkResolution, BenchmarkRun

    person = tmp_path / "benchmark-person.png"
    garment = tmp_path / "benchmark-garment.png"
    Image.new("RGB", (40, 60), "white").save(person)
    Image.new("RGB", (30, 50), "black").save(garment)
    seen = {}

    def fake_benchmark_tryon(self, **kwargs):
        del self
        seen.update(kwargs)
        return BenchmarkRun(
            kind=BenchmarkKind.MODEL_TRYON,
            hardware={},
            recommendation={},
            cases=(),
            provider_id="mock-vton",
        )

    monkeypatch.setattr("fashionlab.cli.main.FashionLab.benchmark_tryon", fake_benchmark_tryon)
    monkeypatch.setenv("FASHIONLAB_HOME", str(tmp_path / "home-model-bench"))
    exit_code = main(
        [
            "benchmark",
            "--model",
            "mock-vton",
            "--person",
            str(person),
            "--garment",
            str(garment),
            "--category",
            "top",
            "--quality",
            "fast",
            "--iterations",
            "2",
            "--resolution",
            "512x768",
            "--resolution",
            "768x1024",
            "--no-store",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["benchmark"]["provider_id"] == "mock-vton"
    assert seen["model"] == "mock-vton"
    assert seen["iterations"] == 2
    assert seen["resolutions"] == (
        BenchmarkResolution(512, 768),
        BenchmarkResolution(768, 1024),
    )
    assert seen["persist"] is False


def test_benchmark_cli_rejects_partial_model_inputs(capsys, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("FASHIONLAB_HOME", str(tmp_path / "home-partial-bench"))
    exit_code = main(["benchmark", "--model", "catvton"])
    captured = capsys.readouterr()
    assert exit_code == 2
    assert "require --person, --garment, and --category" in captured.err


def test_serve_command_uses_lazy_fastapi_launcher(capsys, monkeypatch, tmp_path) -> None:
    calls = {}

    def fake_run_server(**kwargs):
        calls.update(kwargs)

    monkeypatch.setattr("fashionlab.api.server.run_server", fake_run_server)
    monkeypatch.setenv("FASHIONLAB_HOME", str(tmp_path / "home-server"))
    exit_code = main(["serve", "--host", "127.0.0.1", "--port", "8123", "--log-level", "debug"])
    assert exit_code == 0
    assert calls["host"] == "127.0.0.1"
    assert calls["port"] == 8123
    assert calls["log_level"] == "debug"
    assert calls["reload"] is False


def test_quality_cli_runs_lightweight_evaluator(capsys, monkeypatch, tmp_path) -> None:
    person = tmp_path / "quality-person.png"
    garment = tmp_path / "quality-garment.png"
    result = tmp_path / "quality-result.png"
    Image.new("RGB", (32, 48), "gray").save(person)
    Image.new("RGB", (24, 24), "navy").save(garment)
    Image.new("RGB", (32, 48), "white").save(result)
    monkeypatch.setenv("FASHIONLAB_HOME", str(tmp_path / "home-quality"))
    exit_code = main(
        [
            "quality",
            "--person",
            str(person),
            "--garment",
            str(garment),
            "--result",
            str(result),
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["evaluation"]["evaluator_id"] == "local-heuristic-v1"
    assert payload["repair_plan"]["recommended"] is True


def test_arena_cli_forwards_comparison_contract(capsys, monkeypatch, tmp_path) -> None:
    person = tmp_path / "arena-person.png"
    garment = tmp_path / "arena-garment.png"
    Image.new("RGB", (32, 48), "gray").save(person)
    Image.new("RGB", (24, 24), "navy").save(garment)
    seen = {}

    class FakeRun:
        id = "arena123"

        def to_dict(self, *, reveal=True):
            return {"id": self.id, "reveal": reveal, "candidates": []}

    def fake_arena_compare(self, **kwargs):
        del self
        seen.update(kwargs)
        return FakeRun()

    monkeypatch.setattr("fashionlab.cli.main.FashionLab.arena_compare", fake_arena_compare)
    monkeypatch.setenv("FASHIONLAB_HOME", str(tmp_path / "home-arena"))
    exit_code = main(
        [
            "arena",
            "--person",
            str(person),
            "--garment",
            str(garment),
            "--providers",
            "model-a",
            "model-b",
            "--category",
            "top",
            "--seed",
            "17",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["arena"]["id"] == "arena123"
    assert payload["arena"]["reveal"] is False
    assert seen["seed"] == 17
    assert list(seen["providers"]) == ["model-a", "model-b"]
