#!/usr/bin/env python3
"""Times bsed against GNU sed.

usage: bench/bench.py BSED [--gnu SED] [--rivals DIR] [--runs N] [--scale X] [--only TEXT]... [--part I/N] [--json FILE]

Runs alternate between the programs, output goes to /dev/null unless a case says otherwise, and
inputs are in the page cache. Each case first checks that both print or write the same bytes. The figures
are medians of --runs runs, or five times as many if one takes less than a tenth of a second.

--rivals adds the programs in a folder, such as rivals.sh makes. Only those that print the same as
GNU sed are timed. --part does every Nth case, to spread them over machines.
"""
import argparse, atexit, hashlib, itertools, json, os, platform, random, re, shlex, shutil, statistics, subprocess, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
US = "en_US.UTF-8"
# The longest that another program may take for a case.
LIMIT = 60

REDACT = r"""s/[0-9]\{1,3\}\.[0-9]\{1,3\}\.[0-9]\{1,3\}\.[0-9]\{1,3\}/x.x.x.x/g
s/user=[^ &"]*/user=-/g
s/\(token\|key\)=[^ &"]*/\1=-/g
/healthz/d"""
JOIN = r""":a
/\\$/{
N
s/\\\n//
ta
}"""
ONE_LINE = r""":a
N
$!ba
s/\n/ /g"""
REVERSE = r"""/\n/!G
s/\(.\)\(.*\n\)/&\2\1/
//D
s/.//"""
ADD_ONE = r""":d
s/9\(_*\)$/_\1/
td
s/^\(_*\)$/1\1/
tn
s/8\(_*\)$/9\1/
tn
s/7\(_*\)$/8\1/
tn
s/6\(_*\)$/7\1/
tn
s/5\(_*\)$/6\1/
tn
s/4\(_*\)$/5\1/
tn
s/3\(_*\)$/4\1/
tn
s/2\(_*\)$/3\1/
tn
s/1\(_*\)$/2\1/
tn
s/0\(_*\)$/1\1/
tn
:n
y/_/0/"""
PARAGRAPHS = r"""/./{
H
$!d
}
x
/the/!d
s/^\n//"""

