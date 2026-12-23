#!/usr/bin/env python3
"""Build one self-contained HTML app: pick a team, a patch and a series game, get the brief.

Fearless Draft support: a champion picked by either team in an earlier game of the same series
cannot be picked again, so the brief re-solves inside the shrinking pool.

No server, no build step. Data is embedded as JSON and rendered client side, so the file opens
from disk and works offline, which is what a demo needs.
"""
import csv, json, sys, collections, pathlib

VOCAB = 170
ROLES = ["top", "jng", "mid", "bot", "sup"]
MIN_GAMES = 6
MIN_LIFT = 0.02
TOP_N = 6          # kept per role so the brief can re-solve when champions are locked out
SHOW_N = 3
M = 20.0


def load(path):
    team_picks = collections.defaultdict(collections.Counter)
    league_picks = collections.defaultdict(collections.Counter)
    league_n = collections.Counter()
    series_games = collections.defaultdict(dict)   # series -> game_no -> picks/patch/teams/date
    seen = set()
    with open(path, newline='', encoding='utf-8', errors='ignore') as fh:
        for row in csv.DictReader(fh):
            pos = (row.get('position') or '').strip().lower()
            if pos not in ROLES:
                continue
            champ = (row.get('champion') or '').strip()
            patch = (row.get('patch') or '').strip()
            team = (row.get('teamname') or '').strip()
            gid = row['gameid']
            if not champ or not patch or not team:
                continue
            k = (gid, team, pos)
            if k in seen:
                continue
            seen.add(k)
            team_picks[(team, pos, patch)][champ] += 1
            league_picks[(pos, patch)][champ] += 1
            league_n[(pos, patch)] += 1
            if '_game_' in gid:
                sid, gno = gid.rsplit('_game_', 1)
                try:
                    gno = int(gno)
                except ValueError:
                    continue
                g = series_games[sid].setdefault(gno, {"picks": set(), "patch": patch,
                                                       "teams": set(), "date": (row.get('date') or '')[:10]})
                g["picks"].add(champ)
                g["teams"].add(team)
    return team_picks, league_picks, league_n, series_games


def build_payload(team_picks, league_picks, league_n, m=M):
    out = {}
    for (team, role, patch), counts in team_picks.items():
        n = sum(counts.values())
        if n < MIN_GAMES:
            continue
        lc = league_picks.get((role, patch), collections.Counter())
        ln = league_n.get((role, patch), 0)
        denom = ln + VOCAB if ln else VOCAB
        claims = []
        for champ, c in counts.most_common(TOP_N):
            p_league = (lc[champ] + 1) / denom
            p_shrunk = (c + m * p_league) / (n + m)
            lift = p_shrunk - p_league
            claims.append({"c": champ, "p": round(p_shrunk, 4), "pl": round(p_league, 4),
                           "l": round(lift, 4), "k": c, "n": n,
                           "ok": lift >= MIN_LIFT})
        if not any(x["ok"] for x in claims):
            continue
        out.setdefault(team, {}).setdefault(patch, {})[role] = {"n": n, "claims": claims}
    return out


def build_series(series_games, teams_in_payload):
    """For every series of three or more games, the pool already locked at each game."""
    out = collections.defaultdict(list)
    for sid, games in series_games.items():
        if len(games) < 3:
            continue
        order = sorted(games)
        teams = set()
        for g in games.values():
            teams |= g["teams"]
        if len(teams) != 2:
            continue
        team_list = sorted(teams)
        if not any(t in teams_in_payload for t in team_list):
            continue
        locked, running = {}, []
        for gno in order:
            locked[gno] = sorted(running)
            running = sorted(set(running) | games[gno]["picks"])
        rec = {"id": sid, "teams": team_list, "date": games[order[0]]["date"],
               "patch": games[order[0]]["patch"], "games": order,
               "locked": {str(k): v for k, v in locked.items()},
               "n_locked": {str(k): len(v) for k, v in locked.items()}}
        for t in team_list:
            out[t].append(rec)
    for t in out:
        out[t].sort(key=lambda r: (r["date"], r["id"]), reverse=True)
        out[t] = out[t][:12]
    return dict(out)


