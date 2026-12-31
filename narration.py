"""Optional local constrained generation. No model output can enter the review."""

import asyncio
import json
import os
from collections import deque
from threading import Lock
from time import monotonic

import httpx


class Budget:
    """A sliding window shared by one demo process. No visitor tracking."""

    def __init__(self, capacity, clock=monotonic):
        self.clock = clock
        self.capacity = capacity
        self.events = deque()
        self.lock = Lock()

    def take(self):
        with self.lock:
            now = self.clock()
            while self.events and self.events[0] <= now - 60:
                self.events.popleft()
            if len(self.events) >= self.capacity:
                return False
            self.events.append(now)
            return True


model_budget = Budget(4)


async def generate(prompt):
    # Local Ollama only. Ignore proxy settings and refuse redirects.
    async with httpx.AsyncClient(trust_env=False, timeout=3) as client:
        async with client.stream("POST", "http://127.0.0.1:11434/api/generate",
                                 json={"model": "qwen2.5:0.5b", "stream": False,
                                       "prompt": prompt, "options": {"temperature": 0,
                                       "num_predict": 256, "num_ctx": 2048}}) as response:
            response.raise_for_status()
            data = bytearray()
            async for chunk in response.aiter_raw():
                data.extend(chunk)
                if len(data) > 16384:
                    raise ValueError("Response too large")
            return json.loads(data)["response"]


async def narrate(report, result):
    """Accept only complete, verbatim, cited sentences in a model-chosen order."""
    if (os.getenv("POLICY_DESK_LOCAL_MODEL") != "1" or not report.items
            or not model_budget.take()):
        return result
    options = {}
    for item, citation in zip(report.items, result["citations"], strict=True):
        label = citation["label"]
        sentence = f"{item.finding.reason} [{label}]"
        options[label] = (sentence, f"{citation['text']} {sentence}")
    # No free-form question, user identity, wire identifiers or tools.
    prompt = ("Explain the findings, urgent issues first. For each label copy exactly "
              "one alternative on its own line. Include policy wording when useful. "
              "No other text.\n" + json.dumps(options))
    try:
        raw = await asyncio.wait_for(generate(prompt), timeout=4)
        if not isinstance(raw, str) or len(raw) > 3000:
            return result
        lines = raw.strip().splitlines()
        if len(lines) != len(options) or any(
                sum(line in variants for line in lines) != 1 for variants in options.values()):
            return result
    except (httpx.HTTPError, TimeoutError, ValueError, KeyError, TypeError, RecursionError):
        return result
    return {**result, "mode": "local model · verified excerpts",
            "answer": " ".join(lines) + " This is not an approval."}
