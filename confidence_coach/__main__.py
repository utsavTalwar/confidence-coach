"""Command line entry point: `confidence-coach` or `python -m confidence_coach`."""

from __future__ import annotations

import argparse
import os
import threading
import webbrowser

from . import __version__


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="confidence-coach",
        description="Record an answer and get a delivery score. Runs entirely on this computer.",
    )
    parser.add_argument("--host", default=os.environ.get("COACH_HOST", "127.0.0.1"),
                        help="address to listen on (default 127.0.0.1, this computer only)")
    parser.add_argument("--port", type=int, default=int(os.environ.get("COACH_PORT", "8765")),
                        help="port to listen on (default 8765)")
    parser.add_argument("--model", default=None,
                        help="Whisper model: small.en (default, ~500 MB) or base.en (faster, ~150 MB)")
    parser.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args()

    if args.model:
        os.environ["COACH_WHISPER_MODEL"] = args.model  # read when the analyzer is imported

    import uvicorn  # imported late so --help and --version stay fast

    url = f"http://{'localhost' if args.host in ('127.0.0.1', '0.0.0.0') else args.host}:{args.port}"
    print(f"Confidence Coach {__version__} running at {url}  (Ctrl+C to stop)")
    print("The first run downloads the speech model, so the first score can take a minute.")
    if not args.no_browser:
        threading.Timer(1.5, webbrowser.open, args=(url,)).start()
    uvicorn.run("confidence_coach.server:app", host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