# What it shows, input, how much of it, options, locale.
CASES = [
    # Lines that stay as they are.
    ("Copy", "log", 1, [""], "C"),
    ("Copy short lines", "numbers", 1, [""], "C"),
    ("Word that isn't there", "log", 1, ["s/Chrome/Chromium/"], "C"),
    ("Word that isn't there", "log", 1, ["s/Chrome/Chromium/"], US),
    ("Pattern that isn't there", "log", 1, ["-E", "s/(PUT|PATCH) [^ ]+ HTTP/-/"], "C"),
    # Substitutions.
    ("Word", "log", 1, ["s/Mozilla/Netscape/"], "C"),
    ("Word", "log", 1, ["s/Mozilla/Netscape/"], US),
    ("Letter, everywhere", "prose", 1, ["s/e/E/g"], "C"),
    ("Common word, everywhere", "prose", 1, ["s/the/THE/g"], US),
    ("Word in any case", "prose", 1, ["s/the/a/Ig"], "C"),
    ("One of several words", "prose", 1, ["-E", "s/(water|light|house)s?/[&]/g"], US),
    ("Numbers", "log", 1, ["-E", "s/[0-9]+/N/g"], "C"),
    ("Numbers", "log", 1, ["-E", "s/[0-9]+/N/g"], US),
    ("Spaces at the end", "prose", 1, ["s/[[:space:]]*$//"], "C"),
    ("Carriage returns", "dos", 1, ["s/\r$//"], "C"),
    ("Start of the line", "prose", 1, ["s/^/> /"], "C"),
    ("Second field", "table", 1, ["-E", "s/\t[^\t]*/\t-/2"], "C"),
    ("First word", "log", 1, ["s/[^ ]* //"], "C"),
    ("Quoted texts", "log", 1, ["s/\"[^\"]*\"/\"\"/g"], "C"),
    ("Every word, capitalized", "prose", 0.5, ["-E", r"s/\b[a-z]/\U&/g"], US),
    # Groups and back references.
    ("Groups, swapped", "table", 0.5, ["-E", r"s/^([^\t]*)\t([^\t]*)\t/\2\t\1\t/"], "C"),
    ("Groups, swapped", "table", 0.5, ["-E", r"s/^([^\t]*)\t([^\t]*)\t/\2\t\1\t/"], US),
    ("Fields of a log", "log", 0.2, ["-E", r"s/^([^ ]+) [^ ]+ [^ ]+ \[([^]]+)\] \"([A-Z]+) ([^ ]+).*/\2 \1 \3 \4/"], "C"),
    ("Dates, reordered", "table", 0.5, ["-E", r"s/([0-9]{4})-([0-9]{2})-([0-9]{2})/\3.\2.\1/g"], "C"),
    ("Pairs of words, swapped", "prose", 0.5, ["-E", r"s/([a-z]+) ([a-z]+)/\2 \1/g"], "C"),
    ("Double letters", "prose", 0.2, [r"s/\(.\)\1/<\1>/g"], "C"),
    ("Repeated words", "prose", 0.2, ["-E", r"s/\b([a-z]+) \1\b/\1/g"], "C"),
    # Selecting lines.
    ("Lines with a word", "log", 1, ["-n", "/ 404 /p"], "C"),
    ("Lines with a pattern", "log", 1, ["-nE", r"/\" 5[0-9]{2} /p"], US),
    ("Lines without a word", "log", 1, ["/ 200 /d"], "C"),
    ("Lines by number", "log", 1, ["-n", "1000,2000p"], "C"),
    ("First lines", "log", 1, ["10q"], "C"),
    ("Last line", "log", 1, ["-n", "$p"], "C"),
    ("Every other line", "numbers", 1, ["-n", "p\nn"], "C"),
    ("Between two patterns", "log", 1, ["-n", r"/:10:00:/,/:10:05:/p"], "C"),
    ("Count lines", "numbers", 1, ["-n", "$="], "C"),
    # Several commands.
    ("Transliterate", "log", 1, ["y/0123456789/9876543210/"], "C"),
    ("Redact a log", "log", 0.5, [REDACT], "C"),
    ("Clean up a table", "table", 1, ["/^#/d\ns/\\t\\./\\tNA/g\ns/\\.$/NA/"], "C"),
    ("A line after each", "log", 1, ["a\\\n---"], "C"),
    # More than one line at a time.
    ("Remove repeated lines", "numbers", 1, ["$!N\n/^\\(.*\\)\\n\\1$/!P\nD"], "C"),
    ("Double spacing", "prose", 1, ["G"], "C"),
    ("Lines in reverse order", "prose", 0.0005, ["1!G\nh\n$!d"], "C"),
    ("Everything on one line", "prose", 0.1, [ONE_LINE], "C"),
    ("Continued lines", "continued", 1, [JOIN], "C"),
    ("Paragraphs with a word", "prose", 0.5, [PARAGRAPHS], "C"),
    # Programs.
    ("Many commands", "log", 0.2, ["\n".join(f"{i}s/x/y/" for i in range(1, 300))], "C"),
    ("Reverse each line", "numbers", 0.05, [REVERSE], "C"),
    ("Add one to each number", "numbers", 0.1, [ADD_ONE], "C"),
    # Letters beyond ASCII.
    ("Accents", "utf8", 1, ["s/é/e/g"], US),
    ("Accents, transliterated", "utf8", 0.5, ["y/àâäéèêëîïôöùûüç/aaaeeeeiioouuuc/"], US),
    ("Any letter", "utf8", 0.5, [r"s/[[:alpha:]]\{8,\}/<&>/g"], US),
]


def words(r, n, low, high):
    return ["".join(r.choices("etaoinshrdlucmfwypvbgkjqxz", range(26, 0, -1), k=r.randint(low, high))) for _ in range(n)]


