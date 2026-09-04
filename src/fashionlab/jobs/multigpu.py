"""Worker-per-accelerator scheduling for FashionLab Milestone 23."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from threading import RLock
from typing import Any

from fashionlab.hardware import AccelerationBackend, HardwareProfile
from fashionlab.jobs.contracts import JobRecord
from fashionlab.jobs.queue import JobWork, LocalJobQueue


@dataclass(frozen=True, slots=True)
class WorkerSpec:
    id: str
    device: str
    backend: str
    index: int | None = None
    name: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "device": self.device,
            "backend": self.backend,
            "index": self.index,
            "name": self.name,
        }


def worker_specs_from_hardware(profile: HardwareProfile) -> tuple[WorkerSpec, ...]:
    """Create one worker specification per runtime-usable accelerator.

    PyTorch exposes ROCm devices through the CUDA device namespace, so ROCm workers use
    ``cuda:<index>`` while retaining ``backend='rocm'`` for diagnostics.
    """

    specs: list[WorkerSpec] = []
    for accelerator in profile.accelerators:
        if not accelerator.runtime_available:
            continue
        backend = accelerator.backend
        if backend in {AccelerationBackend.CUDA, AccelerationBackend.ROCM}:
            device = f"cuda:{accelerator.index}"
        elif backend is AccelerationBackend.XPU:
            device = f"xpu:{accelerator.index}"
        elif backend is AccelerationBackend.MPS:
            device = "mps"
        else:
            continue
        specs.append(
            WorkerSpec(
                id=f"gpu-{accelerator.index}",
                device=device,
                backend=backend.value,
                index=accelerator.index,
                name=accelerator.name,
            )
        )
    if not specs:
        specs.append(WorkerSpec(id="cpu-0", device="cpu", backend="cpu", index=None, name="CPU"))
    return tuple(specs)


class MultiGPUJobQueue:
    """Schedule one concurrent job per worker/device using least-load placement."""

    def __init__(
        self,
        *,
        output_root: Path,
        workers: tuple[WorkerSpec, ...],
        max_pending_jobs: int = 100,
        min_free_bytes: int = 256 * 1024 * 1024,
    ) -> None:
        if not workers:
            raise ValueError("at least one worker is required")
        ids = [item.id for item in workers]
        devices = [item.device for item in workers]
        if len(set(ids)) != len(ids) or len(set(devices)) != len(devices):
            raise ValueError("worker IDs and devices must be unique")
        self.output_root = output_root.expanduser().resolve()
        self._specs = workers
        self._workers = {
            spec.id: LocalJobQueue(
                output_root=self.output_root,
                worker_id=spec.id,
                device=spec.device,
                backend=spec.backend,
                index=spec.index,
                name=spec.name,
                max_pending_jobs=max_pending_jobs,
                min_free_bytes=min_free_bytes,
            )
            for spec in workers
        }
        self._job_workers: dict[str, str] = {}
        self._lock = RLock()
        self._next_tie = 0

    @property
    def worker_alive(self) -> bool:
        return all(worker.worker_alive for worker in self._workers.values())

    def start(self) -> None:
        self.output_root.mkdir(parents=True, exist_ok=True)
        for worker in self._workers.values():
            worker.start()
        with self._lock:
            for worker in self._workers.values():
                for record in worker.list(limit=10_000):
                    self._job_workers[record.id] = worker.worker_id

    def stop(self, *, timeout: float = 5.0) -> None:
        for worker in self._workers.values():
            worker.stop(timeout=timeout)

    def _eligible(self, preferred_device: str | None) -> list[LocalJobQueue]:
        if preferred_device in {None, "auto"}:
            return list(self._workers.values())
        exact = [worker for worker in self._workers.values() if worker.device == preferred_device]
        if exact:
            return exact
        # Generic backend names can target any indexed worker of that backend.
        prefix = preferred_device.split(":", 1)[0]
        matches = [
            worker for worker in self._workers.values() if worker.device.split(":", 1)[0] == prefix
        ]
        if matches:
            return matches
        raise ValueError(f"no FashionLab worker is available for device {preferred_device!r}")

    def _choose(self, preferred_device: str | None) -> LocalJobQueue:
        eligible = self._eligible(preferred_device)
        with self._lock:
            minimum = min(worker.load_count for worker in eligible)
            tied = [worker for worker in eligible if worker.load_count == minimum]
            chosen = tied[self._next_tie % len(tied)]
            self._next_tie += 1
            return chosen

    def submit(
        self,
        kind: str,
        work: JobWork,
        *,
        preferred_device: str | None = None,
    ) -> JobRecord:
        self.start()
        worker = self._choose(preferred_device)
        record = worker.submit(kind, work, preferred_device=worker.device)
        with self._lock:
            self._job_workers[record.id] = worker.worker_id
        return record

    def _worker_for_job(self, job_id: str) -> LocalJobQueue:
        with self._lock:
            worker_id = self._job_workers.get(job_id)
        if worker_id is None:
            raise KeyError(job_id)
        return self._workers[worker_id]

    def get(self, job_id: str) -> JobRecord:
        return self._worker_for_job(job_id).get(job_id)

    def cancel(self, job_id: str) -> JobRecord:
        return self._worker_for_job(job_id).cancel(job_id)

    def is_cancellation_requested(self, job_id: str) -> bool:
        return self._worker_for_job(job_id).is_cancellation_requested(job_id)

    def list(self, *, limit: int = 50) -> tuple[JobRecord, ...]:
        records: list[JobRecord] = []
        for worker in self._workers.values():
            records.extend(worker.list(limit=limit))
        records.sort(key=lambda item: item.created_at, reverse=True)
        return tuple(records[: max(1, limit)])

    def job_output_dir(self, job_id: str) -> Path:
        return self._worker_for_job(job_id).job_output_dir(job_id)

    @property
    def worker_specs(self) -> tuple[WorkerSpec, ...]:
        return self._specs

    def worker_statuses(self) -> tuple[dict[str, Any], ...]:
        by_id = {spec.id: spec for spec in self._specs}
        rows: list[dict[str, Any]] = []
        for worker_id, worker in self._workers.items():
            row = worker.worker_status()
            row.update(by_id[worker_id].to_dict())
            rows.append(row)
        return tuple(rows)

    @property
    def worker_count(self) -> int:
        return len(self._workers)
