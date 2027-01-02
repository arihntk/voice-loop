from dataclasses import dataclass
import math
from pathlib import Path
import statistics

from voice_loop.audio import concat, frames, mix, noise, silence, speech_like
from voice_loop.pipeline import Pipeline
from voice_loop.vad import EnergyVad

DEFAULT_OUTPUT = Path("results/latency.md")


@dataclass
class Scenario:
    name: str
    runs: int
    make: callable
    barge_expected: bool


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(fraction * (len(ordered) - 1)))))
    return ordered[index]


def _run_scenario(scenario: Scenario) -> dict:
    asr: list[float] = []
    token: list[float] = []
    audio: list[float] = []
    barge_delays: list[float] = []
    barges = 0
    rejections = 0
    cancellations = 0
    for _ in range(scenario.runs):
        pipeline = Pipeline()
        scenario.make(pipeline)
        for turn in pipeline.controller.turns:
            if turn.asr_ms is not None:
                asr.append(turn.asr_ms)
            if turn.first_token_ms is not None:
                token.append(turn.first_token_ms)
            if turn.first_audio_ms is not None:
                audio.append(turn.first_audio_ms)
        barges += len(pipeline.controller.barges)
        rejections += len({entry["turn"] for entry in pipeline.controller.rejections})
        cancellations += len(pipeline.controller.cancellations)
        barge_delays.extend(barge["at_ms"] for barge in pipeline.controller.barges)
    return {
        "name": scenario.name,
        "turns": len(asr),
        "asr": asr,
        "token": token,
        "audio": audio,
        "barges": barges,
        "rejections": rejections,
        "cancellations": cancellations,
        "barge_delays": barge_delays,
        "expected": scenario.barge_expected,
    }


def noise_sweep(amplitudes: tuple[float, ...] = (0.012, 0.03, 0.05, 0.08)) -> list[dict]:
    rows = []
    for amplitude in amplitudes:
        row = {"amplitude": amplitude}
        for label, adaptive in (("fixed", False), ("adaptive", True)):
            pipeline = Pipeline()
            pipeline.vad = EnergyVad(adaptive=adaptive)
            pipeline.mic_vad = EnergyVad(adaptive=adaptive)
            user = concat(silence(200), speech_like(900), silence(300))
            mic = concat(silence(1200), noise(2500, amplitude=amplitude))
            pipeline.run_turn(user, mic)
            row[label] = len(pipeline.controller.barges)
        rows.append(row)
    return rows


def hangover_sweep(hangovers: tuple[int, ...] = (4, 6, 8, 9, 10, 11, 12, 16)) -> list[dict]:
    rows = []
    for hangover in hangovers:
        pipeline = Pipeline()
        pipeline.vad = EnergyVad(hangover_frames=hangover)
        pipeline.mic_vad = EnergyVad(hangover_frames=hangover)
        pipeline.clean_turn()
        first_audio = pipeline.controller.turns[-1].first_audio_ms if pipeline.controller.turns else None
        probe = EnergyVad(hangover_frames=hangover)
        lead_frames = 10
        speech_frames = 25
        pause_frames = 7
        audio = concat(silence(200), speech_like(500), silence(150), speech_like(500), silence(500))
        ended_inside_pause = False
        resumed = False
        for index, frame in enumerate(frames(audio)):
            event = probe.push(frame, index)
            if event["speech_ended"] and lead_frames + speech_frames <= index < lead_frames + speech_frames + pause_frames + hangover:
                ended_inside_pause = True
            elif ended_inside_pause and event["speech"]:
                resumed = True
        rows.append(
            {
                "hangover": hangover,
                "latency": first_audio,
                "cut_off": 1 if resumed else 0,
            }
        )
    return rows


def pitch_tolerance_sweep(pitches: tuple[float, ...] = (95.0, 130.0, 160.0, 180.0, 200.0, 220.0, 240.0, 260.0)) -> list[dict]:
    rows = []
    for pitch in pitches:
        pipeline = Pipeline()
        pipeline.barge_turn(pitch=pitch)
        rows.append(
            {
                "pitch": pitch,
                "octaves": abs(math.log2(pitch / 180.0)),
                "accepted": len(pipeline.controller.barges),
                "rejected": len({entry["turn"] for entry in pipeline.controller.rejections}),
            }
        )
    return rows


def run(output: str | Path = DEFAULT_OUTPUT) -> dict:
    scenarios = [
        Scenario("clean turn", 5, lambda p: p.clean_turn(), False),
        Scenario("barge in", 3, lambda p: p.barge_turn(), True),
        Scenario("barge inside the hangover", 3, lambda p: p.quick_barge_turn(), True),
        Scenario("noise only", 5, lambda p: p.noise_turn(), False),
        Scenario("second speaker", 5, lambda p: p.second_speaker_turn(), False),
    ]
    results = [_run_scenario(scenario) for scenario in scenarios]
    report = {
        "results": results,
        "sweep": noise_sweep(),
        "hangover": hangover_sweep(),
        "pitches": pitch_tolerance_sweep(),
    }
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text(render(results, report["sweep"], report["hangover"], report["pitches"]))
    return report


