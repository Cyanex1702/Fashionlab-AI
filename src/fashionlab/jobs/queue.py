"""Bounded, crash-aware local inference queue."""

from __future__ import annotations

import json
import logging
import os
import queue
import threading
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from fashionlab.core.exceptions import DiskSpaceError, QueueCapacityError
from fashionlab.jobs.contracts import TERMINAL_STATUSES, JobRecord, JobStatus, utc_now
from fashionlab.security.hardening import (
    DEFAULT_MIN_FREE_BYTES,
    ensure_disk_capacity,
    resolve_within,
)

logger = logging.getLogger(__name__)
JobWork = Callable[["JobContext"], dict[str, Any]]


class JobCancelled(Exception):
    """Internal cooperative-cancellation signal."""


@dataclass(slots=True)
class _WorkItem:
    job_id: str
    work: JobWork


class JobContext:
    def __init__(self, manager: LocalJobQueue, job_id: str) -> None:
        self._manager = manager
        self.job_id = job_id

    @property
    def worker_id(self) -> str:
        return self._manager.worker_id

    @property
    def device(self) -> str:
        return self._manager.device

    @property
    def cancellation_requested(self) -> bool:
        return self._manager.is_cancellation_requested(self.job_id)

    def checkpoint(self) -> None:
        if self.cancellation_requested:
            raise JobCancelled

    def update(self, status: JobStatus, progress: float, message: str | None = None) -> None:
        self._manager._transition(self.job_id, status, progress=progress, message=message)
        self.checkpoint()


