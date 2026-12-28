"""Published builds of players in the shape the mod uses. Shared by bake.py and live.py."""
import math
import re

NOTED = 20      # builds per hero whose notes are packed into the mod
NOTE = 220      # longest author's note kept, in characters


def text(line, longest):
    """Plain words on one line: nothing the game could take for markup, a token or an address."""
    line = re.sub(r"(?:https?://|www\.)\S+", "", line)
    line = re.sub(r"\s+", " ", re.sub(r"[<>#{}\x00-\x1f\u200b-\u200f\u202a-\u202e\u2066-\u2069]", " ", line)).strip()
    return line if len(line) <= longest else line[:longest - 1].rstrip() + "…"


# Strangers write the notes. One with swearing, a slur or sexual words is left out whole; a build named with a slur is not shown.
SLUR = re.compile(r"n[i1]gg|fagg?[oi]t|\bfags?\b|retard|\btrann(?:y|ies)|\bkikes?\b|\bchinks?\b|\bspics?\b|\brap(?:e[ds]?|ist|ing)\b|hitler|\bnazi|"
                  r"н[еи]гр(?!о[тз]|а[нл])|нигг?[еа]р?|\bп[ие]д[оа]?р|\bхач|\bжид(?!к)|\bчурк|\bхохл|даун(?!т)|дебил|изнасил|гитлер|нацист", re.I)
RUDE = re.compile(r"f+u+c*k|sh[i1]t|bitch|cunt|\bcocks?\b|\bdick|puss(?:y|ies)|\bcum(?:s|ming)?\b|\bporn|\bsex(?:y|ual)?\b|whore|\bslut|\bpenis|\btits?\b|\bboob|jerk(?:ing)? off|\bkys\b|kill yourself|"
                  r"\b(?:за|на|вы|у|до|о[тб]ъ?|ра[зс]ъ?|съ|подъ?|по|про|при|из|не)?[её]б[аеиулнё]|\b[её]б|о[её]б\b|ху[йяеёиюл](?!д)|пизд|бля[дт]?\b|бляд|\bсук[аи]\b|муд[аио][кл]|г[оа]нд[оа]н|трус(?:ик|ы)|\bсекс|\bчлен|\bжоп|дерьм|говн|\bсиськ|\bср[аа]ть|залуп|дроч", re.I)
FOREIGN = re.compile(r"[\u0600-\u06ff\u0e00-\u0e7f\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


def note_of(line):
    """An author's note worth showing: words, in letters readers of English or Russian know, and decent ones."""
    note = text(line or "", NOTE)
    letters = sum(c.isalpha() for c in note)
    return "" if letters < 3 or SLUR.search(note) or RUDE.search(note) or FOREIGN.search(note) else note


def play_type(items, melee, slot_of, cost_of):
    """gun / spirit / melee / hybrid / tank, from what the style really spends souls on."""
    souls = [0.0, 0.0, 0.0]
    for item in items:
        souls[slot_of[item["id"]]] += item["pick"] * cost_of[item["id"]]
    if sum(item["pick"] for item in items if item["id"] in melee) >= 2.1:
        return "melee"
    total = sum(souls)
    if souls[1] / total > 0.5 and max(souls[0], souls[2]) / total < 0.36:
        return "tank"
    gun = souls[0] / (souls[0] + souls[2])
    return "gun" if gun > 0.6 else "spirit" if gun < 0.4 else "hybrid"


# Group names by which authors say "only if you need it" without marking the group optional.
SPARE = re.compile(r"option|situation|if need|luxury|niche|choose|pick|swap|test|sell|counter|опц|ситуа|продаж|выбор|по желан", re.I)


def author_build(entry, usual, index, catalog, slots, styles, melee, slot_of, cost_of):
    """A published build in the shape of our own styles: the author's order, timed by when players buy such items."""
    if SLUR.search(entry["build"]["name"]):
        return None
    details, core, spare, into, say = entry["build"]["details"], [], [], {}, {}
    for group in details["mod_categories"]:
        found = [m for m in group["mods"] if m["ability_id"] in index]
        for mod in found:
            if note := note_of(mod.get("annotation")):
                say.setdefault(index[mod["ability_id"]], note)
            if mod.get("imbue_target_ability_id") in slots:
                into[mod["ability_id"]] = slots.index(mod["imbue_target_ability_id"])
        ids = [m["ability_id"] for m in found]
        (spare if group["optional"] or SPARE.search(group["name"]) else core).append(ids)
    tier = {item["id"]: item["item_tier"] for item in catalog}
    minute = lambda i: usual.get(i, [0, 4, 11, 18, 27][tier[i]])
    order = list(dict.fromkeys(i for group in core for i in sorted(group, key=minute)))
    if not 8 <= len(order) <= 32:
        return None
    # Groups follow each other as the author laid them out, so the usual minutes are dealt out in that order.
    timed = dict(zip(order, sorted(minute(i) for i in order)))
    rows = [[index[i], 85, round(at, 1), into.get(i, -1)] for i, at in timed.items()]
    extra = [i for i in dict.fromkeys(i for group in spare for i in group) if i not in timed]
    rows += [[index[i], 20, round(minute(i), 1), into.get(i, -1)] for i in extra]
    steps, count = [], [0, 0, 0, 0]
    for change in (details.get("ability_order") or {}).get("currency_changes") or []:
        if change["ability_id"] in slots and change["delta"] < 0 and count[slots.index(change["ability_id"])] < 4:
            steps.append(slots.index(change["ability_id"]))
            count[steps[-1]] += 1
    items = [{"id": i, "pick": 1} for i in order]
    kind = play_type(items, melee, slot_of, cost_of)
    if len(steps) == 16:
        last = [max(at for at, slot in enumerate(steps) if slot == k) for k in range(4)]
        levels = {"o": sorted(range(4), key=lambda k: last[k]), "p": steps}
    else:
        near = next((s for s in styles if s["t"] == kind), styles[0])
        levels = {"o": near["o"], "p": near["p"]}
    dear = sorted(order, key=lambda i: -cost_of[i])
    return {"t": kind, "m": [index[dear[0]], index[dear[1]]], "f": -1, **levels,
            "s": [0, 0, [0, sorted(rows, key=lambda r: r[2]), round(1000 * entry["wins"] / entry["matches"]), entry["matches"]]],
            "by": [text(entry["build"]["name"], 60) or "?", text(entry["author"], 28), entry["build"]["last_updated_timestamp"] // 86400, entry["build"]["hero_build_id"]],
            "say": say}


def role_of(build, styles):
    """An author's build has no statistics of its own: the role of the hero's style it clearly resembles, or none."""
    if len({s["r"] for s in styles}) == 1:
        return styles[0]["r"]
    vector = lambda s: {r[0]: r[1] for r in s["s"][2][1]}
    def alike(a, b):
        return sum(v * b.get(k, 0) for k, v in a.items()) / math.sqrt(sum(v * v for v in a.values()) * sum(v * v for v in b.values()))
    near = sorted(((alike(vector(build), vector(s)), s["r"]) for s in styles), reverse=True)
    rival = next((x for x, r in near if r != near[0][1]), 0)
    return near[0][1] if near[0][0] >= 0.5 and near[0][0] - rival >= 0.05 else ""
