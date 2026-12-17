#!/usr/bin/env python3
"""Run a PingDesk Bot conversation and render a Delta Chat-style preview.

The probes are real; the conversation is scripted. This is handy for checking
the formatting before deploying the bot.

    python simulate.py

Writes docs/simulation.html and prints the same transcript to the terminal.
"""

from __future__ import annotations

import html
import sys
import time
from datetime import datetime
from pathlib import Path

from pinger import (
    DEFAULT_TARGETS,
    format_added,
    format_report,
    label_for,
    measure_all,
    measure_target,
)

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "docs" / "simulation.html"

INTRO = """👋 I'm PingDesk, a network pulse bot.

/ping — measure the Delta Chat relay, Google and GitHub
/add example.com — add your own target
/remove example.com — remove a target
/targets — list this chat's targets
/help — this help

I probe from the server where I run, not from your phone."""

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]


def main() -> None:
    print("Running live probes (this can take a few seconds)…\n")
    results = measure_all(list(DEFAULT_TARGETS))
    report = format_report(results)

    added_result = measure_target("https://example.com/", probes=3)
    added = format_added(added_result)

    targets = list(DEFAULT_TARGETS) + ["https://example.com/"]
    targets_text = "🎯 Targets (4/8):\n" + "\n".join(
        f"{index}. {label_for(url)} — {url}" for index, url in enumerate(targets, start=1)
    )
    targets_text += "\n\nAdd: /add example.com · Check: /ping"

    now = datetime.now()
    stamp = now.strftime("%H:%M")
    messages = [
        ("bot", INTRO, stamp),
        ("user", "/ping", stamp, "✓✓"),
        ("bot", "🛰 Pinging 3 target(s)…", stamp),
        ("bot", report, stamp),
        ("user", "/add example.com", stamp, "✓✓"),
        ("bot", "⏳ Checking Example…", stamp),
        ("bot", added, stamp),
        ("user", "/targets", stamp, "✓✓"),
        ("bot", targets_text, stamp),
    ]

    print("─" * 64)
    print("Delta Chat  ·  chat with PingDesk")
    print("─" * 64)
    for item in messages:
        who, text = item[0], item[1]
        label = "You" if who == "user" else "PingDesk Bot"
        print(f"\n{label}:")
        for line in text.splitlines():
            print(f"  {line}")
    print("\n" + "─" * 64)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(render_html(messages, report), encoding="utf-8")
    print(f"\nVisual simulation: {OUTPUT}")


