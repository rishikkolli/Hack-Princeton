"""Command-line entry point: ``python -m aurora``."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from .conversation import report_lines, run_conversation
from .matcher import assess
from .speech import TextIO, VoiceIO


def _write_log(path: Path, session: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "transcript": session["transcript"],
        "status": session["status"],
        "conditions": [c.id for c in session["result"].conditions] if session["result"] else [],
    }
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aurora", description="Aurora: describe your symptoms, get reliable articles.")
    parser.add_argument("--voice", action="store_true", help="talk to Aurora with your microphone")
    parser.add_argument("--once", metavar="TEXT", help="assess one description and exit, e.g. --once 'fever and a cough'")
    parser.add_argument("--json", action="store_true", help="with --once, print the result as JSON")
    parser.add_argument("--log", metavar="FILE", type=Path, help="append each session to a JSON-lines file")
    args = parser.parse_args(argv)

    if args.once is not None:
        result = assess(args.once)
        if args.json:
            print(json.dumps(asdict(result), indent=2))
        else:
            for text, _ in report_lines(result):
                print(text)
        return 0

    io = VoiceIO() if args.voice else TextIO()
    try:
        session = run_conversation(io)
    except KeyboardInterrupt:
        print("\nGoodbye!")
        return 130
    if args.log:
        _write_log(args.log, session)
    return 0


if __name__ == "__main__":
    sys.exit(main())