def render(
    results: list[dict],
    sweep: list[dict] | None = None,
    hangover: list[dict] | None = None,
    pitches: list[dict] | None = None,
) -> str:
    lines = [
        "# Stage latency and interruption behaviour",
        "",
        "Command: `python -m voice_loop eval`",
        "",
        "Every latency below is measured in wall clock time from the end of the user's speech, not from the end of voice "
        "activity detection, because timing from the detector hides the delay between the last speech frame and the "
        "decision to stop listening.",
        "",
        "| Scenario | Turns | ASR p50 | ASR p95 | First token p50 | First token p95 | First audio p50 | First audio p95 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in results:
        def fmt(values: list[float], fraction: float) -> str:
            return f"{_percentile(values, fraction):.1f} ms" if values else "n/a"

        lines.append(
            f"| {row['name']} | {row['turns']} | {fmt(row['asr'], 0.5)} | {fmt(row['asr'], 0.95)} | "
            f"{fmt(row['token'], 0.5)} | {fmt(row['token'], 0.95)} | {fmt(row['audio'], 0.5)} | {fmt(row['audio'], 0.95)} |"
        )
    lines.extend(
        [
            "",
            "| Scenario | Barge ins | Rejected as another voice | Cancellations | Median decision delay | False interruptions |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for row in results:
        delay = f"{statistics.median(row['barge_delays']):.1f} ms" if row["barge_delays"] else "n/a"
        false = 0 if row["expected"] else row["barges"]
        lines.append(
            f"| {row['name']} | {row['barges']} | {row['rejections']} | {row['cancellations']} | {delay} | {false} |"
        )
    lines.extend(
        [
            "",
            "A barge in counts as false when it happens in a scenario where the user did not speak, which here means the "
            "noise and second speaker rows. Both run five attempts, so the false interruption rate is that count over five.",
            "",
            "One reading note on the first table. In the four scenarios with a live microphone the model and speech stages "
            "share the loop with incoming audio, so their timings include that sharing and read higher than the clean turn "
            "row, which is the uncontended number. That is a property of this single threaded harness, not of the stages.",
            "",
            "## Background noise the fixed gate cannot survive",
            "",
            "The same scenario at rising noise levels, with a fixed gate against one that calibrates a noise floor from its first frames. "
            "Both now interrupt at every level above the quietest, because the microphone runs its own detector and that detector "
            "calibrates on the silence before the noise starts, so it has nothing to calibrate against. An earlier version of this "
            "table showed the adaptive gate holding, and that was measured when the microphone shared the user's detector, which had "
            "already heard speech. The correction is the point: the floor only helps if the noise is present while it calibrates:",
            "",
            "| Noise amplitude | Fixed gate interruptions | Adaptive gate interruptions |",
            "| --- | ---: | ---: |",
            *[
                f"| {row['amplitude']:.3f} | {row['fixed']} | {row['adaptive']} |"
                for row in (sweep or [])
            ],
            "",
            "## What the hangover costs and what it buys",
            "",
            "The hangover is how long the detector waits after the last speech frame before it declares the turn over. It is most of "
            "the latency above, and it is the thing that stops the assistant interrupting the user at a breath. The last column is "
            "whether the detector ended the turn at a 150 ms pause in the middle of the utterance and then heard speech again, which "
            "is a cut off:",
            "",
            "| Hangover frames | Hangover ms | First audio ms | Cut off at the pause |",
            "| ---: | ---: | ---: | ---: |",
            *[
                f"| {row['hangover']} | {row['hangover'] * 20} | {row['latency']:.1f} | {row['cut_off']} |"
                if row["latency"] is not None
                else f"| {row['hangover']} | {row['hangover'] * 20} | n/a | {row['cut_off']} |"
                for row in (hangover or [])
            ],
            "",
            "## How far the pitch gate lets the user drift",
            "",
            "The gate compares the interrupting voice against the pitch the user was speaking at. A user who comes back in at a different pitch, "
            "because they raised their voice or the estimate moved, should still be heard, so the sweep below walks the interrupting pitch away "
            "from the user's own, in both directions, and shows where the gate closes. The user speaks at 180 Hz in this scenario, and the "
            "threshold is 0.3 octaves:", "",
            "| Interrupting pitch | Octaves from the user | Accepted | Rejected |",
            "| ---: | ---: | ---: | ---: |",
            *[
                f"| {row['pitch']:.0f} Hz | {row['octaves']:.2f} | {row['accepted']} | {row['rejected']} |"
                for row in (pitches or [])
            ],
            "",
            "What these numbers are not. The speech recogniser, the language model and the speech synthesiser are scripted "
            "stand ins that return fixed text and synthetic frames, so their timings show the shape of the pipeline rather "
            "than the speed of a real stack. The voice activity detector and the barge in decision are real and run on real "
            "audio, so the interruption behaviour and the detection delay are measurements rather than simulations.",
            "",
        ]
    )
    return "\n".join(lines)
