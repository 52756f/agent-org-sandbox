#!/usr/bin/env python3
"""Live reader for the Superhirn JSONL event log."""

import argparse
import json
import os
import time
from pathlib import Path


def _render(line: str) -> str:
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        return line.rstrip()
    event = data.get("event", "?")
    iso = data.get("iso", "")
    compact = {k: v for k, v in data.items() if k not in ("ts", "iso", "event")}
    payload = json.dumps(compact, ensure_ascii=False, default=str)
    return f"{iso} [{event}] {payload}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Superhirn Event-Log-Reader")
    parser.add_argument("--follow", "-f", action="store_true", help="Datei live verfolgen")
    parser.add_argument("--event-log", default=os.environ.get("SUPERHIRN_EVENT_LOG", "/tmp/superhirn-events.jsonl"))
    parser.add_argument("--tail", type=int, default=0, help="Nur die letzten N Zeilen ausgeben")
    args = parser.parse_args()

    path = Path(args.event_log)
    if not path.exists():
        print(f"(noch keine Events: {path})")
        if not args.follow:
            return 0

    if args.tail and path.exists():
        lines = path.read_text(encoding="utf-8").splitlines()[-args.tail:]
        for line in lines:
            print(_render(line))
        if not args.follow:
            return 0

    fh = None
    last_inode = None
    while True:
        if not path.exists():
            fh = None
            last_inode = None
            if not args.follow:
                break
            time.sleep(0.2)
            continue
        current_inode = path.stat().st_ino
        if current_inode != last_inode:
            if fh is not None:
                fh.close()
            fh = path.open("r", encoding="utf-8")
            last_inode = current_inode
        line = fh.readline()
        if line:
            print(_render(line))
        elif not args.follow:
            break
        else:
            time.sleep(0.2)
    if fh is not None:
        fh.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