class LocalJobQueue:
    """One-worker queue with bounded backpressure and persisted terminal history.

    Work callables are intentionally not serialized. If the process exits while a job is
    non-terminal, the next process marks that record failed with ``WorkerRestarted`` instead
    of pretending the work can be resumed safely.
    """

    def __init__(
        self,
        *,
        output_root: Path,
        worker_id: str = "local-0",
        device: str = "auto",
        backend: str | None = None,
        index: int | None = None,
        name: str | None = None,
        max_pending_jobs: int = 100,
        min_free_bytes: int = DEFAULT_MIN_FREE_BYTES,
    ) -> None:
        if max_pending_jobs < 1:
            raise ValueError("max_pending_jobs must be at least 1")
        if min_free_bytes < 0:
            raise ValueError("min_free_bytes must be non-negative")
        self.output_root = output_root.expanduser().resolve()
        self.records_root = self.output_root.parent / "records"
        self.worker_id = worker_id
        self.device = device
        self.backend = backend or device.split(":", 1)[0]
        self.index = index
        self.name = name
        self.max_pending_jobs = max_pending_jobs
        self.min_free_bytes = min_free_bytes
        self._records: dict[str, JobRecord] = {}
        self._lock = threading.RLock()
        self._queue: queue.Queue[_WorkItem | None] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._stopping = threading.Event()
        self._recovered = False

    def start(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            ensure_disk_capacity(self.output_root, min_free_bytes=self.min_free_bytes)
            self.output_root.mkdir(parents=True, exist_ok=True)
            self.records_root.mkdir(parents=True, exist_ok=True)
            if not self._recovered:
                self._recover_records()
                self._recovered = True
            self._stopping.clear()
            self._thread = threading.Thread(
                target=self._worker_loop,
                name=f"fashionlab-worker-{self.worker_id}",
                daemon=True,
            )
            self._thread.start()

    @property
    def worker_alive(self) -> bool:
        thread = self._thread
        return bool(thread and thread.is_alive())

    def stop(self, *, timeout: float = 5.0) -> None:
        self._stopping.set()
        self._queue.put(None)
        thread = self._thread
        if thread:
            thread.join(timeout=timeout)

    def submit(
        self,
        kind: str,
        work: JobWork,
        *,
        preferred_device: str | None = None,
    ) -> JobRecord:
        self.start()
        if preferred_device not in {None, "auto", self.device}:
            raise ValueError(
                f"worker {self.worker_id} is assigned to {self.device}, not {preferred_device}"
            )
        with self._lock:
            pending = sum(
                1 for item in self._records.values() if item.status not in TERMINAL_STATUSES
            )
            if pending >= self.max_pending_jobs:
                raise QueueCapacityError(
                    f"FashionLab queue is full ({pending}/{self.max_pending_jobs} active jobs)"
                )
            ensure_disk_capacity(self.output_root, min_free_bytes=self.min_free_bytes)
            job_id = uuid4().hex
            record = JobRecord(id=job_id, kind=kind, worker_id=self.worker_id, device=self.device)
            self._records[job_id] = record
            try:
                self._persist(record, strict=True)
            except Exception:
                self._records.pop(job_id, None)
                raise
        self._queue.put(_WorkItem(job_id, work))
        logger.info("job queued", extra={"job_id": job_id, "stage": JobStatus.QUEUED.value})
        return self.get(job_id)

    def get(self, job_id: str) -> JobRecord:
        with self._lock:
            record = self._records.get(job_id)
            if record is None:
                raise KeyError(job_id)
            return deepcopy(record)

    def list(self, *, limit: int = 50) -> tuple[JobRecord, ...]:
        with self._lock:
            records = sorted(self._records.values(), key=lambda item: item.created_at, reverse=True)
            return tuple(deepcopy(item) for item in records[: max(1, limit)])

    @property
    def load_count(self) -> int:
        with self._lock:
            return sum(1 for item in self._records.values() if item.status not in TERMINAL_STATUSES)

    def worker_status(self) -> dict[str, Any]:
        with self._lock:
            active = [
                item
                for item in self._records.values()
                if item.status not in TERMINAL_STATUSES and item.status is not JobStatus.QUEUED
            ]
            queued = sum(1 for item in self._records.values() if item.status is JobStatus.QUEUED)
        return {
            "id": self.worker_id,
            "device": self.device,
            "backend": self.backend,
            "index": self.index,
            "name": self.name,
            "alive": self.worker_alive,
            "active_job_id": active[0].id if active else None,
            "queued_jobs": queued,
            "load": len(active) + queued,
            "capacity": self.max_pending_jobs,
        }

    def cancel(self, job_id: str) -> JobRecord:
        with self._lock:
            record = self._records.get(job_id)
            if record is None:
                raise KeyError(job_id)
            if record.status in TERMINAL_STATUSES:
                return deepcopy(record)
            record.cancellation_requested = True
            record.updated_at = utc_now()
            record.message = "Cancellation requested"
            if record.status is JobStatus.QUEUED:
                record.status = JobStatus.CANCELLED
                record.finished_at = record.updated_at
                record.progress = 1.0
                record.message = "Cancelled before execution"
            self._persist(record)
            return deepcopy(record)

    def is_cancellation_requested(self, job_id: str) -> bool:
        with self._lock:
            record = self._records.get(job_id)
            return bool(record and record.cancellation_requested)

    def job_output_dir(self, job_id: str) -> Path:
        if len(job_id) != 32 or any(ch not in "0123456789abcdef" for ch in job_id.lower()):
            raise ValueError("invalid job id")
        ensure_disk_capacity(self.output_root, min_free_bytes=self.min_free_bytes)
        candidate = resolve_within(self.output_root, job_id)
        candidate.mkdir(parents=True, exist_ok=True)
        return candidate

    def _transition(
        self,
        job_id: str,
        status: JobStatus,
        *,
        progress: float,
        message: str | None = None,
    ) -> None:
        with self._lock:
            record = self._records[job_id]
            if record.status in TERMINAL_STATUSES:
                return
            now = utc_now()
            if record.started_at is None and status is not JobStatus.QUEUED:
                record.started_at = now
            record.status = status
            record.progress = min(1.0, max(0.0, progress))
            record.message = message
            record.updated_at = now
            self._persist(record)
        logger.info("job stage", extra={"job_id": job_id, "stage": status.value})

    def _finish_completed(self, job_id: str, result: dict[str, Any]) -> None:
        with self._lock:
            record = self._records[job_id]
            now = utc_now()
            if record.cancellation_requested:
                record.status = JobStatus.CANCELLED
                record.message = (
                    "Cancelled after the current provider operation reached a safe boundary"
                )
                record.result = None
            else:
                record.status = JobStatus.COMPLETED
                record.message = "Completed"
                record.result = result
            record.progress = 1.0
            record.updated_at = now
            record.finished_at = now
            self._persist(record)

    def _finish_cancelled(self, job_id: str) -> None:
        with self._lock:
            record = self._records[job_id]
            now = utc_now()
            record.status = JobStatus.CANCELLED
            record.progress = 1.0
            record.updated_at = now
            record.finished_at = now
            record.message = "Cancelled"
            record.result = None
            self._persist(record)

    def _finish_failed(self, job_id: str, exc: Exception) -> None:
        with self._lock:
            record = self._records[job_id]
            now = utc_now()
            record.status = JobStatus.FAILED
            record.progress = 1.0
            record.updated_at = now
            record.finished_at = now
            record.message = "Failed"
            record.error = {"type": type(exc).__name__, "message": str(exc)}
            self._persist(record)
        logger.exception("job failed", extra={"job_id": job_id, "stage": JobStatus.FAILED.value})

    def _record_path(self, job_id: str) -> Path:
        return resolve_within(self.records_root, f"{job_id}.json")

    def _persist(self, record: JobRecord, *, strict: bool = False) -> None:
        try:
            self.records_root.mkdir(parents=True, exist_ok=True)
            target = self._record_path(record.id)
            temporary = target.with_suffix(".json.tmp")
            temporary.write_text(
                json.dumps(record.to_dict(), indent=2, sort_keys=True, default=str) + "\n",
                encoding="utf-8",
            )
            os.replace(temporary, target)
        except OSError as exc:
            if strict:
                raise DiskSpaceError(f"could not persist queued job record: {exc}") from exc
            logger.error(
                "could not persist job state; in-memory worker remains available",
                extra={"job_id": record.id, "stage": record.status.value},
                exc_info=True,
            )

    def _recover_records(self) -> None:
        if not self.records_root.is_dir():
            return
        for path in sorted(self.records_root.glob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(payload, dict):
                    continue
                record = JobRecord.from_dict(payload)
                if record.worker_id != self.worker_id:
                    continue
                if len(record.id) != 32 or path.stem != record.id:
                    continue
                if record.status not in TERMINAL_STATUSES:
                    now = utc_now()
                    record.status = JobStatus.FAILED
                    record.progress = 1.0
                    record.updated_at = now
                    record.finished_at = now
                    record.message = "Interrupted by worker restart"
                    record.error = {
                        "type": "WorkerRestarted",
                        "message": "FashionLab restarted before this job reached a terminal state",
                    }
                    self._persist(record)
                self._records[record.id] = record
            except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
                logger.warning("ignoring invalid persisted job record", extra={"path": str(path)})

    def _worker_loop(self) -> None:
        while not self._stopping.is_set():
            item = self._queue.get()
            try:
                if item is None:
                    return
                record = self.get(item.job_id)
                if record.status is JobStatus.CANCELLED:
                    continue
                context = JobContext(self, item.job_id)
                try:
                    context.checkpoint()
                    result = item.work(context)
                    self._finish_completed(item.job_id, result)
                except JobCancelled:
                    self._finish_cancelled(item.job_id)
                except (
                    Exception
                ) as exc:  # provider boundary intentionally contains ordinary failures
                    self._finish_failed(item.job_id, exc)
            finally:
                self._queue.task_done()
