"""Gradio development UI for local/notebook FashionLab workflows."""

from __future__ import annotations

from typing import Any

from fashionlab import FashionLab
from fashionlab.core import FashionLabError
from fashionlab.gradio_ui.controller import GradioController


def _require_gradio() -> Any:
    try:
        import gradio as gr
    except ImportError as exc:  # pragma: no cover - depends on optional environment
        raise RuntimeError(
            'Gradio UI dependencies are not installed. Run: pip install -e ".[gradio]"'
        ) from exc
    return gr


def build_demo(lab: FashionLab | None = None) -> Any:
    """Build a reusable Blocks app without starting a server."""

    gr = _require_gradio()
    runtime = lab or FashionLab(discover_local_plugins=False)
    runtime.prepare()
    controller = GradioController(runtime)
    hardware_md, hardware_json = controller.hardware_payload()
    benchmark_md, benchmark_json = controller.benchmark_payload()

    with gr.Blocks(title="FashionLab — Open AI Fashion Studio") as demo:
        with gr.Column():
            gr.Markdown("# FashionLab\n**Open AI Fashion Studio** · lightweight development UI")
            gr.Markdown(
                "Images stay local unless a model/runtime you explicitly install uses a remote service. "
                "Built-in providers are local runtimes; Milestone 7 adds live-memory AUTO optimization and OOM recovery."
            )

            with gr.Tabs():
                with gr.Tab("Try On"):
                    with gr.Row(equal_height=True):
                        person = gr.Image(
                            label="Person",
                            type="filepath",
                            sources=["upload", "webcam", "clipboard"],
                            height=430,
                        )
                        garment = gr.Image(
                            label="Garment",
                            type="filepath",
                            sources=["upload", "webcam", "clipboard"],
                            height=430,
                        )

                    with gr.Row():
                        model = gr.Dropdown(
                            choices=controller.model_choices(),
                            value="auto",
                            label="Model",
                            info="AUTO selects only a compatible runtime that is actually available.",
                        )
                        category = gr.Dropdown(
                            choices=[
                                ("Top", "top"),
                                ("Bottom", "bottom"),
                                ("Dress", "dress"),
                                ("One piece", "one_piece"),
                                ("Jacket", "jacket"),
                                ("Coat", "coat"),
                            ],
                            value="top",
                            label="Category",
                        )
                        quality = gr.Dropdown(
                            choices=[
                                ("AUTO", "auto"),
                                ("FAST", "fast"),
                                ("BALANCED", "balanced"),
                                ("HIGH", "high"),
                                ("ULTRA", "ultra"),
                            ],
                            value="auto",
                            label="Quality",
                        )

                    with gr.Row():
                        seed = gr.Number(label="Seed", precision=0, value=None, minimum=0)
                        variations = gr.Slider(
                            label="Variations", minimum=1, maximum=4, step=1, value=1
                        )

                    with gr.Accordion("AUTO optimization", open=False):
                        with gr.Row():
                            optimization_profile = gr.Dropdown(
                                choices=[
                                    ("AUTO", "auto"),
                                    ("ECO", "eco"),
                                    ("FAST", "fast"),
                                    ("BALANCED", "balanced"),
                                    ("QUALITY", "quality"),
                                    ("CUSTOM", "custom"),
                                ],
                                value="auto",
                                label="Optimization profile",
                                info="AUTO uses live memory plus provider capabilities.",
                            )
                            max_retries = gr.Slider(
                                label="OOM retries", minimum=0, maximum=5, step=1, value=2
                            )
                        with gr.Row():
                            auto_recovery = gr.Checkbox(
                                label="Auto-recover from OOM",
                                value=True,
                                info="Retry the same model with lower-memory settings.",
                            )
                            auto_fallback = gr.Checkbox(
                                label="Allow notified model fallback",
                                value=False,
                                info="May switch models only after OOM recovery is exhausted.",
                            )
                        gr.Markdown(
                            "Model fallback is **off by default**. When enabled, every model switch is shown in warnings and generation metadata."
                        )

                    with gr.Accordion("Advanced runtime", open=False):
                        runtime_dir = gr.Textbox(
                            label="Runtime directory",
                            placeholder="Only needed for local research checkouts such as CatVTON/CatV2TON",
                        )
                        trust_runtime = gr.Checkbox(
                            label="Trust Python code in this explicit runtime directory",
                            value=False,
                        )
                        gr.Markdown(
                            "Trust is **off by default**. Model files and executable Python remain separate trust decisions."
                        )

                    generate = gr.Button("Generate Try-On", variant="primary")
                    status = gr.Markdown("Ready.")
                    with gr.Row():
                        primary = gr.Image(label="Result", interactive=False, height=500)
                        metadata = gr.JSON(label="Generation metadata", open=False)
                    gallery = gr.Gallery(
                        label="Variations",
                        columns=4,
                        rows=2,
                        object_fit="contain",
                        height="auto",
                    )
                    downloads = gr.File(
                        label="Download generated files",
                        file_count="multiple",
                        interactive=False,
                    )

                    def generate_event(
                        person_value: str | None,
                        garment_value: str | None,
                        model_value: str,
                        category_value: str,
                        quality_value: str,
                        seed_value: float | int | None,
                        variations_value: float | int,
                        optimization_profile_value: str,
                        auto_recovery_value: bool,
                        auto_fallback_value: bool,
                        max_retries_value: float | int,
                        runtime_dir_value: str,
                        trust_runtime_value: bool,
                        progress: Any = gr.Progress(),
                    ) -> tuple[Any, Any, Any, str, dict[str, Any]]:
                        progress(0.05, desc="Validating inputs")
                        try:
                            progress(0.15, desc="Loading model / generating")
                            result = controller.generate_try_on(
                                person=person_value,
                                garment=garment_value,
                                model=model_value,
                                category=category_value,
                                quality=quality_value,
                                seed=seed_value,
                                variations=variations_value,
                                optimization_profile=optimization_profile_value,
                                auto_recovery=auto_recovery_value,
                                auto_fallback=auto_fallback_value,
                                max_retries=int(max_retries_value),
                                runtime_dir=runtime_dir_value,
                                trust_runtime_code=trust_runtime_value,
                            )
                        except (FashionLabError, OSError, ValueError, RuntimeError) as exc:
                            raise gr.Error(str(exc)) from exc
                        progress(1.0, desc="Done")
                        return (
                            str(result.primary_image) if result.primary_image else None,
                            [(str(path), label) for path, label in result.gallery],
                            [str(path) for path in result.download_files],
                            result.status_markdown,
                            result.metadata,
                        )

                    generate.click(
                        fn=generate_event,
                        inputs=[
                            person,
                            garment,
                            model,
                            category,
                            quality,
                            seed,
                            variations,
                            optimization_profile,
                            auto_recovery,
                            auto_fallback,
                            max_retries,
                            runtime_dir,
                            trust_runtime,
                        ],
                        outputs=[primary, gallery, downloads, status, metadata],
                        show_progress="minimal",
                    )

                with gr.Tab("Hardware"):
                    hardware_summary = gr.Markdown(hardware_md)
                    hardware_details = gr.JSON(value=hardware_json, label="Hardware report")
                    refresh_hardware = gr.Button("Refresh hardware")

                    def refresh_hardware_event() -> tuple[str, dict[str, Any]]:
                        return controller.hardware_payload()

                    refresh_hardware.click(
                        fn=refresh_hardware_event,
                        outputs=[hardware_summary, hardware_details],
                    )

                    gr.Markdown("## Benchmark")
                    gr.Markdown(
                        "The quick benchmark measures preprocessing/device compute only. "
                        "Use `fashionlab benchmark --person ... --garment ...` for real VTON seconds/image, model-load time, peak VRAM, and measured resolution support."
                    )
                    benchmark_summary = gr.Markdown(benchmark_md)
                    benchmark_details = gr.JSON(value=benchmark_json, label="Latest benchmark")
                    run_benchmark = gr.Button("Run Quick Benchmark")

                    def run_benchmark_event() -> tuple[str, dict[str, Any]]:
                        return controller.benchmark_payload(run=True)

                    run_benchmark.click(
                        fn=run_benchmark_event,
                        outputs=[benchmark_summary, benchmark_details],
                    )

                with gr.Tab("Models"):
                    model_table = gr.Markdown(controller.models_markdown())
                    refresh_models = gr.Button("Refresh models")
                    refresh_models.click(fn=controller.models_markdown, outputs=model_table)
                    gr.Markdown(
                        "Use `fashionlab models ...` for install/update/rollback operations. "
                        "The development UI intentionally does not execute arbitrary Hub code."
                    )

    return demo.queue(default_concurrency_limit=1)


def launch_gradio(
    *,
    lab: FashionLab | None = None,
    host: str = "127.0.0.1",
    port: int = 7860,
    share: bool = False,
    inbrowser: bool = False,
) -> Any:
    """Build and launch the local development UI."""

    demo = build_demo(lab)
    return demo.launch(
        server_name=host,
        server_port=port,
        share=share,
        inbrowser=inbrowser,
        show_error=True,
    )
