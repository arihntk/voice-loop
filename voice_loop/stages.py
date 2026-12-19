from dataclasses import dataclass
from typing import Iterator, Protocol

import numpy as np

from voice_loop.audio import Signal


class Asr(Protocol):
    name: str

    def transcribe(self, audio: Signal) -> str: ...


class LanguageModel(Protocol):
    name: str

    def stream(self, prompt: str) -> Iterator[str]: ...


class Speech(Protocol):
    name: str

    def stream(self, text: str) -> Iterator[Signal]: ...


@dataclass
class ScriptedAsr:
    name: str = "scripted_asr"

    def transcribe(self, audio: Signal) -> str:
        return "what is the status of the deployment"


@dataclass
class ScriptedModel:
    name: str = "scripted_model"
    tokens: tuple[str, ...] = ("The ", "deployment ", "finished ", "at ", "nine.")
    delay_s: float = 0.002

    def stream(self, prompt: str) -> Iterator[str]:
        import time

        for token in self.tokens:
            time.sleep(self.delay_s)
            yield token


@dataclass
class ScriptedSpeech:
    name: str = "scripted_tts"
    frame_ms: int = 20
    delay_s: float = 0.001

    def stream(self, text: str) -> Iterator[Signal]:
        import time

        from voice_loop.audio import speech_like

        words = max(1, len(text.split()))
        total_ms = 240 * words
        for _ in range(int(total_ms / self.frame_ms)):
            time.sleep(self.delay_s)
            yield speech_like(self.frame_ms, amplitude=0.3)
