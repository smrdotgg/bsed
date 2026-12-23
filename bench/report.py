#!/usr/bin/env python3
"""Puts the results in bench/results/, as written by bench.py, in charts and in the README.

usage: bench/report.py

Files are named after the machine, with a number for each part: linux-x64-1.json.
"""
import glob, html, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "results")
README = os.path.join(HERE, "..", "README.md")
MACHINES = ["linux-x64", "linux-arm64", "macos-arm64"]
# Which machine the chart and the other programs are about, and which cases: name and locale.
CHART = "linux-x64"
SHOWN = [("Word", "C"), ("Letter, everywhere", "C"), ("Numbers", "en_US.UTF-8"), ("Groups, swapped", "C"), ("Lines with a pattern", "en_US.UTF-8"), ("Lines without a word", "C"),
         ("Redact a log", "C"), ("Continued lines", "C"), ("Reverse each line", "C"), ("Accents, transliterated", "en_US.UTF-8"), ("In place", "C")]
# What the table of other programs shows: name, locale and heading.
COMPARED = [("Word", "C", "`s/word/other/`"), ("Letter, everywhere", "C", "`s/e/E/g`"), ("Numbers", "C", "`s/[0-9]+/N/g`"), ("Groups, swapped", "C", "Swap groups"), ("Lines with a word", "C", "`-n /word/p`"),
            ("Redact a log", "C", "Redact a log"), ("Continued lines", "C", "Join lines"), ("Reverse each line", "C", "Reverse lines"), ("In place", "C", "`-i`"), ("200 runs on three lines", "en_US.UTF-8", "Three lines, 200 runs")]
RIVALS = {"blood-example": ("Blood's own example", "https://github.com/anomalyco/blood/tree/v0.0.19/apps/bsed"),
          "sedes": ("sedes", "https://github.com/jasisz/sedes"),
          "ripgsed": ("ripgsed", "https://github.com/small-gear-lab/ripgsed"),
          "fast-sed": ("fast-sed", "https://github.com/jagprog5/fast-sed"),
          "uutils-0.3": ("uutils sed 0.3", "https://github.com/uutils/sed"),
          "red-1.0.2": ("red 1.0.2", "https://github.com/uutils/red"),
          "sed-rs-3.0.0": ("sed-rs 3.0.0", "https://github.com/quinnjr/sed-rs"),
          "gnu-4.10": ("GNU sed 4.10", "https://www.gnu.org/software/sed/"),
          "bsd": ("BSD sed, of macOS", "https://github.com/apple-oss-distributions/text_cmds"),
          "busybox-1.38": ("BusyBox 1.38", "https://busybox.net"),
          "toybox-0.8.15": ("Toybox 0.8.15", "https://landley.net/toybox/"),
          "unix-v7": ("Unix V7 sed", "https://github.com/dspinellis/sed-research-v7")}
# Colors: surface, text, lesser text, line, GNU, bsed.
MODES = {"light": ("#ffffff", "#191919", "#666666", "#e6e6e6", "#b3b3b3", "#257de0"),
         "dark": ("#0d1117", "#efefef", "#9c9c9c", "#2b3038", "#6b6b6b", "#338ced")}
SANS = "-apple-system, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"


def bar(x, y, w, h, color):
    """Square where it starts, round where it ends."""
    r = min(4, w / 2, h / 2)
    return f'<path d="M{x} {y}h{w - r:.1f}a{r} {r} 0 0 1 {r} {r}v{h - 2 * r}a{r} {r} 0 0 1 -{r} {r}h-{w - r:.1f}z" fill="{color}"/>'