def render_html(messages, report: str) -> str:
    bubbles = []
    for item in messages:
        who, text, stamp = item[0], item[1], item[2]
        checks = item[3] if len(item) > 3 else ""
        body = html.escape(text)
        if who == "user":
            bubbles.append(
                f'<div class="row out"><div class="bubble out">'
                f'<div class="text">{body}</div>'
                f'<div class="meta"><span>{stamp}</span><span class="checks">{checks}</span></div>'
                f"</div></div>"
            )
        else:
            report_class = " report" if text.startswith("🛰 PingDesk") else ""
            bubbles.append(
                f'<div class="row in"><div class="avatar">P</div>'
                f'<div class="bubble in{report_class}"><div class="who">PingDesk Bot</div>'
                f'<div class="text">{body}</div>'
                f'<div class="meta"><span>{stamp}</span></div>'
                f"</div></div>"
            )

    report_note = "Live probes from this machine; the numbers are real."
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PingDesk Bot — chat simulation</title>
<style>
  :root {{
    --bg: #050b0e;
    --panel: #0b141a;
    --panel-2: #111b21;
    --in: #1f2c34;
    --out: #145c4c;
    --text: #e9f2ef;
    --muted: #8aa39d;
    --faint: #5f7a74;
    --accent: #34d399;
    --border: rgba(180, 255, 235, 0.10);
    --mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace;
    --sans: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; min-height: 100vh; padding: 28px 16px;
    display: grid; place-items: center;
    background:
      radial-gradient(60% 50% at 85% 0%, rgba(45, 212, 191, .16), transparent 70%),
      radial-gradient(50% 40% at 0% 100%, rgba(96, 165, 250, .12), transparent 70%),
      var(--bg);
    color: var(--text); font-family: var(--sans); -webkit-font-smoothing: antialiased;
  }}
  .phone {{
    width: min(680px, 100%); background: var(--panel);
    border: 1px solid var(--border); border-radius: 24px;
    box-shadow: 0 40px 100px -40px rgba(0,0,0,.95), inset 0 1px 0 rgba(255,255,255,.04);
    overflow: hidden;
  }}
  .top {{
    display: flex; align-items: center; gap: 12px; padding: 14px 16px;
    background: linear-gradient(160deg, rgba(31, 44, 52, .95), var(--panel-2));
    border-bottom: 1px solid var(--border);
  }}
  .back {{ color: var(--muted); font-size: 18px; }}
  .avatar {{
    width: 40px; height: 40px; border-radius: 50%; flex: 0 0 auto;
    display: grid; place-items: center; font-weight: 800; color: #04110e;
    background: linear-gradient(145deg, #7ff7dd, #34d399 55%, #22d3ee);
    box-shadow: 0 6px 18px -6px rgba(45,212,191,.55);
  }}
  .head-name {{ flex: 1 1 auto; min-width: 0; }}
  .head-name b {{ display: block; font-size: 15px; letter-spacing: -.01em; }}
  .head-name span {{ display: flex; align-items: center; gap: 5px; font-size: 11.5px; color: var(--accent); }}
  .dot {{ width: 6px; height: 6px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 8px var(--accent); }}
  .demo-badge {{
    font-family: var(--mono); font-size: 10px; letter-spacing: .08em; text-transform: uppercase;
    color: var(--accent); border: 1px solid rgba(52,211,153,.3);
    background: rgba(52,211,153,.10); padding: 4px 7px; border-radius: 6px;
  }}
  .chat {{
    padding: 20px 18px 8px;
    background:
      radial-gradient(50% 30% at 90% 10%, rgba(45,212,191,.05), transparent 70%),
      radial-gradient(40% 30% at 0% 60%, rgba(96,165,250,.04), transparent 70%),
      var(--panel);
  }}
  .day {{ text-align: center; margin-bottom: 18px; }}
  .day span {{
    display: inline-block; font-size: 11px; color: var(--muted);
    background: rgba(255,255,255,.05); border: 1px solid var(--border);
    padding: 4px 10px; border-radius: 999px;
  }}
  .row {{ display: flex; align-items: flex-end; gap: 8px; margin: 10px 0; }}
  .row.out {{ justify-content: flex-end; }}
  .row.in .avatar {{ width: 30px; height: 30px; font-size: 13px; margin-bottom: 2px; }}
  .bubble {{
    max-width: min(84%, 540px); padding: 9px 12px 7px; border-radius: 14px;
    position: relative; box-shadow: 0 8px 20px -16px rgba(0,0,0,.9);
  }}
  .bubble.in {{ background: var(--in); border-bottom-left-radius: 4px; }}
  .bubble.out {{ background: var(--out); border-bottom-right-radius: 4px; }}
  .who {{ font-size: 11px; color: var(--accent); font-weight: 650; margin-bottom: 4px; }}
  .text {{ white-space: pre-wrap; font-size: 13.5px; line-height: 1.45; word-wrap: break-word; }}
  .bubble.report .text {{ font-family: var(--mono); font-size: 12.5px; line-height: 1.55; }}
  .meta {{ display: flex; justify-content: flex-end; gap: 4px; margin-top: 4px; font-size: 10px; color: var(--muted); }}
  .checks {{ color: #7dd3fc; letter-spacing: -1px; }}
  .note {{
    display: flex; gap: 8px; align-items: center; margin: 16px 2px 4px;
    font-size: 11px; color: var(--faint);
  }}
  .note code {{ font-family: var(--mono); color: var(--muted); }}
  .composer {{
    display: flex; align-items: center; gap: 10px; padding: 12px 16px 16px;
    border-top: 1px solid var(--border); background: var(--panel-2);
  }}
  .input {{
    flex: 1 1 auto; border-radius: 999px; padding: 11px 16px; font-size: 13px;
    color: var(--faint); background: rgba(0,0,0,.22); border: 1px solid var(--border);
  }}
  .send {{
    width: 40px; height: 40px; border-radius: 50%; display: grid; place-items: center;
    background: linear-gradient(145deg, #7ff7dd, #34d399); color: #04110e;
    box-shadow: 0 8px 20px -10px rgba(45,212,191,.7); font-size: 16px;
  }}
  @media (max-width: 480px) {{
    body {{ padding: 0; }}
    .phone {{ border-radius: 0; border: 0; min-height: 100vh; }}
    .text {{ font-size: 13px; }}
    .bubble {{ max-width: 88%; }}
  }}
</style>
</head>
<body>
  <main class="phone" aria-label="Delta Chat simulation with PingDesk Bot">
    <header class="top">
      <span class="back" aria-hidden="true">‹</span>
      <span class="avatar" aria-hidden="true">P</span>
      <div class="head-name">
        <b>PingDesk Bot</b>
        <span><i class="dot"></i> online · bot</span>
      </div>
      <span class="demo-badge">demo</span>
    </header>

    <section class="chat">
      <div class="day"><span>Today</span></div>
      {''.join(bubbles)}
      <div class="note">
        <span>●</span>
        <span>{html.escape(report_note)}</span>
        <code>python simulate.py</code>
      </div>
    </section>

    <footer class="composer">
      <div class="input">Message</div>
      <div class="send" aria-hidden="true">➤</div>
    </footer>
  </main>
</body>
</html>
"""


if __name__ == "__main__":
    main()
