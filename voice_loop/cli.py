import argparse
import sys

from voice_loop.evaluate import run
from voice_loop.pipeline import Pipeline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="voice_loop")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="run one clean turn and print the stage timings")
    sub.add_parser("barge", help="run one barge in and print the cancellation records")
    sub.add_parser("eval", help="run every scenario and write results/latency.md")
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    if args.command == "eval":
        report = run()
        for row in report["results"]:
            print(f"{row['name']}: turns={row['turns']} barges={row['barges']} cancellations={row['cancellations']}")
        return 0

    pipeline = Pipeline()
    if args.command == "demo":
        pipeline.clean_turn()
        turn = pipeline.controller.turns[-1]
        print(f"transcript: {turn.transcript}")
        print(f"reply: {turn.reply}")
        print(f"asr {turn.asr_ms:.1f} ms | first token {turn.first_token_ms:.1f} ms | first audio {turn.first_audio_ms:.1f} ms")
        return 0

    pipeline.barge_turn()
    print(f"barges: {pipeline.controller.barges}")
    print(f"cancellations: {pipeline.controller.cancellations}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
