# Demo video script — Long Tail Agent (≤ 3 minutes)

Format: screen recording + subtitles (or AI voiceover reading the
"Say" lines). No human on camera. Record at 1080p, terminal font large.
Upload later to YouTube (unlisted is fine) or Loom, link-viewable.
Do not show any API key, `.env` contents, wallet seed, or private key.

| Time | Show on screen | Say / subtitle |
|---|---|---|
| 0:00–0:20 | Title slide or repo README top | "Long Tail Agent answers one question for any token: why did it move — and can you verify it on Solana? CoinGecko data at the core, Solana read-only verification, no trading, no signing." |
| 0:20–0:45 | Terminal: `python3 app.py --serve 8000`, open http://127.0.0.1:8000/ | "Zero dependencies, Python standard library only. It runs with no API key on CoinGecko public endpoints; a free Demo or Analyst key just raises rate limits." |
| 0:45–1:25 | Web UI: analyse `solana`; point at verdict, 7-day sparkline, evidence list | "For SOL, the agent pulls price, market cap, volume, 1-hour to 30-day changes, trending rank and sentiment from CoinGecko, then explains the move with evidence lines — every claim cites its number. Risk flags are explicit, not hidden in a score." |
| 1:25–2:10 | Web UI or CLI: `python3 app.py bonk`; zoom on Solana mint panel | "For an SPL token like BONK, it goes further: CoinGecko gives the Solana mint, then Solana RPC verifies it on-chain — mint exists, 5 decimals, no mint or freeze authority, live supply. Read-only; nothing is signed." |
| 2:10–2:40 | CLI: paste a raw mint address; then an invalid coin name showing the clean error | "You can also paste a raw Solana mint — it's resolved through CoinGecko's contract lookup. Unknown tokens and rate limits fail cleanly with a useful message, never fake data." |
| 2:40–3:00 | README sections "How Coingecko API is used" / "How Solana is used", attribution footer | "Endpoints, setup, and attribution are in the README. Market data by CoinGecko, chain data by Solana RPC. Long Tail Agent: due diligence you can re-check." |

Recording checklist:
- [ ] Fresh terminal, `COINGECKO_API_KEY` unset (proves no-key path) — or set, but never visible on screen
- [ ] Pre-warm one run so public rate limits don't stall the recording
- [ ] Subtitles burned in or captions uploaded; total runtime ≤ 3:00
- [ ] Link set to "anyone with the link can view" before submitting
