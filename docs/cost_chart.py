"""Cost comparison chart for the README: one SVG per GitHub theme.

Update ROWS when prices change, then run: python3 docs/cost_chart.py docs
"""
import sys
from html import escape
from pathlib import Path

# Sprechly, measured on real calls (test sessions excluded): about $0.61 per hour of live voice =
# Deepgram Nova-3 speech recognition $0.0048/min ($0.29/h) + Aura-2 voice at ~10,600 characters/h
# ($0.32/h); Mira's replies run on free OpenRouter models (no GPT or Anthropic models). Text features
# are free; a mock exam costs ~4 cents. Paid apps: monthly plans as reported in 2026.
PER_HOUR = 0.61
ROWS = [
    ("Sprechly · text features + 4 mock exams", 0.16, "s"),
    ("Sprechly · 2 h live voice per month", round(2 * PER_HOUR, 2), "s"),
    ("Sprechly · 5 h live voice per month", round(5 * PER_HOUR, 2), "s"),
    ("Sprechly · 10 h live voice (≈ 20 min a day)", round(10 * PER_HOUR, 2), "s"),
    ("Talkpal", 9.99, "p"),
    ("Praktika", 12.00, "p"),
    ("Sprechly · 20 h live voice (≈ 40 min a day)", round(20 * PER_HOUR, 2), "s"),
    ("Speak", 14.99, "p"),
    ("Langua", 19.99, "p"),
    ("SmarterGerman SG Chatbot", 23.00, "p"),
    ("Duolingo Max", 29.99, "p"),
]
THEMES = {
    "light": dict(bg="#ffffff", text="#1f2328", muted="#59636e", grid="#d1d9e0", s="#2a78d6", p="#eb6834"),
    "dark": dict(bg="#0d1117", text="#e6edf3", muted="#9198a1", grid="#3d444d", s="#3987e5", p="#d95926"),
}
W, LEFT, RIGHT, TOP, ROW, BAR, MAX = 960, 340, 70, 96, 36, 20, 30.0
H = TOP + ROW * len(ROWS) + 46
PLOT = W - LEFT - RIGHT
x = lambda v: LEFT + PLOT * v / MAX


def bar(x0: float, y: float, w: float, h: float, r: float = 4) -> str:
    """Square at the baseline, 4px rounded data-end."""
    r = min(r, w / 2, h / 2)
    return (f"M{x0:.1f},{y:.1f}H{x0 + w - r:.1f}Q{x0 + w:.1f},{y:.1f} {x0 + w:.1f},{y + r:.1f}"
            f"V{y + h - r:.1f}Q{x0 + w:.1f},{y + h:.1f} {x0 + w - r:.1f},{y + h:.1f}H{x0:.1f}Z")


def svg(t: dict) -> str:
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
           f'role="img" aria-labelledby="t d" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">',
           '<title id="t">Monthly cost in US dollars: Sprechly compared with paid speaking apps</title>',
           '<desc id="d">' + escape("; ".join(f"{n}: ${v:.2f}" for n, v, _ in ROWS)) + "</desc>",
           f'<rect width="{W}" height="{H}" rx="12" fill="{t["bg"]}"/>',
           f'<text x="24" y="36" font-size="19" font-weight="650" fill="{t["text"]}">What a month of German speaking practice costs (US$)</text>']
    lx = 24
    for key, label in (("s", "Sprechly: free software, you pay only API usage"), ("p", "Paid app: monthly subscription")):
        out.append(f'<rect x="{lx}" y="54" width="12" height="12" rx="3" fill="{t[key]}"/>')
        out.append(f'<text x="{lx + 18}" y="65" font-size="13" fill="{t["muted"]}">{escape(label)}</text>')
        lx += 18 + len(label) * 6.4 + 28
    base = TOP + ROW * len(ROWS)
    for v in (0, 10, 20, 30):
        out.append(f'<line x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{TOP - 8}" y2="{base}" stroke="{t["grid"]}" stroke-width="1"/>')
        out.append(f'<text x="{x(v):.1f}" y="{base + 20}" font-size="12" fill="{t["muted"]}" text-anchor="middle">${v}</text>')
    for i, (name, value, kind) in enumerate(ROWS):
        y = TOP + i * ROW + (ROW - BAR) / 2
        cy = y + BAR / 2 + 4.5
        weight = "600" if kind == "s" else "400"
        out.append(f'<text x="{LEFT - 12}" y="{cy:.1f}" font-size="13.5" font-weight="{weight}" fill="{t["text"]}" text-anchor="end">{escape(name)}</text>')
        out.append(f'<path d="{bar(LEFT, y, max(PLOT * value / MAX, 3), BAR)}" fill="{t[kind]}"/>')
        out.append(f'<text x="{x(value) + 8:.1f}" y="{cy:.1f}" font-size="13" fill="{t["text"]}">${value:.2f}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


out_dir = Path(sys.argv[1])
for theme, tokens in THEMES.items():
    (out_dir / f"cost-comparison-{theme}.svg").write_text(svg(tokens), encoding="utf-8")
print("written")
