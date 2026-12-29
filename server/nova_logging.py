"""Apply the existing credential redactor before any library writes a log record."""
import logging
from secret_redact import redact_secrets


def install():
    previous = logging.getLogRecordFactory()
    if getattr(previous, '_nova_redacted', False):
        return

    def mask(value):
        text = str(value)
        masked = redact_secrets(text)
        return masked if masked != text else value

    def record_factory(*args, **kwargs):
        record = previous(*args, **kwargs)
        record.msg = mask(record.msg)
        if isinstance(record.args, dict):
            record.args = {key: mask(value) for key, value in record.args.items()}
        elif isinstance(record.args, tuple):
            record.args = tuple(mask(value) for value in record.args)
        return record

    record_factory._nova_redacted = True
    logging.setLogRecordFactory(record_factory)
