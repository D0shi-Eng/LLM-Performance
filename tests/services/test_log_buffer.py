import asyncio
import threading

from llmperf.services.log_buffer import LogBuffer


def test_keeps_last_capacity_lines():
    buffer = LogBuffer(capacity=3)
    for index in range(5):
        buffer.append(f"line {index}")
    assert buffer.tail(10) == ["line 2", "line 3", "line 4"]


def test_tail_returns_last_n():
    buffer = LogBuffer()
    for index in range(5):
        buffer.append(str(index))
    assert buffer.tail(2) == ["3", "4"]


async def test_slow_subscriber_drops_oldest():
    buffer = LogBuffer(queue_size=3)
    queue = buffer.subscribe()
    for index in range(5):
        buffer.append(str(index))
    await asyncio.sleep(0)
    assert [queue.get_nowait() for _ in range(queue.qsize())] == ["2", "3", "4"]


async def test_append_from_worker_thread_reaches_subscriber():
    buffer = LogBuffer()
    queue = buffer.subscribe()
    thread = threading.Thread(target=buffer.append, args=("from thread",))
    thread.start()
    thread.join()
    assert await asyncio.wait_for(queue.get(), 1) == "from thread"


async def test_unsubscribe_stops_delivery():
    buffer = LogBuffer()
    queue = buffer.subscribe()
    buffer.unsubscribe(queue)
    buffer.append("x")
    await asyncio.sleep(0)
    assert queue.empty()
