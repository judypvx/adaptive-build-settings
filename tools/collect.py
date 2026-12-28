"""Download recent high-rank matches from deadlock-api.com and keep only what the mod needs.

One compact line per player:
[match, hero, team, won, duration, badge, account, [[item, bought_s, sold_s, imbued ability], ...], [[ability, step, time_s], ...]]
where step is 0 when the ability is unlocked and 1-3 for each upgrade.
"""
import argparse
import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.deadlock-api.com/v1/"


def get(path, tries=5, **params):
    url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "adaptive-build-mod", "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(request, timeout=300) as response:
                body = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                return json.loads(body)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return []                               # no such matches in this window
            if attempt == tries - 1:
                raise
            time.sleep(15 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as error:
            if attempt == tries - 1:
                raise
            print(f"retry {path}: {error}", flush=True)
            time.sleep(15 * (attempt + 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--days", type=int, default=28)
    parser.add_argument("--min-badge", type=int, default=101)
    parser.add_argument("--max-badge", type=int, default=116)
    parser.add_argument("--every", type=int, default=1, help="Take one 12-hour window out of N (for long periods)")
    parser.add_argument("--limit", type=int, default=10000, help="Most matches to take from every 12 hours")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    for name in ("heroes", "items"):
        for language in ("english", "russian"):
            (args.out / f"{name}_{language}.json").write_text(
                json.dumps(get(f"assets/{name}", language=language), ensure_ascii=False), encoding="utf-8")
    upgrades = {i["id"] for i in json.loads((args.out / "items_english.json").read_text("utf-8")) if i["type"] == "upgrade"}

    end = int(time.time()) // 3600 * 3600
    step = 12 * 3600
    for start in range(end - args.days * 86400, end, step):
        target = args.out / f"matches_{start // step}.jsonl.gz"
        if start // step % args.every or target.exists():
            continue
        matches = get("matches/metadata", include_info="true", include_player_items="true", game_mode="normal",
                      min_average_badge=args.min_badge, max_average_badge=args.max_badge, min_unix_timestamp=start, max_unix_timestamp=start + step - 1,
                      limit=args.limit)
        rows = []
        for match in matches:
            if match.get("not_scored") or match["duration_s"] < 900 or len(match["players"]) != 12:
                continue
            for p in match["players"]:
                items = [[i["item_id"], i["game_time_s"], i["sold_time_s"], i["imbued_ability_id"]]
                         for i in p["items"] if i["item_id"] in upgrades]
                steps, count = [], {}
                for i in p["items"]:
                    if i["item_id"] not in upgrades:
                        count[i["item_id"]] = step_of = count.get(i["item_id"], -1) + 1
                        steps.append([i["item_id"], step_of, i["game_time_s"]])
                rows.append([match["match_id"], p["hero_id"], p["team"], int(p["team"] == match["winning_team"]),
                             match["duration_s"], match["average_badge"], p["account_id"], items, steps])
        temp = target.with_suffix(".tmp")
        with gzip.open(temp, "wt", encoding="utf-8") as file:
            file.writelines(json.dumps(row, separators=(",", ":")) + "\n" for row in rows)
        temp.replace(target)
        print(target.name, len(matches), "matches", flush=True)


if __name__ == "__main__":
    main()
