from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps" / "web"


def test_nextjs_app_is_present_and_pinned_to_supported_versions() -> None:
    package = json.loads((WEB / "package.json").read_text(encoding="utf-8"))
    assert package["dependencies"]["next"] == "16.4.6"
    assert package["dependencies"]["react"] == "19.2.7"
    assert package["dependencies"]["react-dom"] == "19.2.7"
    assert package["scripts"]["build"] == "next build"
    assert package["scripts"]["dev"] == "next dev -H 127.0.0.1"
    assert package["scripts"]["start"] == "next start -H 127.0.0.1"
    assert package["scripts"]["typecheck"] == "tsc --noEmit"


def test_web_routes_required_by_milestone_10_exist() -> None:
    required = [
        WEB / "app" / "try-on" / "page.tsx",
        WEB / "app" / "lab" / "hardware" / "page.tsx",
        WEB / "app" / "lab" / "models" / "page.tsx",
        WEB / "app" / "projects" / "page.tsx",
    ]
    assert all(path.is_file() for path in required)


def test_nextjs_proxy_keeps_browser_api_same_origin() -> None:
    route = (WEB / "app" / "fashionlab-api" / "[...path]" / "route.ts").read_text(encoding="utf-8")
    api = (WEB / "lib" / "api.ts").read_text(encoding="utf-8")
    assert 'process.env.FASHIONLAB_API_URL ?? "http://127.0.0.1:8000"' in route
    assert "FASHIONLAB_REMOTE_API_TOKEN" in route
    assert 'headers.set("Authorization", `Bearer ${config.token}`)' in route
    assert 'export const API_BASE = "/fashionlab-api/api/v1"' in api
    assert "NEXT_PUBLIC_FASHIONLAB_API_URL" not in route
    assert "NEXT_PUBLIC_FASHIONLAB_API_URL" not in api


def test_milestones_22_23_remote_proxy_and_worker_ui_are_wired() -> None:
    route = (WEB / "app" / "fashionlab-api" / "[...path]" / "route.ts").read_text(encoding="utf-8")
    hardware = (WEB / "components" / "hardware-dashboard.tsx").read_text(encoding="utf-8")
    api = (WEB / "lib" / "api.ts").read_text(encoding="utf-8")
    assert "Remote FASHIONLAB_API_URL requires FASHIONLAB_REMOTE_API_TOKEN" in route
    assert "Inference workers" in hardware
    assert "One worker per accelerator" in hardware
    assert 'request<import("./types").WorkersResponse>("/workers")' in api


def test_tryon_ui_uses_existing_async_job_api() -> None:
    source = (WEB / "components" / "try-on-workspace.tsx").read_text(encoding="utf-8")
    assert "submitTryOn" in source
    assert "getJob" in source
    assert "cancelJob" in source
    assert "BeforeAfter" in source
    assert 'data.append("auto_fallback", String(autoFallback))' in source
    assert "window.setInterval" in source


def test_product_pages_are_enabled_only_after_their_milestones() -> None:
    shell = (WEB / "components" / "app-shell.tsx").read_text(encoding="utf-8")
    for route in ("/create", "/studio", "/wardrobe", "/projects"):
        assert f'href: "{route}"' in shell
    assert 'label: "Projects"' in shell
    assert 'href: "/create", label: "Create", icon: WandIcon, enabled: true' in shell
    assert 'href: "/studio", label: "Studio", icon: CameraIcon, enabled: true' in shell
    assert 'href: "/wardrobe", label: "Wardrobe", icon: HangerIcon, enabled: true' in shell


def test_python_package_has_no_nextjs_runtime_dependency() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "next==" not in pyproject.lower()
    assert "node" not in pyproject.lower()


def test_projects_ui_uses_persistent_history_api() -> None:
    source = (WEB / "components" / "projects-workspace.tsx").read_text(encoding="utf-8")
    api = (WEB / "lib" / "api.ts").read_text(encoding="utf-8")
    assert "getProjectGenerations" in source
    assert "reproduceGeneration" in source
    assert "duplicateGeneration" in source
    assert "branchGeneration" in source
    assert "recipeUrl" in source
    assert "request<ProjectGeneration>(`/projects/" in api


def test_tryon_can_save_generation_to_project() -> None:
    source = (WEB / "components" / "try-on-workspace.tsx").read_text(encoding="utf-8")
    assert "Save to project" in source
    assert 'data.append("project_id", projectId)' in source


