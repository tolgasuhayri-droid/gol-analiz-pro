import os
import time
import threading
import logging
from pathlib import Path
from flask import Flask, jsonify
import live

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
# Optional persistent disk mount; otherwise data survives only within this instance.
data = Path(os.environ.get('LIVE_DATA_DIR', '/tmp/gol-live'))
data.mkdir(parents=True, exist_ok=True)
live.STATE = data / 'live_state.json'
live.OUT = data / 'live.json'

def loop():
    while True:
        start = time.monotonic()
        try:
            live.run()
        except Exception:
            logging.exception('Live analysis failed')
        time.sleep(max(1, 60 - (time.monotonic() - start)))

@app.get('/')
def health():
    return jsonify(service='gol-analiz-pro', ready=live.OUT.exists())

@app.get('/live.json')
def results():
    if not live.OUT.exists():
        response = jsonify(error='Live data not ready')
        response.status_code = 503
    else:
        import json
        response = jsonify(json.loads(live.OUT.read_text(encoding='utf-8')))
    response.headers['Access-Control-Allow-Origin'] = 'https://tolgasuhayri-droid.github.io'
    response.headers['Cache-Control'] = 'no-store'
    return response

if __name__ == '__main__':
    if not os.environ.get('API_FOOTBALL_KEY'):
        raise RuntimeError('API_FOOTBALL_KEY missing')
    threading.Thread(target=loop, daemon=True).start()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', '10000')), threaded=True, use_reloader=False)
