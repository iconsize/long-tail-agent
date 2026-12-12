#!/usr/bin/env python3
"""Render README screenshots from live agent reports (real data, no mock numbers)."""
import textwrap
from PIL import Image, ImageDraw, ImageFont
from agent import analyse

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
BG, CARD, FG, MUTED, GREEN, AMBER = "#0b1020", "#151c33", "#e8ecf8", "#9aa7c7", "#4ade80", "#ffb86b"


def shot(path, title, lines, spark=None):
    W, pad, lh = 1200, 48, 34
    wrapped = []
    for text, color, bold in lines:
        for i, part in enumerate(textwrap.wrap(text, 88) or [""]):
            wrapped.append((part if i == 0 else "    " + part, color, bold))
    H = 150 + len(wrapped) * lh + (170 if spark else 40)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([24, 24, W - 24, H - 24], 18, fill=CARD, outline="#2a3557")
    d.text((pad, 44), title, font=ImageFont.truetype(BOLD, 34), fill=FG)
    y = 104
    if spark and len(spark) > 1:
        lo, hi = min(spark), max(spark)
        pts = [(pad + i * (W - 2 * pad) / (len(spark) - 1),
                y + 130 - (v - lo) / ((hi - lo) or 1) * 120) for i, v in enumerate(spark)]
        d.line(pts, fill=GREEN, width=3)
        d.text((pad, y + 138), "7-day price (CoinGecko market_chart)", font=ImageFont.truetype(FONT, 20), fill=MUTED)
        y += 175
    for text, color, bold in wrapped:
        d.text((pad, y), text, font=ImageFont.truetype(BOLD if bold else FONT, 23), fill=color)
        y += lh
    img.save(path)
    print(path, img.size)


def report_lines(r):
    m = r["market"]
    lines = [(f"{m['name']} ({m['symbol']})  ${m['price_usd']}  rank #{m['market_cap_rank']}", FG, True),
             (f"24h {m['changes_pct']['24h']}%  7d {m['changes_pct']['7d']}%  vol/mcap {m['volume_to_mcap']}", MUTED, False),
             ("Verdict: " + r["verdict"], GREEN, False), ("Evidence:", FG, True)]
    lines += [("- " + e, FG, False) for e in r["evidence"][:5]]
    lines.append(("Risk flags:", FG, True))
    lines += [("! " + f, AMBER, False) for f in r["risk_flags"]] or [("- none from rule checks", FG, False)]
    return lines


sol = analyse("solana")
shot("screenshots/1-solana-report.png", "Long Tail Agent — SOL report",
     report_lines(sol), sol["market"]["sparkline_7d_usd"])
bonk = analyse("bonk")
mint = bonk["solana_mint"]
shot("screenshots/2-bonk-solana-mint.png", "BONK — Solana mint verification (read-only)",
     report_lines(bonk) + [("Solana RPC mint check:", FG, True),
                           (f"mint {mint['mint']}", MUTED, False),
                           (f"exists={mint['exists_on_solana']} decimals={mint['decimals']} "
                            f"mint_authority={mint['mint_authority']} freeze_authority={mint['freeze_authority']}", FG, False),
                           (f"supply {mint['supply_ui']}", FG, False)],
     bonk["market"]["sparkline_7d_usd"])
jup = analyse("jup")
shot("screenshots/3-jupiter-report.png", "Long Tail Agent — JUP report",
     report_lines(jup), jup["market"]["sparkline_7d_usd"])
