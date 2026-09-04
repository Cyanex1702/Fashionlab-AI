from __future__ import annotations

import threading
import time

from fashionlab.jobs import JobStatus, LocalJobQueue


def _wait(queue: LocalJobQueue, job_id: str, *, timeout: float = 2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        record = queue.get(job_id)
        if record.status in {JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED}:
            return record
        time.sleep(0.01)
    raise AssertionError("job did not finish")


def test_local_job_queue_runs_work_off_caller_thread(tmp_path) -> None:
    queue = LocalJobQueue(output_root=tmp_path / "outputs")
    caller = threading.get_ident()

    def work(context):
        context.update(JobStatus.PREPROCESSING, 0.1, "pre")
        context.update(JobStatus.GENERATING, 0.5, "gen")
        return {"thread": threading.get_ident()}

    record = queue.submit("test", work)
    final = _wait(queue, record.id)
    queue.stop()
    assert final.status is JobStatus.COMPLETED
    assert final.result is not None
    assert final.result["thread"] != caller


def test_queued_job_can_cancel_before_execution(tmp_path) -> None:
    queue = LocalJobQueue(output_root=tmp_path / "outputs")
    gate = threading.Event()

    def blocker(context):
        context.update(JobStatus.GENERATING, 0.4)
        gate.wait(timeout=1)
        return {"ok": True}

    first = queue.submit("blocker", blocker)
    second = queue.submit("cancel-me", lambda context: {"unexpected": True})
    cancelled = queue.cancel(second.id)
    assert cancelled.status is JobStatus.CANCELLED
    gate.set()
    _wait(queue, first.id)
    final = _wait(queue, second.id)
    queue.stop()
    assert final.status is JobStatus.CANCELLED
    assert final.result is None


def test_running_job_cancellation_is_cooperative(tmp_path) -> None:
    queue = LocalJobQueue(output_root=tmp_path / "outputs")
    entered = threading.Event()
    release = threading.Event()

    def work(context):
        context.update(JobStatus.GENERATING, 0.5)
        entered.set()
        release.wait(timeout=1)
        context.checkpoint()
        return {"unexpected": True}

    record = queue.submit("running", work)
    assert entered.wait(timeout=1)
    cancellation = queue.cancel(record.id)
    assert cancellation.cancellation_requested is True
    release.set()
    final = _wait(queue, record.id)
    queue.stop()
    assert final.status is JobStatus.CANCELLED


def test_job_output_directory_rejects_traversal(tmp_path) -> None:
    queue = LocalJobQueue(output_root=tmp_path / "outputs")
    try:
        queue.job_output_dir("../../outside")
    except ValueError:
        pass
    else:
        raise AssertionError("traversal should be rejected")
