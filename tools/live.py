"""Players' published builds, fresh: one small file per hero for the page the mod asks (settings repository, builds/).

  live.py context --data data/data.json --out context.json     what the mod knows of items, abilities and usual minutes
  live.py fetch --context context.json --out builds            downloads the builds and writes builds/<hero>.json
  live.py fetch --context context.json --data data/data.json   writes them into the mod's own data instead
"""
import argparse
import datetime
import json
from pathlib import Path

from authors import NOTED, author_build, role_of
from builds import download
from collect import get

LEAST = 0.6     # a run that finds far fewer builds than the mod carries is a failure of the source, not news


def context(data):
    items = {i["id"]: i for i in get("assets/items", language="english")}
    by_class = {i["class_name"]: i["id"] for i in items.values()}
    heroes = {str(h["id"]): h for h in get("assets/heroes", language="english")}
    rules = json.loads(Path(__file__).with_name("counters.json").read_text("utf-8"))
    out = {"items": [[i[0], i[4], i[5], items[i[0]]["cost"]] for i in data["items"]],
           "melee": [i[0] for i in data["items"] if i[2] in rules["melee"]], "heroes": {}}
    for key, hero in data["heroes"].items():
        slots = {items[by_class[c]]["name"]: by_class[c] for c in heroes[key]["items"].values() if c in by_class}
        usual = {}
        for style in hero["s"]:
            for item, _, minute, _ in style["s"][2][1]:
                usual.setdefault(data["items"][item][0], minute)
        out["heroes"][key] = {"abilities": [slots[a[0]] for a in hero["a"]], "usual": usual, "had": len(hero["b"]),
                              "styles": [{"t": s["t"], "o": s["o"], "p": s["p"], "r": s["r"], "s": [0, 0, s["s"][2]]} for s in hero["s"]]}
    return out


def shaped(known, published):
    """{hero: its builds}, items as places in known["items"]."""
    index = {i[0]: k for k, i in enumerate(known["items"])}
    catalog = [{"id": i[0], "item_tier": i[2]} for i in known["items"]]
    slot_of, cost_of = {i[0]: i[1] for i in known["items"]}, {i[0]: i[3] for i in known["items"]}
    out = {}
    for key, hero in known["heroes"].items():
        usual = {int(i): at for i, at in hero["usual"].items()}
        found = [author_build(b, usual, index, catalog, hero["abilities"], hero["styles"], known["melee"], slot_of, cost_of)
                 for b in published if b["hero_id"] == int(key)]
        out[key] = [dict(b, r=role_of(b, hero["styles"])) for b in found if b]
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["context", "fetch"])
    parser.add_argument("--data", type=Path)
    parser.add_argument("--context", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.what == "context":
        args.out.write_text(json.dumps(context(json.loads(args.data.read_text("utf-8"))), separators=(",", ":")), "utf-8")
        return
    known = json.loads(args.context.read_text("utf-8"))
    heroes = shaped(known, download([{"id": int(k), "player_selectable": True, "disabled": False} for k in known["heroes"]]))
    count, had = sum(map(len, heroes.values())), sum(h["had"] for h in known["heroes"].values())
    print(f"{count} builds of {len(heroes)} heroes, the mod carries {had}; {sum(len(b['say']) for h in heroes.values() for b in h)} notes")
    if count < LEAST * had:
        raise SystemExit("too few builds: nothing is written")
    if args.data:
        data = json.loads(args.data.read_text("utf-8"))
        for key, builds in heroes.items():
            # The mod's file carries the notes of the most played builds only; it asks the page for the others.
            data["heroes"][key]["b"] = [b if k < NOTED else {x: y for x, y in b.items() if x != "say"} for k, b in enumerate(builds)]
        args.data.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8")
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        ids, today = [i[0] for i in known["items"]], datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        for key, builds in heroes.items():
            if not builds:
                continue                                # yesterday's file is better than an empty one
            used = sorted({r[0] for b in builds for r in b["s"][2][1]} | {k for b in builds for k in b["say"]} | {k for b in builds for k in b["m"]})
            place = {k: at for at, k in enumerate(used)}
            packed = [dict(b, m=[place[k] for k in b["m"]], s=[[place[r[0]], *r[1:]] for r in b["s"][2][1]], n=b["s"][2][2:],
                           say={place[k]: v for k, v in b["say"].items()}) for b in builds]
            (args.out / f"{key}.json").write_text(json.dumps({"v": 1, "d": today, "i": [ids[k] for k in used], "b": packed}, separators=(",", ":")), "utf-8")


if __name__ == "__main__":
    main()
