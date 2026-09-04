import json
import logging

from fashionlab.core.logging import JsonFormatter, configure_logging


def test_json_formatter_keeps_structured_fields() -> None:
    record = logging.LogRecord(
        name="fashionlab.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello",
        args=(),
        exc_info=None,
    )
    record.job_id = "job-123"
    payload = json.loads(JsonFormatter().format(record))
    assert payload["message"] == "hello"
    assert payload["job_id"] == "job-123"
    assert payload["level"] == "INFO"


def test_configure_logging_replaces_root_handlers() -> None:
    configure_logging(level="DEBUG", json_logs=False)
    root = logging.getLogger()
    assert root.level == logging.DEBUG
    assert len(root.handlers) == 1
