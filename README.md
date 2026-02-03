# WikiStream

A Twitter-style infinite scroll for Wikipedia, built with Flask, Tailwind CSS, and Redis.

## Features
- **Infinite Scroll:** Endless stream of Wikipedia articles.
- **Search:** Instant search with "infinite load" for results.
- **Glassmorphism UI:** Modern, dark-mode-first design.
- **Caching:** Redis-backed caching to protect the Wikipedia API and ensure speed.
- **Dockerized:** One-command deployment.

## Stack
- **Frontend:** HTML5, Tailwind CSS (via CDN), Vanilla JS
- **Backend:** Python (Flask), Gunicorn
- **Database:** Redis (Alpine) for caching

## Usage

### Run with Docker (Recommended)
```bash
docker compose up -d --build
```
Access at: `http://localhost:5052`

### Run Locally (Dev)
Requires Python 3.9+ and a running Redis instance.

```bash
pip install -r requirements.txt
export REDIS_HOST=localhost
python app.py
```

## API Endpoints
- `GET /api/feed?mode=random&offset=0` - Get random articles (cached by page slot).
- `GET /api/feed?mode=search&query=SpaceX&offset=0` - Search articles.

## License
MIT
