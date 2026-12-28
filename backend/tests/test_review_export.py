"""The daily review's export: a token opens it, nothing else does; and the limits an unattended review may not move."""
import re
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.ops_routes import router
from ops import review_export

ROOT = Path(__file__).resolve().parents[2]


def _client():
    app = FastAPI()
    app.include_router(router, prefix="/api")
    return TestClient(app)


def test_export_needs_the_token():
    c = _client()
    assert c.get("/api/ops/review-export").status_code == 404
    assert c.get("/api/ops/review-export", headers={"X-Review-Token": "wrong"}).status_code == 404
    r = c.get("/api/ops/review-export?days=3", headers={"X-Review-Token": review_export.token()})
    assert r.status_code == 200
    body = r.json()
    assert body["days"] == 3 and isinstance(body["trades"], list) and "portfolio" in body and "watchdog" in body


def test_token_is_stable_until_rotated():
    t = review_export.token()
    assert review_export.token() == t and len(t) >= 32
    assert review_export.rotate() != t and not review_export.allowed(t)


def test_caddy_leaves_only_the_export_outside_the_password():
    caddy = (ROOT / "deploy" / "Caddyfile").read_text()
    assert "@gated not path /api/ops/review-export\n" in caddy and "basic_auth @gated {" in caddy


def _default(path: str, env: str) -> str:
    m = re.search(r'os\.getenv\("%s",\s*"([^"]*)"\)' % env, (ROOT / path).read_text())
    assert m, f"{env} not found in {path}"
    return m.group(1)


def test_limits_the_unattended_review_may_not_move():
    """docs/review/RUNBOOK.md: capital, the daily risk, the day stop, the caps, the target, the promoted books and real
    execution are the user's. A daily review that changes one of these fails here — it must not edit this test."""
    assert _default("backend/trading/capital.py", "CAPITAL_TOTAL_USD") == "276500"          # −$20k: the burst books retired 2026-12-28 (the owner)
    assert _default("backend/trading/capital.py", "DAILY_TARGET_USD") == "500"
    assert _default("backend/trading/capital.py", "COIN_CAP_PCT") == "4"
    assert _default("backend/trading/risk_budget.py", "DAILY_RISK_PCT") == "22"
    assert _default("backend/trading/risk_budget.py", "DAILY_RISK_STOP_PCT") == "5"
    assert _default("backend/trading/risk_budget.py", "DAILY_RISK_LEG_CAP_PCT") == "1"
    compose = (ROOT / "docker-compose.yml").read_text()
    assert re.search(r"PROMOTED_BOOKS: main,auto,copy_trading,copy_stocks,prop\s", compose)
    assert not re.search(r"LIVE_TRADING_ALLOWED:\s*\"?true", compose) and not re.search(r"PROP_EXEC:\s*\"?(beta|live)", compose)
