#!/usr/bin/env python3
"""Generate player and session JSON files for a static dashboard.

The script parses Minecraft logs and stats, then writes:
- players.json
- sessions.json

Both are used by the frontend page under web/index.html.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

JOIN_RE = re.compile(
    r"^\[(\d{2}[A-Za-z]{3}\d{4})\s+(\d{2}:\d{2}:\d{2})(?:\.\d+)?\].*?:\s+"
    r"(?P<name>[A-Za-z0-9_]{3,16})\s+joined the game\b"
)

LEFT_RE = re.compile(
    r"^\[(\d{2}[A-Za-z]{3}\d{4})\s+(\d{2}:\d{2}:\d{2})(?:\.\d+)?\].*?:\s+"
    r"(?P<name>[A-Za-z0-9_]{3,16})\s+left the game\b"
)

MONTHS = {
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12,
}


def read_json_safe(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def iter_log_lines(path: Path):
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8", errors="ignore") as f:
            return f.readlines()
    return path.read_text(encoding="utf-8", errors="ignore").splitlines(True)


def parse_ts(dmy: str, hms: str) -> Optional[str]:
    try:
        day = int(dmy[:2])
        month = MONTHS[dmy[2:5]]
        year = int(dmy[5:])
        hour, minute, second = map(int, hms.split(":"))
        return datetime(year, month, day, hour, minute, second).isoformat(
            sep=" ", timespec="seconds"
        )
    except Exception:
        return None


def ticks_to_hours(ticks: int) -> float:
    return round(ticks / 20 / 3600, 2)


def load_usercache(usercache_path: Path) -> dict[str, str]:
    data = read_json_safe(usercache_path)
    out: dict[str, str] = {}
    if isinstance(data, list):
        for item in data:
            if "name" in item and "uuid" in item:
                out[item["name"]] = item["uuid"]
    return out


def load_playtime(stats_dir: Path) -> dict[str, int]:
    out: dict[str, int] = {}
    if not stats_dir.exists():
        return out

    for path in stats_dir.glob("*.json"):
        data = read_json_safe(path)
        try:
            ticks = data["stats"]["minecraft:custom"]["minecraft:play_time"]
            out[path.stem] = ticks
        except Exception:
            pass

    return out


def parse_sessions(logs_dir: Path, name_to_uuid: dict[str, str]) -> list[dict]:
    log_files = []
    if logs_dir.exists():
        for path in logs_dir.glob("*.log*"):
            if "debug" in path.name:
                continue
            log_files.append(path)

    log_files.sort(key=lambda p: p.stat().st_mtime)

    sessions = []
    online: dict[str, dict] = {}

    for path in log_files:
        for line in iter_log_lines(path):
            joined = JOIN_RE.search(line)
            left = LEFT_RE.search(line)

            if not joined and not left:
                continue

            if joined:
                name = joined["name"]
                ts = parse_ts(joined.group(1), joined.group(2))
                if not ts:
                    continue

                if name in online:
                    online[name]["logout_iso"] = ts
                    sessions.append(online[name])

                online[name] = {
                    "name": name,
                    "uuid": name_to_uuid.get(name),
                    "login_iso": ts,
                    "logout_iso": None,
                }

            if left:
                name = left["name"]
                ts = parse_ts(left.group(1), left.group(2))
                if not ts:
                    continue

                if name in online:
                    online[name]["logout_iso"] = ts
                    sessions.append(online.pop(name))
                else:
                    sessions.append(
                        {
                            "name": name,
                            "uuid": name_to_uuid.get(name),
                            "login_iso": None,
                            "logout_iso": ts,
                        }
                    )

    sessions.extend(list(online.values()))

    # Deduplicate rows by (name, login, logout), and keep only entries with login time.
    seen = set()
    deduped = []
    for session in sessions:
        key = (
            session.get("name"),
            session.get("login_iso"),
            session.get("logout_iso"),
        )
        if key in seen:
            continue
        if not session.get("login_iso"):
            continue
        seen.add(key)
        deduped.append(session)

    deduped.sort(key=lambda x: x["login_iso"])
    return deduped


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate ATM9 web data JSON files")
    parser.add_argument("--server-dir", required=True, help="Minecraft server root path")
    parser.add_argument(
        "--out-dir",
        required=True,
        help="Output folder for players.json and sessions.json",
    )
    parser.add_argument(
        "--session-limit",
        type=int,
        default=5000,
        help="Keep only last N sessions in sessions.json",
    )
    args = parser.parse_args()

    server_dir = Path(args.server_dir).resolve()
    out_dir = Path(args.out_dir).resolve()

    world_dir = server_dir / "world"
    stats_dir = world_dir / "stats"
    logs_dir = server_dir / "logs"
    usercache = server_dir / "usercache.json"

    out_players = out_dir / "players.json"
    out_sessions = out_dir / "sessions.json"

    out_dir.mkdir(parents=True, exist_ok=True)

    name_to_uuid = load_usercache(usercache)
    playtime = load_playtime(stats_dir)
    sessions = parse_sessions(logs_dir, name_to_uuid)

    players_agg = {}
    for session in sessions:
        name = session["name"]
        uuid = session.get("uuid") or name_to_uuid.get(name)

        if name not in players_agg:
            ticks = playtime.get(uuid, 0) if uuid else 0
            players_agg[name] = {
                "name": name,
                "uuid": uuid,
                "play_time_ticks": ticks,
                "play_time_hours": ticks_to_hours(ticks),
                "last_login": None,
                "last_logout": None,
                "sessions_count": 0,
            }

        if session.get("login_iso"):
            players_agg[name]["last_login"] = max(
                players_agg[name]["last_login"] or session["login_iso"],
                session["login_iso"],
            )
        if session.get("logout_iso"):
            players_agg[name]["last_logout"] = max(
                players_agg[name]["last_logout"] or session["logout_iso"],
                session["logout_iso"],
            )

        players_agg[name]["sessions_count"] += 1

    players = sorted(players_agg.values(), key=lambda x: x["play_time_ticks"], reverse=True)

    out_players.write_text(
        json.dumps(
            {
                "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
                "players": players,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    out_sessions.write_text(
        json.dumps(
            {
                "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
                "sessions": sessions[-args.session_limit :],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"[OK] players: {len(players)} sessions: {len(sessions)}")


if __name__ == "__main__":
    main()
