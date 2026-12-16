"""mic_test: record 3 seconds from the chosen microphone and report levels. The audio stays in memory."""

from __future__ import annotations

from typing import Callable

import numpy as np
from pydantic import BaseModel

from core.tools import Tool
from core.types import Tier, ToolResult
from voice.mic import analyse_levels, describe_levels


class Empty(BaseModel):
    pass


class MicTest(Tool):
    name, tier, InputModel = "mic_test", Tier.LOW_RISK, Empty
    description = "Record 3 seconds from the microphone and report the level and whether it varies like speech."

    def __init__(self, recorder: Callable[[], tuple[np.ndarray, str]]) -> None:
        """recorder() -> (int16 samples at 16 kHz, a label naming the device and its type)."""
        self._rec = recorder

    def run(self, inp):
        try:
            samples, label = self._rec()
        except Exception as e:  # no device, permission denied, device busy
            return ToolResult(ok=False, error=f"I could not open the microphone ({type(e).__name__}).")
        a = analyse_levels(samples)
        del samples  # never kept
        return ToolResult(ok=True, data={"text": describe_levels(label, a), **a})
