#!/usr/bin/env python3
"""Generate a synthetic match dataset with the same shape as the real one.

Why this file exists
--------------------
The app in `kit/` is built for professional League of Legends match data. The public dataset for
that is Oracle's Elixir, and it grants no right to redistribute. The statistics inside it are Riot
Games'. So this demo cannot ship real rows, and it does not: every row below is invented.

This script makes a fake dataset with the same columns and roughly the same shape as the real CSV,
so the app can run in public without publishing anything it has no right to publish.

What is generated and what is not
---------------------------------
- Generated: every team, series, game, date, player name, side and pick. The generator injects a
  known team-preference signal so the tool has something to find, plus noise so some claims are
  withheld.
- Not generated, not used: no real match data is read, sampled, fitted or copied anywhere in here.
  Nothing in the output is derived from real play.
- Champion names are used as factual identifiers only, the same as the main project. No Riot
  artwork, logos or other assets are included.

Deterministic: same seed, same file. Re-run it and `git diff` is empty.

    python3 demo/make_synthetic_data.py --out data/synthetic_games.csv
"""
import argparse
import csv
import datetime
import random

ROLES = ["top", "jng", "mid", "bot", "sup"]

# Invented team names. None of these are real organisations.
TEAMS = [
    "Frost Vipers",
    "Iron Kestrels",
    "Lantern Foxes",
    "Meridian Nine",
    "Orbit Jackals",
    "Quarry Owls",
    "Ridge Wardens",
    "Summit Hornets",
    "Tidecallers",
    "Verdant Spire",
]

# Invented patches, so a reader cannot mistake them for real patch numbers.
PATCHES = [
    ("26.1", "Spring", "2026-01-17"),
    ("26.2", "Spring", "2026-02-14"),
    ("26.3", "Summer", "2026-06-13"),
]

# Champion names, used as factual identifiers. One pool per role, as the app expects.
POOL = {
    "top": ["Aatrox", "Camille", "Fiora", "Gnar", "Gragas", "Gwen", "Jax", "Jayce", "K'Sante",
            "Kennen", "Malphite", "Ornn", "Poppy", "Renekton", "Rumble", "Sett", "Sion", "Urgot",
            "Yasuo", "Yone"],
    "jng": ["Jarvan IV", "Lee Sin", "Vi", "Sejuani", "Maokai", "Nidalee", "Nocturne", "Viego",
            "Xin Zhao", "Wukong", "Lillia", "Ivern", "Karthus", "Kindred", "Rek'Sai", "Skarner",
            "Trundle", "Udyr", "Warwick", "Zac"],
    "mid": ["Ahri", "Akali", "Azir", "Corki", "Hwei", "LeBlanc", "Orianna", "Syndra", "Sylas",
            "Taliyah", "Twisted Fate", "Veigar", "Vex", "Viktor", "Zed", "Aurora", "Naafiri",
            "Ryze", "Aurelion Sol", "Anivia"],
    "bot": ["Aphelios", "Ashe", "Caitlyn", "Draven", "Ezreal", "Jhin", "Jinx", "Kai'Sa", "Kalista",
            "Kog'Maw", "Lucian", "Miss Fortune", "Samira", "Sivir", "Tristana", "Twitch", "Varus",
            "Vayne", "Xayah", "Zeri"],
    "sup": ["Alistar", "Bard", "Braum", "Janna", "Karma", "Leona", "Lulu", "Milio", "Nautilus",
            "Nami", "Rakan", "Rell", "Renata Glasc", "Seraphine", "Soraka", "Tahm Kench", "Taric",
            "Thresh", "Yuumi", "Zilean"],
}

PLAYER_TAGS = ["Ace", "Birch", "Cinder", "Drift", "Ember", "Fable", "Glint", "Harrow", "Iris",
               "Juno", "Kestrel", "Lumen", "Moss", "Nova", "Onyx", "Pike", "Quill", "Rune",
               "Slate", "Thorn", "Umber", "Vale", "Wisp", "Yarrow"]


def role_weights(rng):
    """A popularity curve per role: a few champions are common, most are rare."""
    weights = {}
    for role in ROLES:
        pool = POOL[role][:]
        rng.shuffle(pool)
        weights[role] = {champ: 1.0 / ((i + 1) ** 0.85) for i, champ in enumerate(pool)}
    return weights


