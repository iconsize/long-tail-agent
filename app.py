#!/usr/bin/env python3
"""CLI + tiny web UI for the Long Tail Agent. Stdlib only.

  python3 app.py solana
  python3 app.py bonk --json
  python3 app.py <solana-mint-address>
  python3 app.py solana --wallet <solana-wallet-address>   # read-only
  python3 app.py --serve 8000                              # web demo
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from agent import analyse, format_text

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Long Tail Agent — Why did it move?</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:880px;margin:2rem auto;padding:0 1rem;background:#0b1020;color:#e8ecf8}}
a{{color:#8ab4ff}} .card{{background:#151c33;border:1px solid #2a3557;border-radius:12px;padding:1rem;margin:1rem 0}}
input,button{{font-size:1rem;padding:.55rem .8rem;border-radius:8px;border:1px solid #2a3557}}
button{{background:#2f6fed;color:#fff;cursor:pointer}} .flag{{color:#ffb86b}} .muted{{color:#9aa7c7}}
table{{border-collapse:collapse}} td{{padding:.25rem .8rem .25rem 0}}
</style></head><body>
<h1>Long Tail Agent</h1>
<p class="muted">Token due-diligence / “why did it move?” — CoinGecko market data at the core,
Solana on-chain verification (read-only). Not financial advice.</p>
<form method="get" action="/">
 <input name="q" value="{q}" placeholder="solana, bonk, jup, bitcoin, or a Solana mint address" size="42">
 <input name="wallet" value="{wallet}" placeholder="optional Solana wallet (read-only)" size="30">
 <button type="submit">Analyse</button>
</form>
<p>Try: <a href="/?q=solana">SOL</a> · <a href="/?q=bonk">BONK</a> ·
<a href="/?q=jup">JUP</a> · <a href="/?q=bitcoin">BTC</a></p>
{body}
<p class="muted">Market data by <a href="https://www.coingecko.com">CoinGecko</a>.
Solana data via public JSON-RPC. No trading, no signing, no keys held.</p>
</body></html>"""


def sparkline(values: list[float], width: int = 760, height: int = 120) -> str:
    if len(values) < 2:
        return ""
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    pts = " ".join(f"{i * width / (len(values) - 1):.1f},{height - (v - lo) / span * (height - 8) - 4:.1f}"
                   for i, v in enumerate(values))
    return (f'<svg width="100%" viewBox="0 0 {width} {height}" role="img" aria-label="7 day price chart">'
            f'<polyline fill="none" stroke="#4ade80" stroke-width="2" points="{pts}"/></svg>')


def render_report(r: dict) -> str:
    esc = lambda x: html.escape(str(x))
    m = r.get("market") or {}
    rows = ""
    if m:
        rows = "".join(f"<tr><td>{esc(k)}</td><td>{esc(v)}</td></tr>" for k, v in [
            ("Price (USD)", m.get("price_usd")), ("Market cap (USD)", f"{m['market_cap_usd']:,.0f}" if m.get("market_cap_usd") else None),
            ("24h volume (USD)", f"{m['volume_24h_usd']:,.0f}" if m.get("volume_24h_usd") else None),
            ("Volume / mcap", m.get("volume_to_mcap")), ("Market-cap rank", m.get("market_cap_rank")),
            ("Changes % 1h/24h/7d/30d", m.get("changes_pct")), ("Trending rank", m.get("trending_rank")),
            ("Categories", ", ".join(m.get("categories") or [])[:160])])
    ev = "".join(f"<li>{esc(e)}</li>" for e in r.get("evidence") or [])
    flags = "".join(f'<li class="flag">{esc(f)}</li>' for f in r.get("risk_flags") or []) or "<li>None from rule checks.</li>"
    return f"""<div class="card"><h2>{esc(m.get('name') or r['query'])} ({esc(m.get('symbol') or '')})</h2>
<p><strong>Verdict:</strong> {esc(r.get('verdict'))}</p>{sparkline(m.get('sparkline_7d_usd') or [])}
<table>{rows}</table></div>
<div class="card"><h3>Evidence (CoinGecko)</h3><ul>{ev}</ul>
<h3>Risk flags</h3><ul>{flags}</ul></div>
<div class="card"><h3>Solana verification (read-only RPC)</h3>
<pre>{esc(json.dumps({k: r.get(k) for k in ('solana_network','solana_mint','solana_wallet') if r.get(k)}, indent=2))}</pre></div>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        qs = parse_qs(urlparse(self.path).query)
        q = (qs.get("q") or ["solana"])[0]
        wallet = (qs.get("wallet") or [""])[0] or None
        try:
            body = render_report(analyse(q, wallet=wallet))
        except Exception as e:
            body = f'<div class="card"><h2>Could not analyse “{html.escape(q)}”</h2><p>{html.escape(str(e))}</p></div>'
        page = PAGE.format(q=html.escape(q, quote=True),
                           wallet=html.escape(wallet or "", quote=True), body=body)
        data = page.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):  # keep demo output clean
        pass


def main() -> int:
    ap = argparse.ArgumentParser(description="Long Tail Agent — token due diligence")
    ap.add_argument("query", nargs="?", default="solana",
                    help="coin name/symbol/id or Solana mint address")
    ap.add_argument("--wallet", help="Solana wallet address for a read-only balance check")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--serve", type=int, metavar="PORT", help="serve the web demo on PORT")
    args = ap.parse_args()
    if args.serve:
        print(f"Long Tail Agent demo: http://127.0.0.1:{args.serve}/  (Ctrl-C to stop)")
        ThreadingHTTPServer(("127.0.0.1", args.serve), Handler).serve_forever()
        return 0
    try:
        report = analyse(args.query, wallet=args.wallet)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        print("Tip: check the coin name/mint, your network, or set COINGECKO_API_KEY "
              "(see .env.example) if you hit public rate limits.", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2) if args.json else format_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
