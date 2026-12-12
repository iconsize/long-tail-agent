#!/usr/bin/env python3
"""Long Tail Agent — token due-diligence / "why did it move?"

CoinGecko API is the core data source. Solana JSON-RPC (read-only) verifies
on-chain mint / network / wallet facts. No trading, no signing, no keys held.

Stdlib only. Works with no API key (public rate limits), a free Demo key,
or a paid/Analyst key supplied via environment variables.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "long-tail-agent/1.0 (+https://github.com/iconsize/long-tail-agent)"
SOLANA_RPCS = [
    os.environ.get("SOLANA_RPC_URL", "").strip(),
    "https://api.mainnet-beta.solana.com",
    "https://solana-rpc.publicnode.com",
]
BASE58_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
_cache: dict[str, tuple[float, object]] = {}


def _env(name: str) -> str:
    # Minimal .env support so judges can copy .env.example to .env
    if name in os.environ:
        return os.environ[name].strip()
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")) as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    if k.strip() == name:
                        return v.strip().strip('"').strip("'")
    except OSError:
        pass
    return ""


def coingecko_base_and_headers() -> tuple[str, dict, str]:
    key = _env("COINGECKO_API_KEY")
    key_type = (_env("COINGECKO_API_KEY_TYPE") or "demo").lower()
    if key and key_type == "pro":
        return "https://pro-api.coingecko.com/api/v3", {"x-cg-pro-api-key": key}, "pro/analyst key"
    if key:
        return "https://api.coingecko.com/api/v3", {"x-cg-demo-api-key": key}, "demo key"
    return "https://api.coingecko.com/api/v3", {}, "no key (public rate limits)"


def http_json(url: str, headers: dict | None = None, data: bytes | None = None,
              timeout: int = 20, cache_ttl: int = 60):
    cache_key = url if data is None else ""
    now = time.time()
    if cache_key and cache_key in _cache and now - _cache[cache_key][0] < cache_ttl:
        return _cache[cache_key][1]
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs)
    last_err = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            if cache_key:
                _cache[cache_key] = (now, payload)
            return payload
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            last_err = RuntimeError(f"HTTP {e.code} for {url.split('?')[0]}: {body}")
            if e.code == 429 and attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
            raise last_err from e
        except Exception as e:  # timeouts / DNS — retry briefly
            last_err = e
            if attempt < 2:
                time.sleep(1 + attempt)
    raise RuntimeError(f"Request failed for {url.split('?')[0]}: {last_err}")


def cg(path: str, params: dict | None = None):
    base, headers, _mode = coingecko_base_and_headers()
    url = base + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    return http_json(url, headers=headers)


# ---------------------------------------------------------------- Solana RPC
def solana_rpc(method: str, params: list | None = None):
    """Read-only JSON-RPC with public endpoint fallback. Never signs."""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                       "params": params or []}).encode()
    errors = []
    for rpc in [r for r in SOLANA_RPCS if r]:
        try:
            out = http_json(rpc, headers={"Content-Type": "application/json"},
                            data=body, timeout=12, cache_ttl=0)
            if isinstance(out, dict) and "error" in out:
                errors.append(f"{rpc}: {out['error']}")
                continue
            return out.get("result"), rpc
        except Exception as e:
            errors.append(f"{rpc}: {e}")
    raise RuntimeError("All Solana RPC endpoints failed: " + "; ".join(errors))


def solana_network_snapshot() -> dict:
    slot, rpc = solana_rpc("getSlot")
    epoch, _ = solana_rpc("getEpochInfo")
    perf, _ = solana_rpc("getRecentPerformanceSamples", [1])
    tps = None
    if perf:
        s = perf[0]
        if s.get("samplePeriodSecs"):
            tps = round(s["numTransactions"] / s["samplePeriodSecs"], 1)
    return {"rpc_endpoint": rpc, "slot": slot, "epoch": (epoch or {}).get("epoch"),
            "slot_index": (epoch or {}).get("slotIndex"), "approx_tps": tps}


def solana_mint_snapshot(mint: str) -> dict:
    info, rpc = solana_rpc("getAccountInfo", [mint, {"encoding": "jsonParsed"}])
    supply, _ = solana_rpc("getTokenSupply", [mint])
    parsed = (((info or {}).get("value") or {}).get("data") or {}).get("parsed") or {}
    mint_info = parsed.get("info") or {}
    return {
        "rpc_endpoint": rpc, "mint": mint,
        "exists_on_solana": bool((info or {}).get("value")),
        "owner_program": ((info or {}).get("value") or {}).get("owner"),
        "decimals": mint_info.get("decimals"),
        "mint_authority": mint_info.get("mintAuthority"),
        "freeze_authority": mint_info.get("freezeAuthority"),
        "supply_ui": ((supply or {}).get("value") or {}).get("uiAmountString")
                     or ((supply or {}).get("value") or {}).get("uiAmount"),
    }


def solana_wallet_snapshot(wallet: str) -> dict:
    """Read-only balance check. No connection, no signature requested."""
    if not BASE58_RE.match(wallet):
        raise ValueError("Wallet does not look like a Solana base58 address (32-44 chars).")
    balance, rpc = solana_rpc("getBalance", [wallet])
    accounts, _ = solana_rpc("getTokenAccountsByOwner",
                             [wallet, {"programId": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"},
                              {"encoding": "jsonParsed"}])
    return {"rpc_endpoint": rpc, "wallet": wallet,
            "sol_balance": round((balance or {}).get("value", 0) / 1e9, 6),
            "spl_token_accounts": len(((accounts or {}).get("value") or []))}


# ------------------------------------------------------------- CoinGecko core
ALIASES = {"sol": "solana", "btc": "bitcoin", "eth": "ethereum",
           "jup": "jupiter-exchange-solana", "bonk": "bonk", "wif": "dogwifhat",
           "ray": "raydium", "usdc": "usd-coin"}


def resolve_coin(query: str) -> dict:
    q = query.strip().lower()
    if q in ALIASES:
        return {"id": ALIASES[q], "name": q.upper(), "symbol": q.upper(),
                "resolved_via": "built-in alias"}
    if BASE58_RE.match(query.strip()):
        # Solana mint address -> CoinGecko contract lookup on the Solana platform
        try:
            coin = cg(f"/coins/solana/contract/{query.strip()}")
            return {"id": coin["id"], "name": coin.get("name"), "symbol": coin.get("symbol"),
                    "resolved_via": "CoinGecko Solana contract lookup", "mint": query.strip()}
        except Exception:
            return {"id": None, "name": "Unknown Solana mint", "symbol": "?",
                    "resolved_via": "mint only (not listed on CoinGecko)", "mint": query.strip()}
    found = cg("/search", {"query": query})
    coins = found.get("coins") or []
    if not coins:
        raise ValueError(f"No CoinGecko coin found for '{query}'. Try a name, symbol, id, or Solana mint.")
    exact = [c for c in coins if c.get("symbol", "").lower() == q or c.get("id") == q]
    pick = (exact or coins)[0]
    return {"id": pick["id"], "name": pick.get("name"), "symbol": pick.get("symbol"),
            "market_cap_rank": pick.get("market_cap_rank"),
            "resolved_via": "CoinGecko /search"}


def _pct(v):
    return None if v is None else round(float(v), 2)


def analyse(query: str, wallet: str | None = None) -> dict:
    _base, _h, key_mode = coingecko_base_and_headers()
    resolved = resolve_coin(query)
    report: dict = {"query": query, "resolved": resolved, "coingecko_key_mode": key_mode,
                    "generated_at_unix": int(time.time()), "evidence": [], "risk_flags": []}
    mint = resolved.get("mint")

    if resolved.get("id"):
        coin = cg(f"/coins/{resolved['id']}", {
            "localization": "false", "tickers": "true", "market_data": "true",
            "community_data": "false", "developer_data": "false", "sparkline": "false"})
        md = coin.get("market_data") or {}
        platforms = coin.get("platforms") or {}
        mint = mint or platforms.get("solana") or None
        price = (md.get("current_price") or {}).get("usd")
        mcap = (md.get("market_cap") or {}).get("usd")
        volume = (md.get("total_volume") or {}).get("usd")
        changes = {k: _pct(md.get(f"price_change_percentage_{k}_in_currency", {}).get("usd")
                            if isinstance(md.get(f"price_change_percentage_{k}_in_currency"), dict)
                            else md.get(f"price_change_percentage_{k}"))
                   for k in ("1h", "24h", "7d", "30d")}
        # market_data uses *_in_currency dicts for 1h/24h/7d/30d in current API
        for k in ("1h", "24h", "7d", "30d"):
            v = md.get(f"price_change_percentage_{k}_in_currency")
            if isinstance(v, dict):
                changes[k] = _pct(v.get("usd"))
        tickers = sorted(coin.get("tickers") or [],
                         key=lambda t: (t.get("converted_volume") or {}).get("usd") or 0, reverse=True)
        top_exchanges = [{"exchange": (t.get("market") or {}).get("name"),
                          "pair": f"{t.get('base')}/{t.get('target')}",
                          "volume_usd": round((t.get("converted_volume") or {}).get("usd") or 0),
                          "trust_score": t.get("trust_score")} for t in tickers[:5]]
        try:
            chart = cg(f"/coins/{resolved['id']}/market_chart",
                       {"vs_currency": "usd", "days": "7"})
            prices = [p[1] for p in chart.get("prices") or []]
            volumes = [p[1] for p in chart.get("total_volumes") or []]
        except Exception as e:
            prices, volumes = [], []
            report["risk_flags"].append(f"7d chart unavailable: {e}")
        trending_rank = None
        try:
            trending = cg("/search/trending")
            for i, c in enumerate(trending.get("coins") or [], 1):
                if (c.get("item") or {}).get("id") == resolved["id"]:
                    trending_rank = i
        except Exception:
            pass

        vol_mcap = round(volume / mcap, 4) if volume and mcap else None
        report["market"] = {
            "name": coin.get("name"), "symbol": (coin.get("symbol") or "").upper(),
            "price_usd": price, "market_cap_usd": mcap, "volume_24h_usd": volume,
            "volume_to_mcap": vol_mcap, "market_cap_rank": coin.get("market_cap_rank"),
            "changes_pct": changes,
            "ath_usd": (md.get("ath") or {}).get("usd"),
            "ath_change_pct": _pct((md.get("ath_change_percentage") or {}).get("usd")),
            "circulating_supply": md.get("circulating_supply"),
            "total_supply": md.get("total_supply"), "max_supply": md.get("max_supply"),
            "categories": coin.get("categories") or [],
            "sentiment_votes_up_pct": coin.get("sentiment_votes_up_percentage"),
            "trending_rank": trending_rank, "top_exchanges": top_exchanges,
            "sparkline_7d_usd": [round(p, 8) for p in prices[:: max(1, len(prices) // 60)]] if prices else [],
            "volume_7d_usd": [round(v) for v in volumes[:: max(1, len(volumes) // 60)]] if volumes else [],
        }
        report["verdict"], report["evidence"], extra_flags = why_did_it_move(report["market"])
        report["risk_flags"].extend(extra_flags)
    else:
        report["market"] = None
        report["verdict"] = ("Not listed on CoinGecko — on-chain facts only. "
                             "Treat any price/volume claim for this mint as unverified.")

    # Solana verification (read-only)
    try:
        report["solana_network"] = solana_network_snapshot()
    except Exception as e:
        report["solana_network"] = {"error": str(e)}
        report["risk_flags"].append("Solana RPC unreachable right now; market data above is CoinGecko-only.")
    if mint:
        try:
            report["solana_mint"] = solana_mint_snapshot(mint)
            m = report["solana_mint"]
            if m.get("mint_authority"):
                report["risk_flags"].append("Mint authority is still set — supply can be increased by that authority.")
            if m.get("freeze_authority"):
                report["risk_flags"].append("Freeze authority is still set — token accounts can be frozen by that authority.")
        except Exception as e:
            report["solana_mint"] = {"mint": mint, "error": str(e)}
    elif resolved.get("id") == "solana":
        report["solana_mint"] = {"note": "Native SOL — no SPL mint; network snapshot above is the on-chain check."}
    if wallet:
        report["solana_wallet"] = solana_wallet_snapshot(wallet)

    report["attribution"] = "Market data by CoinGecko (https://www.coingecko.com). Solana data via public JSON-RPC."
    report["disclaimer"] = "Due-diligence summary, not financial advice. Verify before acting."
    return report


def why_did_it_move(m: dict) -> tuple[str, list[str], list[str]]:
    """Transparent rule engine — every claim cites a number from CoinGecko."""
    ev, flags = [], []
    ch = m.get("changes_pct") or {}
    c24, c7 = ch.get("24h"), ch.get("7d")
    direction = "flat"
    if c24 is not None:
        direction = "up" if c24 >= 2 else "down" if c24 <= -2 else "flat"
        ev.append(f"24h price change {c24:+.2f}% (1h {ch.get('1h')}%, 7d {c7}%, 30d {ch.get('30d')}%).")
    if c7 is not None and c24 is not None:
        if (c7 > 0) == (c24 > 0) and abs(c7) > abs(c24):
            ev.append("Move extends the 7-day trend rather than reversing it.")
        elif (c7 > 0) != (c24 > 0):
            ev.append("24h move goes against the 7-day trend — possible reversal or noise; check news.")
    vm = m.get("volume_to_mcap")
    if vm is not None:
        level = "very high turnover" if vm >= 0.25 else "elevated turnover" if vm >= 0.08 else "normal turnover"
        ev.append(f"24h volume / market cap = {vm:.3f} ({level}; volume ${m.get('volume_24h_usd'):,.0f}).")
        if vm >= 0.25:
            flags.append("Volume is >=25% of market cap in 24h — speculative churn / wash-trading risk; verify venues.")
    if m.get("trending_rank"):
        ev.append(f"Currently #{m['trending_rank']} on CoinGecko trending search — attention is driving flow.")
    if m.get("sentiment_votes_up_pct") is not None:
        ev.append(f"CoinGecko community sentiment {m['sentiment_votes_up_pct']:.0f}% bullish votes.")
    if m.get("ath_change_pct") is not None:
        ev.append(f"Price is {m['ath_change_pct']:.1f}% from all-time high (${m.get('ath_usd')}).")
    if m.get("categories"):
        ev.append("Categories: " + ", ".join(m["categories"][:4]) + " — compare peers in the same category before concluding.")
    top = (m.get("top_exchanges") or [{}])[0]
    if top.get("exchange"):
        ev.append(f"Largest reported venue: {top['exchange']} {top.get('pair')} "
                  f"(${top.get('volume_usd', 0):,.0f} converted volume, trust {top.get('trust_score')}).")
    if m.get("market_cap_rank") and m["market_cap_rank"] > 300:
        flags.append(f"Market-cap rank #{m['market_cap_rank']} — long-tail liquidity; slippage and delisting risk are real.")
    if not m.get("max_supply"):
        flags.append("No max supply reported by CoinGecko — check inflation / mint authority.")
    verdict = {
        "up": "Moving up with measurable flow behind it — evidence below; still verify catalysts (news, unlocks, listings).",
        "down": "Moving down — evidence below separates broad selling from thin-liquidity noise.",
        "flat": "Broadly flat in 24h — no strong directional signal; use the checklist below for due diligence.",
    }[direction]
    return verdict, ev, flags


def format_text(r: dict) -> str:
    lines = [f"=== {r['query']} — Long Tail Agent ===",
             f"Resolved: {r['resolved']}  |  CoinGecko: {r['coingecko_key_mode']}"]
    m = r.get("market")
    if m:
        lines += [f"{m['name']} ({m['symbol']})  price ${m['price_usd']}  "
                  f"mcap ${m['market_cap_usd']:,.0f}  rank #{m['market_cap_rank']}",
                  f"Changes %: {m['changes_pct']}  vol/mcap: {m['volume_to_mcap']}"]
    lines.append(f"Verdict: {r['verdict']}")
    lines.append("Evidence:")
    lines += [f"  - {e}" for e in r["evidence"]] or ["  - (none)"]
    lines.append("Risk flags:")
    lines += [f"  ! {f}" for f in r["risk_flags"]] or ["  - none from rule checks"]
    lines.append(f"Solana network: {r.get('solana_network')}")
    if r.get("solana_mint"):
        lines.append(f"Solana mint: {r['solana_mint']}")
    if r.get("solana_wallet"):
        lines.append(f"Solana wallet (read-only): {r['solana_wallet']}")
    lines += [r["attribution"], r["disclaimer"]]
    return "\n".join(lines)
