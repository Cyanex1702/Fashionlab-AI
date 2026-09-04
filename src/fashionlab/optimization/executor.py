"""Execution orchestration for AUTO optimization, OOM recovery, and notified fallback."""

from __future__ import annotations

from dataclasses import replace

from fashionlab.core.exceptions import AcceleratorOutOfMemoryError, ModelNotFoundError
from fashionlab.core.requests import GenerationRequest
from fashionlab.core.responses import GenerationResponse
from fashionlab.hardware import HardwareProfile
from fashionlab.models import ModelRouter, ModelSelection, ProviderLoadConfig
from fashionlab.optimization.memory import clear_runtime_memory
from fashionlab.optimization.planning import (
    AutoOptimizationConfig,
    AutoOptimizationEngine,
    OptimizationAttempt,
    OptimizationPlan,
)


class OptimizedGenerationExecutor:
    """Run one request with deterministic, auditable memory-recovery behavior."""

    def __init__(self, router: ModelRouter, optimizer: AutoOptimizationEngine) -> None:
        self.router = router
        self.optimizer = optimizer

    def run(
        self,
        *,
        request: GenerationRequest,
        initial_selection: ModelSelection,
        hardware: HardwareProfile,
        load_config: ProviderLoadConfig,
        config: AutoOptimizationConfig,
    ) -> GenerationResponse:
        """Execute a request, retrying only OOM failures and switching models only if enabled."""

        attempts: list[OptimizationAttempt] = []
        failed_provider_ids: set[str] = set()
        fallback_notices: list[str] = []
        current_selection = initial_selection
        fallback_from: str | None = None

        while True:
            provider = current_selection.provider
            last_oom: AcceleratorOutOfMemoryError | None = None
            previous_signature: tuple[object, ...] | None = None

            for recovery_level in range(config.max_retries + 1):
                plan = self.optimizer.plan(
                    request,
                    provider,
                    hardware,
                    load_config,
                    config,
                    recovery_level=recovery_level,
                )
                signature = self._plan_signature(plan)
                if previous_signature is not None and signature == previous_signature:
                    break
                previous_signature = signature

                try:
                    provider.validate_request(plan.request)
                    if not provider.is_loaded:
                        provider.load(plan.load_config)
                    response = provider.generate(plan.request)
                except AcceleratorOutOfMemoryError as exc:
                    last_oom = exc
                    attempts.append(
                        OptimizationAttempt(
                            provider_id=provider.id,
                            plan=plan,
                            outcome="oom",
                            error=str(exc),
                            fallback_from=fallback_from,
                        )
                    )
                    clear_runtime_memory()
                    if provider.is_loaded:
                        provider.unload()
                    if not config.auto_recovery:
                        break
                    continue

                attempts.append(
                    OptimizationAttempt(
                        provider_id=provider.id,
                        plan=plan,
                        outcome="completed",
                        fallback_from=fallback_from,
                    )
                )
                return self._finalize_response(
                    response=response,
                    plan=plan,
                    attempts=attempts,
                    initial_selection=initial_selection,
                    final_selection=current_selection,
                    config=config,
                    fallback_notices=fallback_notices,
                    recovery_level=recovery_level,
                )

            if last_oom is None:
                raise RuntimeError(
                    "optimization retry loop ended without a result or memory failure"
                )
            if not config.auto_fallback:
                raise AcceleratorOutOfMemoryError(
                    self._oom_message(provider.id, attempts, fallback_enabled=False)
                ) from last_oom

            failed_provider_ids.add(provider.id)
            fallback_request = replace(request, model_id="auto")
            try:
                next_selection = self.router.select(
                    fallback_request,
                    hardware,
                    exclude_ids=frozenset(failed_provider_ids),
                )
            except ModelNotFoundError as exc:
                raise AcceleratorOutOfMemoryError(
                    self._oom_message(provider.id, attempts, fallback_enabled=True)
                    + f" No additional compatible fallback provider is available: {exc}"
                ) from last_oom

            fallback_notices.append(
                f"AUTO fallback switched from {provider.name} ({provider.id}) to "
                f"{next_selection.provider.name} ({next_selection.provider.id}) after accelerator OOM. "
                "The model change was requested by auto_fallback=True and is recorded for reproducibility."
            )
            fallback_from = provider.id
            current_selection = next_selection

    @staticmethod
    def _finalize_response(
        *,
        response: GenerationResponse,
        plan: OptimizationPlan,
        attempts: list[OptimizationAttempt],
        initial_selection: ModelSelection,
        final_selection: ModelSelection,
        config: AutoOptimizationConfig,
        fallback_notices: list[str],
        recovery_level: int,
    ) -> GenerationResponse:
        response.metadata.setdefault("model_selection", final_selection.to_dict())
        response.metadata["optimization"] = {
            "profile": config.profile.value,
            "auto_recovery": config.auto_recovery,
            "auto_fallback": config.auto_fallback,
            "initial_model_selection": initial_selection.to_dict(),
            "final_model_selection": final_selection.to_dict(),
            "final_plan": plan.to_dict(),
            "attempts": [item.to_dict() for item in attempts],
        }
        for notice in fallback_notices:
            if notice not in response.warnings:
                response.warnings.append(notice)
        if recovery_level > 0:
            response.warnings.append(
                f"AUTO recovery completed after {recovery_level} lower-memory retry attempt(s) "
                f"on {final_selection.provider.name}."
            )
        return response

    @staticmethod
    def _plan_signature(plan: OptimizationPlan) -> tuple[object, ...]:
        return (
            plan.provider_id,
            plan.request.quality.value,
            plan.request.width,
            plan.request.height,
            plan.load_config.device,
            plan.load_config.precision,
            bool(plan.load_config.options.get("cpu_offload")),
            bool(plan.load_config.options.get("sequential_cpu_offload")),
        )

    @staticmethod
    def _oom_message(
        provider_id: str,
        attempts: list[OptimizationAttempt],
        *,
        fallback_enabled: bool,
    ) -> str:
        relevant = [item for item in attempts if item.provider_id == provider_id]
        last = relevant[-1].plan if relevant else None
        detail = ""
        if last is not None:
            estimate = last.estimated_peak_gb
            budget = last.available_budget_gb
            if estimate is not None:
                detail += f" Estimated peak: {estimate:.2f} GB."
            if budget is not None:
                detail += f" Safety budget: {budget:.2f} GB."
        fallback_text = (
            " AUTO fallback was enabled but no remaining provider succeeded."
            if fallback_enabled
            else " Enable auto_fallback explicitly to allow a notified model switch."
        )
        return (
            f"{provider_id} exhausted accelerator memory after FashionLab AUTO recovery."
            f"{detail} Try closing other GPU workloads, reducing explicit resolution/variations, "
            f"or using a lower-memory model.{fallback_text}"
        )