HTML = """<!doctype html><html><head><meta charset='utf-8'><title>Draft brief</title>
<style>
:root{--bg:#0e1116;--panel:#161b22;--line:#232b36;--ink:#e6edf3;--dim:#8b949e;--ok:#3fb950;--warn:#d29922;--bar:#1f6feb;--lock:#484f58;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif}
.wrap{max-width:1080px;margin:0 auto;padding:26px 24px 40px}
h1{font-size:21px;margin:0 0 3px;letter-spacing:-.2px}
.sub{color:var(--dim);font-size:13px;margin-bottom:16px}
.pick{display:flex;gap:10px;align-items:flex-end;margin-bottom:18px;flex-wrap:wrap}
label{font-size:10.5px;letter-spacing:.8px;color:var(--dim);display:block;margin-bottom:3px}
select{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:7px 10px;font-size:13px;min-width:120px}
.summary{display:flex;gap:26px;padding:12px 16px;background:var(--panel);border:1px solid var(--line);border-radius:8px;margin-bottom:18px;flex-wrap:wrap}
.summary div{font-size:12px;color:var(--dim)}
.summary b{display:block;font-size:19px;color:var(--ink)}
.grid{display:grid;grid-template-columns:repeat(5,1fr);gap:12px}
.role{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:12px}
.role h2{font-size:11px;letter-spacing:1.2px;color:var(--dim);margin:0 0 2px}
.role .n{font-size:11px;color:var(--dim);margin-bottom:9px}
.claim{margin-bottom:11px}
.name{font-size:13px;font-weight:600;display:flex;justify-content:space-between;gap:6px}
.pct{font-variant-numeric:tabular-nums;white-space:nowrap}
.track{height:6px;background:#30363d;border-radius:3px;margin:4px 0 3px;overflow:hidden}
.fill{height:6px;background:var(--bar)}
.fill.no{background:var(--lock)}
.meta{font-size:10.5px;color:var(--dim);font-variant-numeric:tabular-nums}
.chip{font-size:9.5px;letter-spacing:.6px;padding:1px 5px;border-radius:3px;font-weight:700}
.chip.ok{background:rgba(63,185,80,.16);color:var(--ok)}
.chip.no{background:rgba(210,153,34,.14);color:var(--warn)}
.chip.lk{background:rgba(139,148,158,.16);color:var(--dim)}
.locked{opacity:.45}
.locked .name{text-decoration:line-through}
.bt{margin-top:26px;background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:14px 16px}
.bt h3{font-size:11px;letter-spacing:1.2px;color:var(--dim);margin:0 0 4px}
.bt p{font-size:11.5px;color:var(--dim);margin:0 0 12px;max-width:820px;line-height:1.6}
.bt table{border-collapse:collapse;font-size:12px;font-variant-numeric:tabular-nums}
.bt th,.bt td{text-align:right;padding:4px 12px 4px 0;border-bottom:1px solid var(--line)}
.bt th{color:var(--dim);font-weight:500;font-size:10.5px;letter-spacing:.6px}
.bt td:first-child,.bt th:first-child{text-align:left}
.bt td+td,.bt th+th{text-align:left;padding-left:22px}
.bt .pos{color:var(--ok)}.bt .neg{color:var(--warn)}.bt .zero{color:var(--dim)}
footer{margin-top:20px;padding-top:13px;border-top:1px solid var(--line);color:var(--dim);font-size:11.5px;line-height:1.6}
</style></head><body><div class='wrap'>
<h1 id='title'>Draft brief</h1>
<div class='sub'>Only claims that survive shrinkage against the league rate for the same role and patch are shown as targets. Under Fearless Draft the brief re-solves inside the shrinking pool.</div>
<div class='pick'>
<div><label>TEAM</label><select id='team'></select></div>
<div><label>PATCH</label><select id='patch'></select></div>
<div><label>SERIES</label><select id='series'></select></div>
<div><label>GAME</label><select id='game'></select></div>
</div>
<div class='summary' id='summary'></div>
<div class='grid' id='grid'></div>
<div class='bt'><h3>WHAT THE CLAIMS ARE WORTH, MEASURED</h3>
<p>Walk-forward on two seasons. For each team-patch window the estimator uses only that team's earlier games in the window and is scored on the picks that followed. Cells are the change against the league rate for the same role and patch: log loss in nats, then top-5 hit rate in percentage points, with a 95% interval bootstrapped over windows. Prior strength is chosen per window, which is why it is a column and not a constant.</p>
<table id='bt'></table></div>
<div class='bt' id='build' style='display:none'><h3>BUILT WITH</h3>
<p id='buildline'></p>
<table id='buildtable'></table></div>
<footer>Each figure is measured on this team's games on this patch and shrunk toward the league rate for the same role and patch. Where the shrunk estimate sits inside the league range the claim is withheld rather than shown as a target. Bars are scaled to a 35% ceiling. Fearless lock-outs are the champions actually picked by either team in earlier games of that series. Source: Oracle's Elixir match data.</footer>
</div>
<script>
const BUILD = __BUILD__;
const DATA = __DATA__;
const SERIES = __SERIES__;
const ROLES = ['top','jng','mid','bot','sup'];
const LABEL = {top:'TOP',jng:'JUNGLE',mid:'MID',bot:'BOT',sup:'SUPPORT'};
const CAP = 170;
const teams = Object.keys(DATA).sort();
const tSel=document.getElementById('team'), pSel=document.getElementById('patch'),
      sSel=document.getElementById('series'), gSel=document.getElementById('game');
teams.forEach(t=>{const o=document.createElement('option');o.value=t;o.textContent=t;tSel.appendChild(o);});
function pk(p){return p.split('.').map(x=>parseInt(x,10)||0);}
function patches(t){return Object.keys(DATA[t]).sort((a,b)=>{const A=pk(a),B=pk(b);for(let i=0;i<Math.max(A.length,B.length);i++){const d=(B[i]||0)-(A[i]||0);if(d)return d;}return 0;});}
function fillPatches(){pSel.innerHTML='';patches(tSel.value).forEach(p=>{const o=document.createElement('option');o.value=p;o.textContent='patch '+p;pSel.appendChild(o);});}
function fillSeries(){
  sSel.innerHTML='';
  const o0=document.createElement('option'); o0.value=''; o0.textContent='no series'; sSel.appendChild(o0);
  (SERIES[tSel.value]||[]).forEach((s,i)=>{
    const opp = s.teams.filter(t=>t!==tSel.value).join(' / ');
    const o=document.createElement('option'); o.value=String(i);
    o.textContent = s.date+' vs '+opp+' (Bo'+s.games.length+')';
    sSel.appendChild(o);
  });
}
function currentSeries(){ const v=sSel.value; return v===''?null:(SERIES[tSel.value]||[])[parseInt(v,10)]; }
function fillGames(){
  gSel.innerHTML='';
  const s=currentSeries();
  if(!s){ const o=document.createElement('option'); o.value=''; o.textContent='-'; gSel.appendChild(o); return; }
  s.games.forEach(g=>{const o=document.createElement('option');o.value=String(g);o.textContent='game '+g;gSel.appendChild(o);});
}
function lockedNow(){
  const s=currentSeries(); if(!s) return [];
  const g=gSel.value; if(!g) return [];
  return s.locked[g]||[];
}
function render(){
  const t=tSel.value, p=pSel.value, roles=DATA[t][p]||{};
  const s=currentSeries();
  document.getElementById('title').textContent = t+' \\u00b7 patch '+p+(s? ' \\u00b7 game '+gSel.value+' vs '+s.teams.filter(x=>x!==t).join(' / '):'');
  const locked = lockedNow();
  const lockedSet = new Set(locked);
  let sup=0, wth=0, miss=0, killed=0;
  let h='';
  ROLES.forEach(r=>{
    h += "<div class='role'><h2>"+LABEL[r]+"</h2>";
    const d=roles[r];
    if(!d){ h += "<div class='meta' style='color:var(--warn)'>withheld: too few games on this patch</div></div>"; miss++; return; }
    h += "<div class='n'>"+d.n+" games on this patch</div>";
    const shown=[], gone=[];
    d.claims.forEach(c=>{ if(lockedSet.has(c.c)) gone.push(c); else if(shown.length<3) shown.push(c); });
    killed += gone.length;
    shown.forEach(c=>{
      const ok=c.ok; if(ok) sup++; else wth++;
      const w=Math.max(3,Math.min(100,c.p/0.35*100));
      h += "<div class='claim'><div class='name'><span>"+c.c+"</span><span class='pct'>"+(c.p*100).toFixed(1)+"%</span></div>"+
           "<div class='track'><div class='fill"+(ok?'':' no')+"' style='width:"+w+"%'></div></div>"+
           "<div class='meta'>league "+(c.pl*100).toFixed(1)+"% \\u00b7 lift "+(c.l>0?'+':'')+(c.l*100).toFixed(1)+"pp \\u00b7 "+c.k+"/"+c.n+" "+
           "<span class='chip "+(ok?'ok':'no')+"'>"+(ok?'TARGET':'WITHHELD')+"</span></div></div>";
    });
    gone.slice(0,2).forEach(c=>{
      h += "<div class='claim locked'><div class='name'><span>"+c.c+"</span><span class='pct'>"+(c.p*100).toFixed(1)+"%</span></div>"+
           "<div class='meta'>"+c.k+"/"+c.n+" in this window <span class='chip lk'>LOCKED</span></div></div>";
    });
    if(!shown.length && !gone.length) h += "<div class='meta' style='color:var(--warn)'>no claim survives</div>";
    h += "</div>";
  });
  document.getElementById('grid').innerHTML = h;
  const pool = s ? (CAP - locked.length) : CAP;
  document.getElementById('summary').innerHTML =
    "<div><b>"+sup+"</b>claims supported</div>"+
    "<div><b>"+wth+"</b>withheld, inside league range</div>"+
    "<div><b>"+miss+"</b>roles withheld, too few games</div>"+
    "<div><b>"+pool+"</b>champions still available"+(s?"":" (no series picked)")+"</div>"+
    "<div><b>"+killed+"</b>claims removed by Fearless lock-outs</div>";
}
tSel.addEventListener('change',()=>{fillPatches();fillSeries();fillGames();render();});
pSel.addEventListener('change',render);
sSel.addEventListener('change',()=>{
  const s=currentSeries();
  if(s && s.patch && DATA[tSel.value][s.patch]){ pSel.value=s.patch; }
  fillGames(); render();
});
gSel.addEventListener('change',render);
fillPatches(); fillSeries(); fillGames(); render();
const BT={cols:['prior','2024 dLL','2024 dT5','2025H1 dLL','2025H1 dT5'],rows:[
 ['m=5',['-0.1351','[-0.1529,-0.1159]'],['+2.27pp','[+1.40,+3.06]'],null,null],
 ['m=10',['-0.1859','[-0.2007,-0.1733]'],['+3.17pp','[+2.39,+3.84]'],['-0.0078','[-0.0255,+0.0087]'],['-1.18pp','[-2.43,-0.04]']],
 ['m=20',['-0.1816','[-0.1913,-0.1723]'],['+4.02pp','[+3.46,+4.59]'],['-0.0579','[-0.0702,-0.0443]'],['+0.70pp','[-0.06,+1.65]']],
 ['m=40',['-0.1441','[-0.1522,-0.1371]'],['+3.55pp','[+2.98,+4.13]'],['-0.0635','[-0.0724,-0.0558]'],['+1.12pp','[+0.44,+1.85]']]],
 note:'2024: 1,090 windows, baseline log loss 2.9575, top-5 60.3%. 2025 first half: 685 windows, baseline 3.2045, top-5 46.5%. Raw team pick rate loses to the baseline in both seasons, so it is not shown as a product claim.'};
(function(){let h='<tr>'+BT.cols.map(c=>'<th>'+c+'</th>').join('')+'</tr>';
 BT.rows.forEach(r=>{h+='<tr><td>'+r[0]+'</td>';
  for(let i=1;i<5;i++){const cell=r[i];
   if(!cell){h+='<td class="zero">-</td>';continue;}
   const v=parseFloat(cell[0]);const cls=v>0?'pos':(v<0?'neg':'zero');
   h+='<td class="'+cls+'">'+cell[0]+' <span style="color:var(--dim)">'+cell[1]+'</span></td>';}
  h+='</tr>';});
 h+='<tr><td colspan="5" style="border:0;padding-top:9px;color:var(--dim);font-size:11px;text-align:left">'+BT.note+'</td></tr>';
 document.getElementById('bt').innerHTML=h;})();
(function(){
  if(!BUILD || !BUILD.ide) return;
  const el=document.getElementById('build'); el.style.display='block';
  document.getElementById('buildline').textContent = BUILD.note || '';
  let h='<tr><th>Tool</th><th>What it did</th></tr>';
  (BUILD.steps||[]).forEach(r=>{ h+='<tr><td>'+r.tool+'</td><td>'+r.what+'</td></tr>'; });
  document.getElementById('buildtable').innerHTML=h;
})();
</script></body></html>"""


def main():
    path = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "app.html"
    tp, lp, ln, sg = load(path)
    payload = build_payload(tp, lp, ln)
    series = build_series(sg, payload)
    manifest = {}
    mp = pathlib.Path(__file__).with_name("build.json")
    if mp.exists():
        manifest = json.loads(mp.read_text())
    html = (HTML.replace("__DATA__", json.dumps(payload))
                .replace("__SERIES__", json.dumps(series))
                .replace("__BUILD__", json.dumps(manifest)))
    open(out, "w").write(html)
    print(f"wrote {out}: {len(payload)} teams, {sum(len(p) for p in payload.values())} team-patch windows, "
          f"{sum(len(v) for v in series.values())} series records")


if __name__ == "__main__":
    main()
