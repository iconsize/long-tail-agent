"""Offline unit tests for the rule engine (no network, no API key)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agent import why_did_it_move  # noqa: E402


def base(**over):
    m = {"changes_pct": {"1h": 0.5, "24h": 8.0, "7d": 12.0, "30d": 20.0},
         "volume_to_mcap": 0.1, "volume_24h_usd": 1_000_000, "trending_rank": 3,
         "sentiment_votes_up_pct": 80, "ath_change_pct": -40.0, "ath_usd": 10,
         "categories": ["Solana Ecosystem"], "market_cap_rank": 50, "max_supply": 100,
         "top_exchanges": [{"exchange": "ExampleEX", "pair": "ABC/USDT",
                            "volume_usd": 500_000, "trust_score": "green"}]}
    m.update(over)
    return m


def test_up_move_has_evidence():
    verdict, ev, flags = why_did_it_move(base())
    assert "up" in verdict and len(ev) >= 4


def test_thin_long_tail_flagged():
    _v, _e, flags = why_did_it_move(base(volume_to_mcap=0.4, market_cap_rank=900, max_supply=None))
    assert any("25%" in f for f in flags)
    assert any("long-tail" in f for f in flags)


def test_flat_verdict():
    m = base()
    m["changes_pct"] = {"1h": 0.1, "24h": 0.4, "7d": -1.0, "30d": 2.0}
    verdict, _e, _f = why_did_it_move(m)
    assert "flat" in verdict
