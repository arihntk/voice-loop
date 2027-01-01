from dataclasses import dataclass, field
from enum import Enum


class State(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"


@dataclass
class Turn:
    index: int
    speech_end_ms: float
    asr_ms: float | None = None
    first_token_ms: float | None = None
    first_audio_ms: float | None = None
    cancelled: bool = False
    cancelled_by: str | None = None
    transcript: str = ""
    reply: str = ""

    @property
    def response_latency_ms(self) -> float | None:
        return self.first_audio_ms

    @property
    def model_latency_ms(self) -> float | None:
        return self.first_token_ms


@dataclass
class Controller:
    state: State = State.IDLE
    turns: list[Turn] = field(default_factory=list)
    barges: list[dict] = field(default_factory=list)
    cancellations: list[dict] = field(default_factory=list)
    rejections: list[dict] = field(default_factory=list)

    def begin_turn(self, index: int, speech_end_ms: float) -> Turn:
        turn = Turn(index=index, speech_end_ms=speech_end_ms)
        self.turns.append(turn)
        self.state = State.THINKING
        return turn

    def note_asr(self, turn: Turn, now_ms: float, transcript: str) -> None:
        turn.asr_ms = now_ms - turn.speech_end_ms
        turn.transcript = transcript

    def note_first_token(self, turn: Turn, now_ms: float) -> None:
        turn.first_token_ms = now_ms - turn.speech_end_ms

    def note_first_audio(self, turn: Turn, now_ms: float) -> None:
        turn.first_audio_ms = now_ms - turn.speech_end_ms
        self.state = State.SPEAKING

    def finish_turn(self) -> None:
        self.state = State.LISTENING

    def barge_in(self, turn: Turn, now_ms: float, reason: str) -> None:
        turn.cancelled = True
        turn.cancelled_by = reason
        self.barges.append({"turn": turn.index, "at_ms": now_ms - turn.speech_end_ms, "reason": reason})
        self.state = State.LISTENING

    def note_rejection(self, now_ms: float, turn: Turn) -> None:
        self.rejections.append({"turn": turn.index, "at_ms": now_ms - turn.speech_end_ms})

    def note_cancellation(self, stage: str, now_ms: float, turn: Turn) -> None:
        self.cancellations.append({"turn": turn.index, "stage": stage, "at_ms": now_ms - turn.speech_end_ms})

    @property
    def false_interruptions(self) -> int:
        return sum(1 for barge in self.barges if barge["reason"] != "user_speech")
