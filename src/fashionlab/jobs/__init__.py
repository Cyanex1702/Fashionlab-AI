"""Local and worker-per-device job scheduling contracts."""

from fashionlab.core.exceptions import QueueCapacityError
from fashionlab.jobs.contracts import JobRecord, JobStatus
from fashionlab.jobs.multigpu import MultiGPUJobQueue, WorkerSpec, worker_specs_from_hardware
from fashionlab.jobs.queue import JobCancelled, JobContext, LocalJobQueue

__all__ = [
    "JobCancelled",
    "JobContext",
    "JobRecord",
    "JobStatus",
    "LocalJobQueue",
    "MultiGPUJobQueue",
    "QueueCapacityError",
    "WorkerSpec",
    "worker_specs_from_hardware",
]
