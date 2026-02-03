from flask import Flask, render_template, request, jsonify
import requests
import redis
import json
import os
import random
import sys
import traceback

app = Flask(__name__)

# Connect to Redis
redis_host = os.environ.get('REDIS_HOST', 'redis')
r = redis.Redis(host=redis_host, port=6379, db=0, decode_responses=True)

WIKI_API = "https://en.wikipedia.org/w/api.php"

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/feed')
def get_feed():
    mode = request.args.get('mode', 'random')
    query = request.args.get('query', '')
    offset = request.args.get('offset', 0)

    # Cache Keys
    if mode == 'search':
        cache_key = f"search:{query}:{offset}"
        ttl = 3600 # 1 hour
    else:
        # Use the client-provided offset (page count) to bucket random results.
        # This ensures scrolling gets fresh content (page 1 != page 2),
        # while still caching that specific page "slot" for a short time.
        cache_key = f"random:feed:{offset}" 
        ttl = 600 # 10 mins (so if you scroll back up or reload, it's fast)

    # Check Cache
    try:
        cached_data = r.get(cache_key)
        if cached_data:
            print(f"Cache Hit: {cache_key}", file=sys.stderr)
            return jsonify(json.loads(cached_data))
    except Exception as e:
        print(f"Redis Error: {e}", file=sys.stderr)

    print(f"Cache Miss: {cache_key}", file=sys.stderr)

    # Fetch from Wikipedia
    params = {
        "action": "query",
        "format": "json",
        "prop": "extracts|pageimages",
        "exintro": True,
        "explaintext": True,
        "pithumbsize": 1000
    }

    if mode == 'search':
        params["generator"] = "search"
        params["gsrsearch"] = query
        params["gsrlimit"] = 10
        params["gsroffset"] = offset
    else:
        params["generator"] = "random"
        params["grnnamespace"] = 0
        params["grnlimit"] = 10

    headers = {
        "User-Agent": "WikiStream/1.0 (https://github.com/azzar_budiyanto; contact@example.com) python-requests/2.32"
    }

    try:
        print(f"Requesting: {WIKI_API} Params: {params}", file=sys.stderr)
        resp = requests.get(WIKI_API, params=params, headers=headers, timeout=10)
        
        print(f"Upstream Status: {resp.status_code}", file=sys.stderr)
        
        if resp.status_code != 200:
            return jsonify({"error": f"Upstream API Error: {resp.status_code}"}), 502

        data = resp.json()
        
        # Save to Cache
        try:
            r.setex(cache_key, ttl, json.dumps(data))
        except Exception as e:
             print(f"Redis Set Error: {e}", file=sys.stderr)
        
        return jsonify(data)

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)