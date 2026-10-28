"""ذاكرة دائرية لسجل الخادم مع بث حي.

الأسطر تصل من خيط قراءة العملية، والمشتركون طوابير asyncio؛ لذلك يمر التسليم
عبر call_soon_threadsafe إلى حلقة كل مشترك.
"""

from __future__ import annotations

import asyncio
import threading
from collections import deque

DEFAULT_CAPACITY = 2000
DEFAULT_QUEUE_SIZE = 200


class LogBuffer:
    def __init__(self, capacity: int = DEFAULT_CAPACITY, queue_size: int = DEFAULT_QUEUE_SIZE):
        self._lines: deque[str] = deque(maxlen=capacity)
        self._lock = threading.Lock()
        self._queue_size = queue_size
        self._subscribers: dict[asyncio.Queue[str], asyncio.AbstractEventLoop] = {}

    def append(self, line: str) -> None:
        with self._lock:
            self._lines.append(line)
            subscribers = list(self._subscribers.items())
        for queue, loop in subscribers:
            loop.call_soon_threadsafe(_offer, queue, line)

    def tail(self, count: int) -> list[str]:
        with self._lock:
            return list(self._lines)[-count:] if count > 0 else []

    def subscribe(self) -> asyncio.Queue[str]:
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=self._queue_size)
        with self._lock:
            self._subscribers[queue] = asyncio.get_running_loop()
        return queue

    def unsubscribe(self, queue: asyncio.Queue[str]) -> None:
        with self._lock:
            self._subscribers.pop(queue, None)


def _offer(queue: asyncio.Queue[str], line: str) -> None:
    # المشترك البطيء يفقد الأقدم ولا يُبطئ الخادم
    if queue.full():
        queue.get_nowait()
    queue.put_nowait(line)
