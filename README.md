# Draft brief — synthetic sample demo

A public, clickable build of the **Draft brief** app from
[cloud9-draft-brief](https://github.com/Aathi-27/cloud9-draft-brief), running on **generated sample
data** instead of real match data.

**Everything on the page is invented.** The teams, the patches, the series and every pick were made
by `demo/make_synthetic_data.py` from a fixed seed. The page says so in the title, in a banner above
the fold, in the sub-heading and in the footer, and it explains why under "Why this page is synthetic".

## Why it is synthetic

The app is built for professional League of Legends match data. The public dataset for that is
Oracle's Elixir. It carries no redistribution licence, and the statistics inside it are Riot Games'.
Publishing real rows from a personal account would redistribute them, so this demo publishes none.

Instead the app runs on a fake dataset with the same columns and roughly the same shape, so a reader
can click every control and see the real behaviour: shrinkage toward the league rate for the same role
and patch, claims withheld when the shrunk estimate sits inside the league range, and the Fearless
Draft pool shrinking as a series goes on.

- Real code: `kit/brief_app.py` is an unmodified copy of the app from the main project, and
  `demo/build_demo.py` only edits the page's labelling and the backtest panel.
- Sample data: `data/synthetic_games.csv`, generated. Committed so the demo is reproducible; nothing
  in it is sampled from, fitted to, or derived from real match data.
- Champion names are used as factual identifiers only, the same as the main project. No Riot artwork,
  logos or other assets are included.

## The sample, in numbers

10 invented teams, 3 invented patches, 270 series, 962 games, 9,620 player rows, seed 20261224.
Every series is played to its full length, so a Bo3 is always three games and a Bo5 always five, and
the last game of every series has a non-empty Fearless Draft pool. Real data has sweeps as well; this
sample does not, which is one more way it is not a real dataset.

## Rebuild it

Python 3 standard library only, no install step.

```bash
python3 demo/make_synthetic_data.py --out data/synthetic_games.csv
python3 demo/build_demo.py --csv data/synthetic_games.csv --out index.html
python3 demo/check_demo.py index.html
```

`make_synthetic_data.py` is deterministic: same seed, same file. `build_demo.py` regenerates
`index.html`, a single self-contained file with the data embedded as JSON.

## What each file is

| Path | What it is |
|---|---|
| `demo/make_synthetic_data.py` | the generator: invented teams, patches, series and picks, seeded |
| `demo/build_demo.py` | builds `index.html` from the sample and labels it as synthetic |
| `demo/check_demo.py` | checks the labels are present in the built page |
| `kit/brief_app.py` | the app, copied unmodified from the main project |
| `data/synthetic_games.csv` | the generated sample |
| `index.html` | the built demo page, served by GitHub Pages |

## The app itself

Pick a team and a patch and the page returns five role columns, each with the champions that team
actually favours on that patch, the league rate for the same role and patch, the lift in points, and
the count behind it. Where the shrunk estimate sits inside the league range, the claim is withheld
rather than shown as a target. Pick a series and a game and the brief re-solves inside the Fearless
Draft pool, with locked champions struck through.

The method, the walk-forward backtest on real seasons, and the JetBrains build are documented in the
main project: https://github.com/Aathi-27/cloud9-draft-brief

## Licence

MIT. See `LICENSE`.
