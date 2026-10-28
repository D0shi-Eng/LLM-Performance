"""سجل نشاط الأداة: كل أحداث llmperf المهمة (تشغيل، قياس، ضبط، حرارة، فحص) في ذاكرة حية.

متاح دائمًا، حتى حين يكون الخادم خارجيًا ولا يمكن قراءة مخرجاته.
"""

from __future__ import annotations

import logging

from llmperf.services.log_buffer import LogBuffer

_FORMAT = "%(asctime)s %(levelname)-7s %(message)s"
_CLOCK = "%H:%M:%S"


class _BufferHandler(logging.Handler):
    def __init__(self, buffer: LogBuffer) -> None:
        super().__init__(level=logging.INFO)
        self._buffer = buffer
        self.setFormatter(logging.Formatter(_FORMAT, _CLOCK))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._buffer.append(self.format(record))
        except Exception:
            self.handleError(record)


def attach_activity_log(buffer: LogBuffer, logger_name: str = "llmperf") -> logging.Handler:
    logger = logging.getLogger(logger_name)
    logger.setLevel(logging.INFO)
    handler = _BufferHandler(buffer)
    logger.addHandler(handler)
    return handler
