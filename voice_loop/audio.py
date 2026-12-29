from dataclasses import dataclass
import math
import struct

import numpy as np

SAMPLE_RATE = 16000
FRAME_MS = 20


@dataclass(frozen=True)
class Signal:
    samples: np.ndarray
    sample_rate: int = SAMPLE_RATE

    @property
    def duration_ms(self) -> float:
        return 1000.0 * len(self.samples) / self.sample_rate


def silence(ms: int, sample_rate: int = SAMPLE_RATE) -> Signal:
    return Signal(np.zeros(int(sample_rate * ms / 1000), dtype=np.float32), sample_rate)


def speech_like(ms: int, sample_rate: int = SAMPLE_RATE, pitch: float = 180.0, amplitude: float = 0.35) -> Signal:
    n = int(sample_rate * ms / 1000)
    t = np.arange(n) / sample_rate
    envelope = 0.5 * (1.0 + np.sin(2 * math.pi * 3.0 * t - math.pi / 2))
    tone = np.sin(2 * math.pi * pitch * t) + 0.5 * np.sin(2 * math.pi * 2 * pitch * t)
    samples = (amplitude * envelope * tone).astype(np.float32)
    return Signal(samples, sample_rate)


def noise(ms: int, sample_rate: int = SAMPLE_RATE, amplitude: float = 0.05, seed: int = 3) -> Signal:
    rng = np.random.default_rng(seed)
    n = int(sample_rate * ms / 1000)
    return Signal((amplitude * rng.standard_normal(n)).astype(np.float32), sample_rate)


def mix(*signals: Signal) -> Signal:
    if not signals:
        return silence(0)
    rate = signals[0].sample_rate
    length = max(len(signal.samples) for signal in signals)
    out = np.zeros(length, dtype=np.float32)
    for signal in signals:
        out[: len(signal.samples)] += signal.samples
    return Signal(np.clip(out, -1.0, 1.0).astype(np.float32), rate)


def concat(*signals: Signal) -> Signal:
    if not signals:
        return silence(0)
    rate = signals[0].sample_rate
    return Signal(np.concatenate([signal.samples for signal in signals]).astype(np.float32), rate)


def pad_to(signal: Signal, ms: int) -> Signal:
    target = int(signal.sample_rate * ms / 1000)
    if len(signal.samples) >= target:
        return Signal(signal.samples[:target], signal.sample_rate)
    out = np.zeros(target, dtype=np.float32)
    out[: len(signal.samples)] = signal.samples
    return Signal(out, signal.sample_rate)


def frames(signal: Signal, frame_ms: int = FRAME_MS) -> list[np.ndarray]:
    size = int(signal.sample_rate * frame_ms / 1000)
    count = len(signal.samples) // size
    return [signal.samples[i * size:(i + 1) * size] for i in range(count)]


def write_wav(path: str, signal: Signal) -> None:
    import wave

    data = np.clip(signal.samples, -1.0, 1.0)
    pcm = (data * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(signal.sample_rate)
        handle.writeframes(pcm.tobytes())


def read_wav(path: str) -> Signal:
    import wave

    with wave.open(path, "rb") as handle:
        rate = handle.getframerate()
        raw = handle.readframes(handle.getnframes())
    pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return Signal(pcm, rate)