def text(r, count, pool, weights):
    """Paragraphs of about `count` bytes."""
    stock = r.choices(pool, weights, k=1 << 20)
    at = 0
    while count > 0:
        for _ in range(r.randint(2, 9)):
            k = r.randint(6, 14)
            if at + k > len(stock): at = r.randrange(1000)
            line = " ".join(stock[at:at + k])
            at += k
            if r.random() < 0.3: line = line.capitalize()
            if r.random() < 0.3: line += r.choice([".", ",", ".  ", "!", " "])
            count -= len(line) + 1
            yield line
        count -= 1
        yield ""


def generate(name, scale):
    """The lines of one input. The same on every machine."""
    r = random.Random(name)
    n = lambda million: int(million * 1e6 * scale)
    common = "the of and to in a is that it was for on are as with his they at be this have from or had by water light house words people".split()
    if name == "numbers":
        yield from map(str, range(n(15)))
    elif name == "prose":
        pool = common + words(r, 20_000, 3, 11)
        yield from text(r, n(120), pool, [1 / (i + 3) for i in range(len(pool))])
    elif name == "utf8":
        plain = words(r, 20_000, 3, 11)
        pool = common + ["".join(r.choice("éèêàçôüïœ") if r.random() < 0.08 else c for c in w) for w in plain]
        yield from text(r, n(110), pool, [1 / (i + 3) for i in range(len(pool))])
    elif name == "table":
        names, cities = words(r, 20_000, 3, 9), [w.capitalize() for w in words(r, 5000, 4, 10)]
        yield "# number\tname\tcity\tamount\tdate\tnote"
        for i in range(n(2)):
            yield f"{i}\t{r.choice(names)}\t{r.choice(cities)}\t{r.randrange(1, 10**6)}.{r.randrange(100):02}\t2025-{r.randrange(1, 13):02}-{r.randrange(1, 29):02}\t{r.choice(['.', 'late', 'paid', '.'])}"
    elif name == "log":
        clients = [f"10.{r.randrange(256)}.{r.randrange(256)}.{r.randrange(1, 255)}" for _ in range(5000)]
        paths = [f"/api/v{r.randrange(1, 4)}/{r.choice(['users', 'orders', 'items', 'carts'])}/{r.randrange(100_000)}" for _ in range(50_000)]
        paths += [f"{p}?user={r.randrange(10**6)}&token={r.randrange(16**8):08x}" for p in paths[:10_000]] + ["/healthz"] * 3000
        agents = ["Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0", "curl/8.14.1", "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"]
        at = 0
        for _ in range(n(1)):
            at += r.randrange(2)
            stamp = f"[{1 + at // 86400 % 28:02}/Dec/2025:{at // 3600 % 24:02}:{at // 60 % 60:02}:{at % 60:02} +0000]"
            yield f'{r.choice(clients)} - - {stamp} "{r.choice(["GET", "GET", "GET", "POST"])} {r.choice(paths)} HTTP/1.1" {r.choice([200, 200, 200, 200, 301, 404, 500])} {r.randrange(100, 100_000)} "-" "{r.choice(agents)}"'
    elif name == "dos":
        for i in range(n(3)): yield f"line {i} ends as it does on Windows\r"
    elif name == "continued":
        pool = words(r, 20_000, 3, 11)
        for _ in range(n(1)): yield " ".join(r.choices(pool, k=5)) + ("\\" if r.random() < 0.3 else "")
        yield "end"


def make(name, scale, folder=os.path.join(HERE, "data")):
    path = os.path.join(folder, f"{name}-{scale:g}")
    if not os.path.exists(path):
        os.makedirs(folder, exist_ok=True)
        fresh = f"{path}.{os.getpid()}"
        with open(fresh, "w", encoding="utf-8", newline="\n") as f:
            for line in generate(name, scale): f.write(line + "\n")
        os.rename(fresh, path)
    return path


