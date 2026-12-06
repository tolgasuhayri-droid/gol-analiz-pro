import os, json
from pathlib import Path
from datetime import datetime, timezone
import requests

LEAGUES = {39, 78, 140, 135, 61, 203, 40}
STATE = Path('live_state.json')
OUT = Path('live.json')

def save(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path)

def api(endpoint, **params):
    r = requests.get('https://v3.football.api-sports.io/' + endpoint, params=params,
                     headers={'x-apisports-key': os.environ['API_FOOTBALL_KEY']}, timeout=20)
    r.raise_for_status()
    d = r.json()
    if d.get('errors'):
        raise RuntimeError(str(d['errors']))
    return d['response']

def stats(rows):
    if len(rows) != 2:
        return None
    maps = [{s['type']: s['value'] for s in t['statistics']} for t in rows]
    out = {}
    for key, name in [('shots','Total Shots'), ('target','Shots on Goal'), ('corners','Corner Kicks'), ('inside','Shots insidebox'), ('xg','expected_goals')]:
        try:
            out[key] = sum(float(m[name]) for m in maps)
        except (KeyError, TypeError, ValueError):
            out[key] = None
    return out

def assess(base, current, minute):
    if not 25 <= minute <= 40 or not base or not current:
        return None
    a, b = base['stats'], current['stats']
    if any(x.get(k) is None for x in (a,b) for k in ('shots','target')):
        return None
    # Missing optional metrics are excluded, not interpreted as zero.
    criteria = [(20, b['shots'] >= 9), (25, b['target'] >= 3),
                (15, None if b.get('inside') is None else b['inside'] >= 5),
                (10, None if b.get('corners') is None else b['corners'] >= 4),
                (15, None if b.get('xg') is None else b['xg'] >= .7),
                (15, b['shots']-a['shots'] >= 2 and b['target']-a['target'] >= 1)]
    available = sum(w for w,v in criteria if v is not None)
    if available < 70:
        return None
    return round(100 * sum(w for w,v in criteria if v is True) / available)

def run():
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    state = {k:v for k,v in old.items() if v.get('version') == 2 and v.get('league_id') in LEAGUES}
    now = datetime.now(timezone.utc).isoformat()
    cards = []
    fixtures = api('fixtures', live='all')
    eligible = [f for f in fixtures if f['league']['id'] in LEAGUES]
    print(f'Live fixtures: {len(fixtures)}; selected leagues: {len(eligible)}', flush=True)
    seen = set()
    for f in eligible:
        fid = str(f['fixture']['id']); seen.add(fid)
        status = f['fixture']['status']; minute = status.get('elapsed') or 0
        rec = state.setdefault(fid, {'version':2,'league_id':f['league']['id'],'home':f['teams']['home']['name'],'away':f['teams']['away']['name'],'league':f['league']['name']})
        half = f.get('score',{}).get('halftime') or {}
        if rec.get('selection') and status['short'] != '1H' and all(half.get(k) is not None for k in ('home','away')):
            rec['result'] = 'success' if half['home']+half['away']>0 else 'failure'
        if status['short'] != '1H' or not 1<=minute<=40 or f['goals'] != {'home':0,'away':0}:
            continue
        s = stats(api('fixtures/statistics', fixture=fid))
        snap = {'minute':minute,'stats':s or {},'time':now}
        if s and 15<=minute<=20 and all(s.get(k) is not None for k in ('shots','target')):
            if minute >= rec.get('baseline',{}).get('minute',0):
                rec['baseline'] = snap
        score = assess(rec.get('baseline'),snap,minute)
        if score is not None and score>=80 and not rec.get('selection'):
            rec['selection'] = {'minute':minute,'score':score}
        cards.append({**{k:rec[k] for k in ('home','away','league')},'minute':minute,'baseline':rec.get('baseline'),'current':snap,'score':score,'selection':rec.get('selection')})
        print(f"{rec['home']} - {rec['away']}: {minute} min, score={score}", flush=True)
    for fid,rec in state.items():
        if rec.get('selection') and not rec.get('result') and fid not in seen:
            rows = api('fixtures',id=fid)
            if rows:
                h = rows[0].get('score',{}).get('halftime') or {}
                if all(h.get(k) is not None for k in ('home','away')):
                    rec['result'] = 'success' if h['home']+h['away']>0 else 'failure'
    save(STATE,state)
    save(OUT,{'updated_at':now,'matches':cards,'success':sum(r.get('result')=='success' for r in state.values()),'failure':sum(r.get('result')=='failure' for r in state.values())})
    print(f'Published {len(cards)} matches', flush=True)

if __name__ == '__main__':
    run()