def comfort_picks(rng, weights, previous=None):
    """Two comfort champions per role. Carried across patches most of the time, so patches drift."""
    out = {}
    for role in ROLES:
        if previous and rng.random() < 0.65:
            out[role] = previous[role][:]
        else:
            out[role] = rng.sample(list(weights[role]), 2)
    return out


def sample_champion(rng, role, weights, comfort, used):
    candidates = [c for c in POOL[role] if c not in used]
    if not candidates:
        return None
    w = [weights[role][c] * (5.0 if c in comfort else 1.0) for c in candidates]
    return rng.choices(candidates, weights=w, k=1)[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="data/synthetic_games.csv")
    ap.add_argument("--seed", type=int, default=20261224)
    ap.add_argument("--series-per-pair", type=int, default=2,
                    help="series played by each pair of teams in each patch")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    weights = role_weights(rng)
    teams = TEAMS[:]
    strength = {t: rng.gauss(0, 1) for t in teams}
    player_of = {}
    for team in teams:
        player_of[team] = {role: "%s %s" % (rng.choice(PLAYER_TAGS), team.split()[0])
                           for role in ROLES}

    rows = []
    series_no = 0
    comfort_by_patch = {}
    for patch, split, start in PATCHES:
        start_date = datetime.date.fromisoformat(start)
        comfort = {}
        for team in teams:
            comfort[team] = comfort_picks(rng, weights, comfort_by_patch.get(team))
            comfort_by_patch[team] = comfort[team]

        pairs = [(a, b) for i, a in enumerate(teams) for b in teams[i + 1:]]
        rng.shuffle(pairs)
        day = 0
        for a, b in pairs:
            for rep in range(args.series_per_pair):
                series_no += 1
                best_of = 5 if rng.random() < 0.25 else 3
                need = best_of // 2 + 1
                wins = {a: 0, b: 0}
                blue_first = a if (series_no + rep) % 2 == 0 else b
                date = start_date + datetime.timedelta(days=day)
                day += 1
                gid_base = "SYNTH-%s-%04d" % (patch, series_no)
                game_no = 0
                while wins[a] < need and wins[b] < need:
                    game_no += 1
                    edge = strength[blue_first] - strength[a if blue_first == b else b]
                    p_blue = 1.0 / (1.0 + pow(2.718281828, -0.35 * edge))
                    blue_wins = rng.random() < p_blue
                    winner = blue_first if blue_wins else (a if blue_first == b else b)
                    used = set()
                    for side, team in (("Blue", blue_first),
                                       ("Red", a if blue_first == b else b)):
                        for role in ROLES:
                            champ = sample_champion(rng, role, weights, comfort[team], used)
                            if champ is None:
                                continue
                            used.add(champ)
                            rows.append({
                                "gameid": "%s_game_%d" % (gid_base, game_no),
                                "datacompleteness": "complete",
                                "league": "Synthetic Sample League",
                                "year": 2026,
                                "split": split,
                                "playoffs": 0,
                                "date": "%s 18:00:00" % date.isoformat(),
                                "game": game_no,
                                "patch": patch,
                                "participantid": "%d" % (1 + ROLES.index(role) + (0 if side == "Blue" else 5)),
                                "side": side,
                                "position": role,
                                "playername": player_of[team][role],
                                "playerid": "synth-%s-%s" % (team.split()[0].lower(), role),
                                "champion": champ,
                                "result": 1 if team == winner else 0,
                                "teamname": team,
                                "teamid": "synth-%s" % team.split()[0].lower(),
                            })
                    wins[winner] += 1

    fields = ["gameid", "datacompleteness", "league", "year", "split", "playoffs", "date",
              "game", "patch", "participantid", "side", "position", "playername", "playerid",
              "champion", "result", "teamname", "teamid"]
    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    games = len({r["gameid"] for r in rows})
    series = len({r["gameid"].rsplit("_game_", 1)[0] for r in rows})
    print("wrote %s: %d rows, %d games, %d series, %d teams, %d patches, seed %d"
          % (args.out, len(rows), games, series, len(teams), len(PATCHES), args.seed))


if __name__ == "__main__":
    main()
