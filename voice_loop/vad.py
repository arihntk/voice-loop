from dataclasses import dataclass

import numpy as np


@dataclass
class VadState:
    speaking: bool = False
    speech_start_frame: int | None = None
    last_speech_frame: int | None = None
    silence_run: int = 0
    speech_run: int = 0


def pitch_hz(frame: np.ndarray, sample_rate: int = 16000, low: int = 60, high: int = 400) -> float:
    """Estimate the fundamental by autocorrelation over a plausible voice range."""
    if len(frame) < 2:
        return 0.0
    signal = frame.astype(np.float64)
    signal = signal - signal.mean()
    energy = float(np.dot(signal, signal))
    if energy <= 1e-9:
        return 0.0
    min_lag = int(sample_rate / high)
    max_lag = min(int(sample_rate / low), len(signal) - 1)
    if max_lag <= min_lag:
        return 0.0
    best_lag, best_score = 0, 0.0
    for lag in range(min_lag, max_lag):
        score = float(np.dot(signal[:-lag], signal[lag:])) / energy
        if score > best_score:
            best_lag, best_score = lag, score
    if best_lag == 0 or best_score < 0.3:
        return 0.0
    return sample_rate / best_lag


class EnergyVad:
    def __init__(
        self,
        threshold: float = 0.02,
        start_frames: int = 3,
        hangover_frames: int = 12,
        adaptive: bool = False,
        noise_multiplier: float = 2.5,
        floor_alpha: float = 0.05,
        calibration_frames: int = 15,
    ) -> None:
        self.threshold = threshold
        self.start_frames = start_frames
        self.hangover_frames = hangover_frames
        self.adaptive = adaptive
        self.noise_multiplier = noise_multiplier
        self.floor_alpha = floor_alpha
        self.floor = float("inf")
        self.calibration_frames = calibration_frames
        self.calibration_seen = 0
        self.state = VadState()

    def reset(self) -> None:
        self.state = VadState()
        self.floor = float("inf")
        self.calibration_seen = 0

    def _gate(self, level: float) -> float:
        if not self.adaptive:
            return self.threshold
        if self.calibration_seen < self.calibration_frames:
            self.calibration_seen += 1
            self.floor = min(self.floor, level)
            return float("inf")
        if not self.state.speaking:
            self.floor = min(level, self.floor * (1.0 + self.floor_alpha))
        if self.floor == float("inf"):
            self.floor = 0.0
        return max(self.threshold, self.floor * self.noise_multiplier)

    def energy(self, frame: np.ndarray) -> float:
        if len(frame) == 0:
            return 0.0
        return float(np.sqrt(np.mean(np.square(frame))))

    def push(self, frame: np.ndarray, index: int) -> dict:
        level = self.energy(frame)
        speechy = level >= self._gate(level)
        state = self.state
        if speechy:
            state.speech_run += 1
            state.silence_run = 0
            if not state.speaking and state.speech_run >= self.start_frames:
                state.speaking = True
                state.speech_start_frame = index - state.speech_run + 1
            if state.speaking:
                state.last_speech_frame = index
        else:
            state.speech_run = 0
            if state.speaking:
                state.silence_run += 1
                if state.silence_run >= self.hangover_frames:
                    state.speaking = False
                    return {"level": level, "speech": True, "speech_started": False, "speech_ended": True}
                return {"level": level, "speech": True, "speech_started": False, "speech_ended": False}
        return {
            "level": level,
            "speech": state.speaking,
            "speech_started": state.speech_start_frame == index - state.speech_run + 1 and state.speech_run >= self.start_frames,
            "speech_ended": False,
        }
