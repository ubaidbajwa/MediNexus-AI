"""Bounded client for an explicitly configured loopback llama.cpp server."""

from http.client import HTTPConnection, HTTPException
from json import dumps, loads
from threading import Lock


class LocalCompletion:
    def __init__(self, port: int) -> None:
        if not 1 <= port <= 65_535:
            raise ValueError("Invalid local generation port.")
        self._port = port
        self._slot = Lock()

    def __call__(self, prompt: str, grammar: str) -> str | None:
        if not self._slot.acquire(blocking=False):
            return None
        connection = HTTPConnection("127.0.0.1", self._port, timeout=15)
        try:
            connection.request(
                "POST",
                "/completion",
                dumps(
                    {
                        "prompt": prompt,
                        "grammar": grammar,
                        "n_predict": 128,
                        "temperature": 0,
                        "cache_prompt": False,
                        "stop": ["<|im_end|>"],
                    }
                ),
                headers={"Content-Type": "application/json"},
            )
            response = connection.getresponse()
            if response.status != 200:
                return None
            data = response.read(4097)
            if len(data) > 4096:
                return None
            result = loads(data)
            if not isinstance(result, dict):
                return None
            content = result.get("content")
            return content if isinstance(content, str) else None
        except (HTTPException, OSError, ValueError):
            return None
        finally:
            connection.close()
            self._slot.release()
