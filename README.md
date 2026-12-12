# Long Tail Agent — Why Did It Move?

A token due-diligence agent for the long tail: give it a coin name, symbol,
CoinGecko id, or a Solana mint address, and it explains **why the token is
moving** — with every claim tied to a number — then **verifies the token
on Solana** (read-only). Built for the Superteam Earn Long Tail hackathon
(AI Agents track).

It does not trade, does not sign anything, and never holds keys or funds.
Output is a due-diligence summary, not financial advice.

## Screenshots

![SOL report](screenshots/1-solana-report.png)
![BONK Solana mint verification](screenshots/2-bonk-solana-mint.png)
![JUP report](screenshots/3-jupiter-report.png)

Screenshots are rendered from live reports by `make_screenshots.py`
(real CoinGecko + Solana RPC data at render time, no mock numbers).

## Setup

Requires Python 3.10+. **No dependencies** (standard library only),
no install step, runs in under a minute:

```bash
git clone https://github.com/iconsize/long-tail-agent.git
cd long-tail-agent
python3 app.py solana          # CLI report
python3 app.py bonk            # SPL token + Solana mint verification
python3 app.py jup --json      # machine-readable output
python3 app.py DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263   # by Solana mint
python3 app.py solana --wallet <solana-wallet-address>        # read-only wallet check
python3 app.py --serve 8000    # web demo at http://127.0.0.1:8000/
```

Optional API key: copy `.env.example` to `.env` and set
`COINGECKO_API_KEY`. `.env.example` explains each variable:
`COINGECKO_API_KEY` (free Demo key or hackathon Analyst key),
`COINGECKO_API_KEY_TYPE` (`demo` for the `x-cg-demo-api-key` header,
`pro` for `pro-api.coingecko.com` + `x-cg-pro-api-key`), and optional
`SOLANA_RPC_URL`. **With no key at all the agent still runs** on
CoinGecko public endpoints (lower rate limits; responses are cached
for 60s and HTTP 429s are retried with backoff). Never commit `.env`
or a real key — `.env` is gitignored.

## How Coingecko API is used

CoinGecko is the core of the agent — resolution, market data, and the
evidence for every verdict come from it:

| Endpoint | What it drives |
|---|---|
| `GET /search?query=` | Resolve a name/symbol to a coin id |
| `GET /coins/solana/contract/{mint}` | Resolve a raw Solana mint address to its listed coin |
| `GET /coins/{id}` (market_data + tickers) | Price, market cap, 24h volume, 1h/24h/7d/30d changes, ATH distance, supply, categories, sentiment votes, top exchanges by converted volume |
| `GET /coins/{id}/market_chart?days=7` | 7-day price/volume series, sparkline in the web UI |
| `GET /search/trending` | Is attention (trending search rank) driving the move? |

The "why did it move" engine (`why_did_it_move` in `agent.py`) is a
transparent rule set over that data: direction and trend alignment
(24h vs 7d), volume/market-cap turnover, trending rank, sentiment,
ATH distance, category peers, largest venue — plus risk flags for
speculative churn (volume ≥ 25% of market cap), long-tail rank,
and missing max supply. No black-box score: each evidence line cites
its source number, so a judge can re-check it on CoinGecko.

With a hackathon Analyst key the same code path simply gets higher
rate limits (and headroom for Analyst-only endpoints later); the demo
above was verified end-to-end on public endpoints with no key.

## How Solana is used

Solana is verified directly against the chain via read-only JSON-RPC
(public endpoints with fallback; override with `SOLANA_RPC_URL`).
Nothing is signed and no wallet connection is requested:

- **Mint verification** — for any token with a Solana contract address
  (from CoinGecko `platforms.solana`, or a mint pasted by the user):
  `getAccountInfo` (jsonParsed) checks the mint exists, its owner
  program, decimals, and whether **mint authority** / **freeze
  authority** are still set (both are risk flags if so);
  `getTokenSupply` reports live on-chain supply to cross-check
  CoinGecko supply figures.
- **Network snapshot** — `getSlot`, `getEpochInfo`, and
  `getRecentPerformanceSamples` show current slot, epoch, and
  approximate TPS, so a "the network is congested" claim can be
  checked instead of guessed. For native SOL this is the on-chain check.
- **Optional wallet check** — `--wallet <address>` runs `getBalance`
  and `getTokenAccountsByOwner` (SPL Token program) for a read-only
  SOL balance + token-account count. Address only; no signature.

Example: `python3 app.py bonk` resolves BONK on CoinGecko, then proves
on Solana that mint `DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263`
exists with 5 decimals and no mint/freeze authority.

## Demo video

`DEMO_VIDEO_SCRIPT.md` is a ready-to-record 3-minute storyboard
(screen recording + subtitles/AI voiceover, no one on camera).

## Tests

Offline rule-engine tests (no network, no key): `python3 -m pytest tests`
or run the three `test_*` functions in `tests/test_agent.py` directly.

## Data attribution

Market data by [CoinGecko](https://www.coingecko.com) — price, market
cap, volume, categories, sentiment, trending, and chart data are
CoinGecko's and are attributed in the CLI, web UI, and JSON output.
Solana data via public JSON-RPC endpoints. This project is not
affiliated with CoinGecko or Solana.

## License

MIT — see `LICENSE`.