def chart(cases, mode):
    surface, ink, soft, line, gray, blue = MODES[mode]
    left, right, top, row, width = 330, 76, 56, 46, 860
    most = max(c["gnu"]["wall"] for c in cases)
    span = width - left - right - 56
    height = top + row * len(cases)
    text = lambda x, y, s, color=ink, size=13, extra="": f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" {extra}>{html.escape(s)}</text>'
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="{SANS}" role="img" '
           f'aria-label="Seconds that GNU sed and bsed take, for {len(cases)} tasks">', f'<rect width="{width}" height="{height}" fill="{surface}"/>']
    for x, color, name in ((left, gray, "GNU sed"), (left + 96, blue, "bsed")):
        out += [f'<rect x="{x}" y="19" width="12" height="12" rx="3" fill="{color}"/>', text(x + 18, 30, name)]
    out.append(text(width - 8, 30, "Faster", soft, 13, 'text-anchor="end"'))
    for i, c in enumerate(cases):
        y = top + i * row
        does = short(c) + ("" if c["locale"] == "C" else " · en_US")
        out += [text(8, y + 11, c["name"], ink, 14, 'font-weight="600"'), text(8, y + 28, does, soft, 11.5, f'font-family="{MONO}"')]
        for tool, dy, color in (("gnu", 0, gray), ("bsed", 15, blue)):
            w = max(c[tool]["wall"] / most * span, 3)
            out += [bar(left, y + dy, w, 13, color), text(f"{left + w + 6:.1f}", y + dy + 10.5, f"{c[tool]['wall']:.2f} s", soft, 11.5)]
        out.append(text(width - 8, y + 20, times(c), ink, 16, 'font-weight="600" text-anchor="end"'))
    out.append(f'<line x1="{left - 0.5}" x2="{left - 0.5}" y1="{top - 8}" y2="{height - 10}" stroke="{line}"/>')
    return "\n".join(out + ["</svg>", ""])


def script(c):
    """The options and the script, without the input."""
    s = c["command"].removeprefix("cat log | ").removeprefix("sed ").removesuffix(" > out").rsplit(" ", 1)[0]
    return s if "|" not in c["command"] or c["command"][0] != "c" else "cat log | sed " + c["command"].rsplit("sed ", 1)[1]


def short(c, most=42):
    """The same on one line, if it is short enough to say anything."""
    s = script(c)
    if "\n" in s: return f"{len(s.splitlines())} commands" if len(s.splitlines()) > 3 else "; ".join(s.splitlines())
    return s if len(s) <= most else s[:most - 1] + "…"


def times(c):
    r = c["gnu"]["wall"] / c["bsed"]["wall"]
    return f"{r:.0f}×" if r >= 99.5 else f"{r:.1f}×"


def fill(text, name, lines):
    """Replaces what is between two comments in the README."""
    begin, end = f"<!-- {name}: bench/report.py -->\n", f"<!-- end of {name} -->"
    head, rest = text.split(begin)
    return head + begin + "\n".join(lines) + "\n" + end + rest.split(end)[1]


def compare(cases):
    """A row for each program: how many times as long as bsed it takes."""
    lines = ["| | " + " | ".join(h for _, _, h in COMPARED) + " |", "|---|" + "---:|" * len(COMPARED)]
    for name, (title, link) in RIVALS.items():
        cells = []
        for *key, _ in COMPARED:
            x = cases[tuple(key)]["others"].get(name) if tuple(key) in cases else None
            ratio = None if x is None or isinstance(x, str) else x["wall"] / cases[tuple(key)]["bsed"]["wall"]
            cells.append("✗" if ratio is None else f"**{ratio:.2f}×**" if ratio < 0.995 else f"{ratio:.1f}×")
        if set(cells) != {"✗"}: lines.append(f"| [{title}]({link}) | " + " | ".join(cells) + " |")
    return lines


def main():
    results, order = {}, []
    for m in MACHINES:
        results[m] = {}
        for p in sorted(glob.glob(os.path.join(RESULTS, m + "-*.json"))):
            for c in json.load(open(p))["cases"]: results[m][c["name"], c["locale"]] = c
    # In the order of bench.py.
    listed = open(os.path.join(HERE, "bench.py")).read()
    order = sorted(results[CHART], key=lambda k: (listed.find(f'"{k[0]}"'), k[1] != "C"))
    cases = results[CHART]
    for mode in MODES:
        with open(os.path.join(RESULTS, f"chart-{mode}.svg"), "w") as f: f.write(chart([cases[s] for s in SHOWN if s in cases], mode))
    lines = ["| | Script | Locale | " + " | ".join(MACHINES) + " |", "|---|---|---|" + "---:|" * len(MACHINES)]
    for k in order:
        code = short(cases[k], 60).replace("|", "\\|").replace("\t", "\\t").replace("\r", "\\r")
        cells = [times(results[m][k]) if k in results[m] else "" for m in MACHINES]
        lines.append(f"| {k[0]} | " + (f"`` {code} ``" if code else "") + f" | {k[1].split('.')[0]} | " + " | ".join(cells) + " |")
    text = fill(open(README).read(), "results", lines)
    text = fill(text, "rivals", compare(cases))
    with open(README, "w") as f: f.write(text)


if __name__ == "__main__":
    main()