def run(command, locale, ready):
    """Wall and CPU seconds, or none if it fails."""
    if ready:
        ready()
        # Or this one would wait for the disk to be done with what was written before.
        os.sync()
    env = {**os.environ, "LC_ALL": locale}
    with open(os.devnull, "rb") as nothing, open(os.devnull, "wb") as null:
        began = time.perf_counter()
        p = subprocess.Popen(command, env=env, stdin=nothing, stdout=null, stderr=null)
        _, status, use = os.wait4(p.pid, 0)
        wall = time.perf_counter() - began
        p.returncode = os.waitstatus_to_exitcode(status)
    if p.returncode: return None
    return wall, use.ru_utime + use.ru_stime


def digest(command, locale, ready, file):
    """The hash of what it prints or writes to `file` and how long that took, or what's wrong."""
    h = hashlib.sha256()
    if ready: ready()
    began = time.perf_counter()
    with subprocess.Popen(command, env={**os.environ, "LC_ALL": locale}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as p:
        # A program that hangs shouldn't stop the rest.
        timer = threading.Timer(LIMIT, p.kill)
        timer.start()
        while block := p.stdout.read(1 << 20): h.update(block)
        timer.cancel()
    took = time.perf_counter() - began
    if p.returncode: return ("slow" if took >= LIMIT else "fails"), took
    if file:
        with open(file, "rb") as f:
            while block := f.read(1 << 20): h.update(block)
    return h.hexdigest(), took


def compare(tools, commands, locale, runs, ready=None, file=None):
    """Results of the first two tools, and by name those of others. `ready` is called before each run, and `file` is what they write."""
    seen = [digest(c, locale, ready, file) for c in commands]
    want = seen[0][0]
    wrong = {t: d if d in ("slow", "fails") else "differs" for t, (d, _) in zip(tools, seen) if d != want}
    # Slow ones don't need as many runs, and in the time of fast ones there is more chance.
    chosen = [(t, c, runs * 5 if took < 0.1 else runs if took < 3 else 2) for t, c, (_, took) in zip(tools, commands, seen) if t not in wrong]
    taken = [[] for _ in chosen]
    for i in range(max((n for _, _, n in chosen), default=0)):
        # Whoever goes first changes, in case one run affects the next.
        for j in sorted(range(len(chosen)), reverse=i % 2):
            if i < chosen[j][2]: taken[j].append(run(chosen[j][1], locale, ready))
    done = {}
    for (t, _, _), s in zip(chosen, taken):
        if None in s: wrong[t] = "fails"
        else:
            done[t] = {"tool": t, "wall": statistics.median(x[0] for x in s), "fastest": min(x[0] for x in s), "slowest": max(x[0] for x in s),
                       "cpu": statistics.median(x[1] for x in s)}
    if wrong.keys() & set(tools[:2]): return {t: wrong[t] for t in tools[:2] if t in wrong}
    return done.pop(tools[0]), done.pop(tools[1]), {**done, **wrong}


def machine(gnu, bsed):
    model = platform.processor() or platform.machine()
    try: model = re.search(r"model name\s*: (.*)", open("/proc/cpuinfo").read()).group(1)
    except (OSError, AttributeError):
        if sys.platform == "darwin": model = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()
        else:
            out = subprocess.run(["lscpu"], capture_output=True, text=True).stdout
            if m := re.search(r"Model name:\s*(.*)", out): model = m.group(1)
    first = lambda c: subprocess.run([c, "--version"], capture_output=True, text=True).stdout.split("\n")[0]
    return {"cpu": model, "cores": os.cpu_count(), "memory": os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"),
            "system": f"{platform.system()} {platform.release()}", "gnu": first(gnu), "bsed": first(bsed)}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("bsed")
    a.add_argument("--gnu", default="sed")
    a.add_argument("--rivals")
    a.add_argument("--runs", type=int, default=5)
    a.add_argument("--scale", type=float, default=1.0)
    a.add_argument("--only", action="append", default=[])
    a.add_argument("--part", default="1/1")
    a.add_argument("--json")
    o = a.parse_args()
    exe = os.path.abspath(o.bsed)
    out = {"machine": machine(o.gnu, exe), "scale": o.scale, "runs": o.runs, "cases": []}
    m = out["machine"]
    print(f"{m['cpu']}, {m['cores']} cores, {m['memory'] / 2**30:.0f} GiB, {m['system']}\n{m['gnu']} against {m['bsed']}\n", flush=True)
    print(f"{'':44}{'GNU':>10}{'bsed':>10}{'faster':>9}{'CPU':>8}", flush=True)

    bad = []

    def report(name, shown, locale, got):
        if isinstance(got, dict):
            print(f"{name} ({locale}): {got}", flush=True)
            bad.append(name)
            return
        g, b, others = got
        out["cases"].append({"name": name, "command": shown, "locale": locale, "gnu": g, "bsed": b, "others": others})
        title = f"{name} ({locale})"
        print(f"{title:44}{g['wall']:9.3f}s{b['wall']:9.3f}s{g['wall'] / b['wall']:8.1f}x{g['cpu'] / max(b['cpu'], 1e-4):7.1f}x", flush=True)
        for t, x in others.items():
            print(f"    {t:40}" + (x if isinstance(x, str) else f"{x['wall']:9.3f}s{'':10}{x['wall'] / b['wall']:8.1f}x{x['cpu'] / max(b['cpu'], 1e-4):7.1f}x"), flush=True)

    others = {n: os.path.join(os.path.abspath(o.rivals), n) for n in sorted(os.listdir(o.rivals)) if n[0] != "."} if o.rivals else {}
    names, programs = ["gnu", "bsed", *others], [o.gnu, exe, *others.values()]
    part, parts = map(int, o.part.split("/"))
    turn = itertools.count(1)
    wanted = lambda text: (not o.only or any(x in text for x in o.only)) and (next(turn) - part) % parts == 0
    for name, data, share, options, locale in CASES:
        shown = " ".join(["sed"] + [x if re.fullmatch(r"-\w+", x) else shlex.quote(x) for x in options] + [data])
        if not wanted(f"{name} {shown} {locale}"): continue
        path = make(data, o.scale * share)
        report(name, shown, locale, compare(names, [[t] + options + [path] for t in programs], locale, o.runs))

    memory = tempfile.mkdtemp(dir="/dev/shm") if os.path.isdir("/dev/shm") else None
    if memory: atexit.register(shutil.rmtree, memory, True)

    def through(name, shown, line, data, locale, target=None, again=False):
        """A case for the shell, in which {0} is the program and {1} the input. {2} is a file to write, which
        starts as a copy of the input that nobody has touched for long if `again` says so."""
        if not wanted(f"{name} {shown} {locale}"): return
        # In memory if possible, as the disks of rented machines differ more from one minute to the next than programs do.
        path = make(data, o.scale, memory) if target and memory else make(data, o.scale)
        file = f"{path}.{target}" if target else ""

        def ready():
            if os.path.exists(file): os.remove(file)
            if again:
                shutil.copyfile(path, file)
                os.utime(file, (1e9, 1e9))

        lines = [["sh", "-c", line.format(*map(shlex.quote, (t, path, file)))] for t in programs]
        report(name, shown, locale, compare(names, lines, locale, o.runs, ready if target else None, file))
        if target: os.remove(file)

    through("From a pipe", "cat log | sed s/Mozilla/Netscape/", "cat {1} | {0} s/Mozilla/Netscape/", "log", "C")
    through("Into a file", "sed s/e/E/g prose > out", "{0} s/e/E/g {1} > {2}", "prose", "C", "out")
    through("In place", "sed -i 's/ 404 / 410 /' log", "{0} -i 's/ 404 / 410 /' {2}", "log", "C", "edited", True)
    if wanted("200 runs on three lines startup"):
        path = os.path.join(HERE, "data", "tiny")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f: f.write("pear\napple\nfig\n")
        line = "i=0; while [ $i -lt 200 ]; do {} s/a/b/ '{}'; i=$((i+1)); done"
        got = compare(names, [["sh", "-c", line.format(shlex.quote(t), path)] for t in programs], US, o.runs)
        report("200 runs on three lines", "sed s/a/b/ tiny", US, got)
    if o.json:
        with open(o.json, "w") as f: json.dump(out, f, indent=1)
    if bad: sys.exit(f"wrong: {', '.join(bad)}")


main()
