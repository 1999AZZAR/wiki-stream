from flask import Flask, render_template, request, jsonify
import requests
import redis
import json
import os
import random
import sys
import traceback
from datetime import datetime, timedelta

app = Flask(__name__)

# Connect to Redis
redis_host = os.environ.get('REDIS_HOST', 'redis')
r = redis.Redis(host=redis_host, port=6379, db=0, decode_responses=True)

WIKI_API = "https://en.wikipedia.org/w/api.php"

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/trends')
def get_trends():
    # Cache key for trends (refresh every 3 hours)
    cache_key = "trends:daily"
    ttl = 10800 

    try:
        cached_data = r.get(cache_key)
        if cached_data:
            return jsonify(json.loads(cached_data))
    except Exception as e:
        print(f"Redis Error: {e}", file=sys.stderr)

    # Fetch "Most Read" from Wikipedia Feed API
    yesterday = datetime.now() - timedelta(days=1)
    date_str = yesterday.strftime("%Y/%m/%d")
    url = f"https://api.wikimedia.org/feed/v1/wikipedia/en/most-read/{date_str}"
    
    headers = {
        "User-Agent": "WikiStream/1.0 (https://github.com/azzar_budiyanto)"
    }

    try:
        resp = requests.get(url, headers=headers, timeout=5)
        if resp.status_code != 200:
             return jsonify({"error": "Failed to fetch trends"}), 502
        
        data = resp.json()
        articles = data.get('articles', [])[:5] # Top 5 trends
        
        # Minify for frontend
        trends = [{
            "title": a['titles']['normalized'],
            "views": a['views'],
            "rank": a['rank']
        } for a in articles]

        r.setex(cache_key, ttl, json.dumps(trends))
        return jsonify(trends)

    except Exception as e:
        print(f"Trend Error: {e}", file=sys.stderr)
        return jsonify([]), 500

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
        cache_key = f"random:feed:{offset}" 
        ttl = 600 # 10 mins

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

@app.route('/wiki/<title>')
def reader(title):
    return render_template('reader.html', title=title)

@app.route('/api/article/<title>')
def get_article(title):
    cache_key = f"article:{title}"
    
    # Try Redis Cache
    try:
        cached = r.get(cache_key)
        if cached:
            return jsonify(json.loads(cached))
    except Exception as e:
        print(f"Redis Error: {e}", file=sys.stderr)

    # Fetch from Wikipedia API
    params = {
        "action": "parse",
        "page": title,
        "format": "json",
        "prop": "text|images|sections|displaytitle",
        "disableeditsection": True,
        "mobileformat": True
    }
    
    headers = {
        "User-Agent": "WikiStream/1.0 (https://github.com/azzar_budiyanto)"
    }

    try:
        resp = requests.get(WIKI_API, params=params, headers=headers, timeout=10)
        data = resp.json()
        
        if "error" in data:
            return jsonify(data), 404

        article_data = data.get("parse", {})
        
        # Cache for 24 hours
        try:
            r.setex(cache_key, 86400, json.dumps(article_data))
        except:
            pass
            
        return jsonify(article_data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)