"""Download the published builds strong players really pick, with their win rates (work/builds.json)."""
import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from collect import get


def download(heroes, min_badge=91, per_hero=20):
    playable = {h["id"] for h in heroes if h["player_selectable"] and not h["disabled"]}
    since = int(time.time()) // 86400 * 86400 - 28 * 86400
    stats = get("analytics/hero-build-stats", min_average_badge=min_badge, min_matches=40, min_unix_timestamp=since)
    chosen = []
    for hero in playable:
        rows = sorted((s for s in stats if s["hero_id"] == hero), key=lambda s: -s["matches"])
        chosen += rows[:per_hero]

    def load(row):
        found = get("builds", hero_id=row["hero_id"], build_id=row["hero_build_id"], only_latest="true", limit=1)
        return {**row, "build": found[0]["hero_build"], "favorites": found[0].get("num_favorites") or 0} if found else None

    with ThreadPoolExecutor(6) as pool:
        builds = [b for b in pool.map(load, chosen) if b]
    authors = sorted({b["build"]["author_account_id"] for b in builds})
    names = {}
    for start in range(0, len(authors), 50):
        for player in get("players/steam", account_ids=",".join(map(str, authors[start:start + 50]))):
            names[player["account_id"]] = player["personaname"]
    for build in builds:
        build["author"] = names.get(build["build"]["author_account_id"], "")
    return builds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--heroes", type=Path, required=True)
    parser.add_argument("--min-badge", type=int, default=91)
    parser.add_argument("--per-hero", type=int, default=20)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    builds = download(json.loads(args.heroes.read_text("utf-8")), args.min_badge, args.per_hero)
    args.out.write_text(json.dumps(builds, ensure_ascii=False), "utf-8")
    print(len(builds), "builds")


if __name__ == "__main__":
    main()