def test_milestones_12_13_controls_workspace_is_real_and_wired() -> None:
    page = WEB / "app" / "lab" / "controls" / "page.tsx"
    source = (WEB / "components" / "controls-workspace.tsx").read_text(encoding="utf-8")
    shell = (WEB / "components" / "app-shell.tsx").read_text(encoding="utf-8")
    api = (WEB / "lib" / "api.ts").read_text(encoding="utf-8")
    assert page.is_file()
    assert 'href: "/lab/controls"' in shell
    for marker in (
        "Analyze Human Regions",
        "Auto Select",
        "Brush Add",
        "Brush Remove / Eraser",
        "Undo",
        "Redo",
        "Generate Depth",
        "Pose Reference",
        "Control Stack",
        "guidance_start",
    ):
        assert marker in source
    assert 'request<HumanParsingResponse>("/human-parsing"' in api
    assert "request<ControlProcessResponse>(`/controls/" in api


def test_web_control_stack_checks_provider_capability_metadata() -> None:
    source = (WEB / "components" / "controls-workspace.tsx").read_text(encoding="utf-8")
    types = (WEB / "lib" / "types.ts").read_text(encoding="utf-8")
    assert "selectedProvider.controls.includes(item.type)" in source
    assert "controls: string[]" in types


def test_milestones_14_to_17_web_surfaces_are_enabled_and_wired() -> None:
    root = Path(__file__).resolve().parents[1]
    shell = (root / "apps/web/components/app-shell.tsx").read_text(encoding="utf-8")
    api = (root / "apps/web/lib/api.ts").read_text(encoding="utf-8")
    assert 'href: "/create"' in shell and "enabled: true" in shell
    assert 'href: "/studio"' in shell
    assert 'href: "/wardrobe"' in shell
    assert 'href: "/lab/pose"' in shell
    for file in (
        "apps/web/components/wardrobe-workspace.tsx",
        "apps/web/components/garment-design-workspace.tsx",
        "apps/web/components/studio-workspace.tsx",
        "apps/web/components/pose-workspace.tsx",
    ):
        assert (root / file).is_file()
    assert "getWardrobe" in api
    assert "garmentRecolor" in api
    assert "submitStudio" in api
    assert "getPosePresets" in api


def test_milestones_18_19_quality_and_arena_web_surfaces_are_wired() -> None:
    root = Path(__file__).resolve().parents[1]
    shell = (root / "apps/web/components/app-shell.tsx").read_text(encoding="utf-8")
    tryon = (root / "apps/web/components/try-on-workspace.tsx").read_text(encoding="utf-8")
    arena = (root / "apps/web/components/arena-workspace.tsx").read_text(encoding="utf-8")
    api = (root / "apps/web/lib/api.ts").read_text(encoding="utf-8")
    assert 'href: "/lab/arena"' in shell
    assert "Evaluate Result" in tryon
    assert "Auto Repair" in tryon
    assert "not objective quality scores" in tryon
    assert "Run Arena" in arena
    assert "Save blind ranking" in arena
    assert "Reveal models" in arena
    assert 'request<Job>("/arena"' in api
    assert 'request<import("./types").QualityEvaluateResponse>("/quality/evaluate"' in api


def test_milestones_24_25_batch_and_outfit_web_surfaces_are_wired() -> None:
    shell = (WEB / "components" / "app-shell.tsx").read_text(encoding="utf-8")
    api = (WEB / "lib" / "api.ts").read_text(encoding="utf-8")
    batch = (WEB / "components" / "batch-workspace.tsx").read_text(encoding="utf-8")
    outfit = (WEB / "components" / "outfit-workspace.tsx").read_text(encoding="utf-8")
    assert (WEB / "app" / "lab" / "batch" / "page.tsx").is_file()
    assert (WEB / "app" / "outfits" / "page.tsx").is_file()
    assert 'href: "/lab/batch"' in shell
    assert 'href: "/outfits"' in shell
    assert "Import & Run CSV" in batch
    assert "Many people × many garments" in batch
    assert "Export CSV" in batch
    assert "Sequential preview · experimental" in outfit
    assert "No native multi-garment provider installed" in outfit
    assert 'request<import("./types").BatchRun>("/batches"' in api
    assert 'request<import("./types").OutfitCapabilities>("/outfits/capabilities")' in api
