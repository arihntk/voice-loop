from dataclasses import dataclass, field
import math
import time

from voice_loop.audio import FRAME_MS, Signal, concat, frames, mix, noise, silence, speech_like
from voice_loop.controller import Controller, State
from voice_loop.stages import Asr, LanguageModel, ScriptedAsr, ScriptedModel, ScriptedSpeech, Speech
from voice_loop.vad import EnergyVad, pitch_hz


@dataclass
class Pipeline:
    asr: Asr = field(default_factory=ScriptedAsr)
    model: LanguageModel = field(default_factory=ScriptedModel)
    speech: Speech = field(default_factory=ScriptedSpeech)
    vad: EnergyVad = field(default_factory=EnergyVad)
    mic_vad: EnergyVad = field(default_factory=EnergyVad)
    controller: Controller = field(default_factory=Controller)
    frame_ms: int = FRAME_MS
    realtime: bool = True
    pitch_tolerance_octaves: float = 0.3

    def run_turn(self, user_audio: Signal, mic_audio: Signal | None = None) -> None:
        started = time.perf_counter()

        def now_ms() -> float:
            return (time.perf_counter() - started) * 1000.0

        self.vad.reset()
        self.mic_vad.reset()
        mic_frames = frames(mic_audio, self.frame_ms) if mic_audio is not None else []
        pending_barge = False
        user_pitches: list[float] = []
        speech_end_frame: int | None = None
        for index, frame in enumerate(frames(user_audio, self.frame_ms)):
            event = self.vad.push(frame, index)
            if event["speech"]:
                speech_end_frame = index
                estimate = pitch_hz(frame)
                if estimate:
                    user_pitches.append(estimate)
            if index < len(mic_frames):
                mic_event = self.mic_vad.push(mic_frames[index], index)
                if mic_event["speech"] and speech_end_frame is not None and index > speech_end_frame:
                    pending_barge = True
            if self.realtime:
                time.sleep(self.frame_ms / 1000.0)
            if event["speech_ended"]:
                break
        last = self.vad.state.last_speech_frame
        if last is not None:
            speech_end_frame = last
        if speech_end_frame is None:
            return
        speech_end_ms = (speech_end_frame + 1) * self.frame_ms
        turn = self.controller.begin_turn(len(self.controller.turns), speech_end_ms)

        if pending_barge:
            self.controller.note_cancellation("before_response", now_ms(), turn)
            self.controller.barge_in(turn, now_ms(), "user_speech")
            self.controller.finish_turn()
            self.controller.state = State.IDLE
            return

        transcript = self.asr.transcribe(user_audio)
        self.controller.note_asr(turn, now_ms(), transcript)
        turn.transcript = transcript

        user_pitch = sorted(user_pitches)[len(user_pitches) // 2] if user_pitches else 0.0
        mic_index = min(len(mic_frames), (speech_end_frame or 0) + 1)
        self.mic_vad.reset()
        model_stream = self.model.stream(transcript)
        speech_stream = None
        buffer: list[str] = []
        reply_parts: list[str] = []
        model_done = False

        while True:
            if mic_index < len(mic_frames):
                event = self.mic_vad.push(mic_frames[mic_index], mic_index)
                mic_index += 1
                if self.realtime:
                    time.sleep(self.frame_ms / 1000.0)
                if event["speech_started"] and self.controller.state in (State.THINKING, State.SPEAKING):
                    mic_pitch = pitch_hz(mic_frames[mic_index - 1])
                    other_voice = (
                        bool(user_pitch)
                        and bool(mic_pitch)
                        and abs(math.log2(mic_pitch / user_pitch)) > self.pitch_tolerance_octaves
                    )
                    if other_voice:
                        self.controller.note_rejection(now_ms(), turn)
                        continue
                    stage = "model_stream" if self.controller.state == State.THINKING else "speech_stream"
                    self.controller.note_cancellation(stage, now_ms(), turn)
                    self.controller.barge_in(turn, now_ms(), "user_speech")
                    break

            if not model_done and speech_stream is None:
                try:
                    token = next(model_stream)
                except StopIteration:
                    model_done = True
                    token = None
                if token is not None:
                    if turn.first_token_ms is None:
                        self.controller.note_first_token(turn, now_ms())
                    buffer.append(token)
                    reply_parts.append(token)
                    if len("".join(buffer).split()) >= 2 or token.endswith((".", "!", "?")):
                        speech_stream = self.speech.stream("".join(buffer))
                        buffer = []
                    continue
                if buffer:
                    speech_stream = self.speech.stream("".join(buffer))
                    buffer = []
                    continue
                if mic_index >= len(mic_frames):
                    break
                continue

            if speech_stream is not None:
                try:
                    next(speech_stream)
                except StopIteration:
                    speech_stream = None
                    if model_done and not buffer and mic_index >= len(mic_frames):
                        break
                    continue
                if turn.first_audio_ms is None:
                    self.controller.note_first_audio(turn, now_ms())
                continue

            if model_done and mic_index >= len(mic_frames):
                break

        turn.reply = "".join(reply_parts)
        self.controller.finish_turn()
        self.controller.state = State.IDLE

    def clean_turn(self, speech_ms: int = 900, tail_ms: int = 400) -> None:
        self.run_turn(concat(silence(200), speech_like(speech_ms), silence(tail_ms)))

    def barge_turn(self, speech_ms: int = 900, gap_ms: int = 400, barge_ms: int = 900, pitch: float = 180.0) -> None:
        user = concat(silence(200), speech_like(speech_ms), silence(gap_ms))
        mic = concat(silence(200 + speech_ms + gap_ms), speech_like(barge_ms, pitch=pitch))
        self.run_turn(user, mic)

    def noise_turn(self, speech_ms: int = 900, noise_ms: int = 2500) -> None:
        user = concat(silence(200), speech_like(speech_ms), silence(300))
        mic = concat(silence(200 + speech_ms + 100), noise(noise_ms, amplitude=0.012))
        self.run_turn(user, mic)

    def quick_barge_turn(self, speech_ms: int = 900, gap_ms: int = 100, barge_ms: int = 900) -> None:
        user = concat(silence(200), speech_like(speech_ms), silence(gap_ms))
        mic = concat(silence(200 + speech_ms + gap_ms), speech_like(barge_ms, pitch=180.0))
        self.run_turn(user, mic)

    def second_speaker_turn(self, speech_ms: int = 900, other_ms: int = 2000) -> None:
        user = concat(silence(200), speech_like(speech_ms), silence(300))
        mic = concat(silence(200 + speech_ms + 100), speech_like(other_ms, pitch=95.0, amplitude=0.05))
        self.run_turn(user, mic)
