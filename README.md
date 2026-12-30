# Pages for the Deadlock mod Itemize Me

- `index.html` keeps the mod's switches in the game's own browser.
- `builds.html` gives the mod the newest published builds of a hero and keeps which build was chosen for each hero.
- `builds/<hero>.json` are these builds. The workflow **Fresh builds** makes them every morning from [deadlock-api.com](https://deadlock-api.com). When the source fails or answers with far fewer builds than usual, yesterday's files stay.
- `party.html` guesses for another mod, Party Marks, who in a match is in a party with whom, and counts the games of these players, in all and by hero. For that it asks deadlock-api.com for the public Steam friends and recent matches of the players of the match, by account number, and keeps nothing.

Apart from `party.html`, nothing about the player is sent anywhere: questions of the mod stay in the part of the address after `#`.

`tools/` is copied from the mod's own `pipeline/`. After a new version of the mod make `tools/context.json` again: `python3 pipeline/live.py context --data data/data.json --out context.json`.
