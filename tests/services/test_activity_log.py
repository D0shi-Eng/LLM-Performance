import logging

from llmperf.services.activity_log import attach_activity_log
from llmperf.services.log_buffer import LogBuffer


def test_tool_events_reach_the_activity_buffer():
    buffer = LogBuffer()
    handler = attach_activity_log(buffer, logger_name="llmperf.test_activity")
    try:
        logging.getLogger("llmperf.test_activity.child").info("server started on %s", 8090)
        logging.getLogger("llmperf.test_activity").debug("too noisy")
        line = buffer.tail(5)[-1]
        assert "INFO" in line and "server started on 8090" in line
        assert len(buffer.tail(5)) == 1
    finally:
        logging.getLogger("llmperf.test_activity").removeHandler(handler)


def test_activity_lines_start_with_clock_time():
    buffer = LogBuffer()
    handler = attach_activity_log(buffer, logger_name="llmperf.test_clock")
    try:
        logging.getLogger("llmperf.test_clock").warning("hot")
        assert buffer.tail(1)[0][2] == ":"  # HH:MM:SS
    finally:
        logging.getLogger("llmperf.test_clock").removeHandler(handler)
