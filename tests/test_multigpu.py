from __future__ import annotations

import threading
import time

import pytest

from fashionlab.jobs import JobStatus, MultiGPUJobQueue, WorkerSpec


def _wait(queue: MultiGPUJobQueue, job_id: str, timeout: float = 2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        record = queue.get(job_id)
        if record.status in {JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED}:
            return record
        time.sleep(0.01)
    raise AssertionError("job did not finish")


def test_multigpu_distributes_simultaneous_jobs_across_workers(tmp_path) -> None:
    queue = MultiGPUJobQueue(
        output_root=tmp_path / "outputs",
        workers=(
            WorkerSpec("gpu-0", "cuda:0", "cuda", 0, "GPU A"),
            WorkerSpec("gpu-1", "cuda:1", "cuda", 1, "GPU B"),
        ),
    )
    release = threading.Event()
    entered = [threading.Event(), threading.Event()]

    def work(context):
        index = int(context.worker_id.split("-")[-1])
        entered[index].set()
        context.update(JobStatus.GENERATING, 0.5, context.device)
        release.wait(timeout=1)
        return {"device": context.device, "worker": context.worker_id}

    first = queue.submit("a", work)
    second = queue.submit("b", work)
    assert entered[0].wait(timeout=1)
    assert entered[1].wait(timeout=1)
    assert {first.worker_id, second.worker_id} == {"gpu-0", "gpu-1"}
    assert {first.device, second.device} == {"cuda:0", "cuda:1"}
    release.set()
    a = _wait(queue, first.id)
    b = _wait(queue, second.id)
    queue.stop()
    assert a.status is JobStatus.COMPLETED
    assert b.status is JobStatus.COMPLETED


def test_multigpu_respects_explicit_indexed_device(tmp_path) -> None:
    queue = MultiGPUJobQueue(
        output_root=tmp_path / "outputs",
        workers=(
            WorkerSpec("gpu-0", "cuda:0", "cuda", 0),
            WorkerSpec("gpu-1", "cuda:1", "cuda", 1),
        ),
    )
    record = queue.submit(
        "targeted", lambda context: {"device": context.device}, preferred_device="cuda:1"
    )
    final = _wait(queue, record.id)
    queue.stop()
    assert final.device == "cuda:1"
    assert final.result == {"device": "cuda:1"}


def test_multigpu_rejects_unavailable_preferred_device(tmp_path) -> None:
    queue = MultiGPUJobQueue(
        output_root=tmp_path / "outputs",
        workers=(WorkerSpec("gpu-0", "cuda:0", "cuda", 0),),
    )
    with pytest.raises(ValueError, match="no FashionLab worker"):
        queue.submit("bad", lambda context: {}, preferred_device="xpu:0")
    queue.stop()
