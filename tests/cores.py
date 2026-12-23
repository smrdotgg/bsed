#!/usr/bin/env python3
"""Runs random scripts on files that are large enough for several threads and for loops that do many bytes at once, and compares with GNU sed.

    tests/cores.py BSED [--gnu PATH] [--seconds N] [--seed N] [--most N]

What can go wrong here is where one thread's block ends and the next one's starts, so the inputs have
lines, ranges and joined lines of all lengths there. Exits with 1 if anything differs.

For most scripts these files are too small to be worth several threads. CI also runs this with a bsed
that starts them anyway, where LARGE in src/machine.blood is 0.
"""
import argparse, hashlib, os, random, shlex, shutil, signal, subprocess, sys, tempfile, threading, time

# More bytes than any output that is of interest.
MOST = 1 << 28

PATHS = ['/', '/api/v1/users', '/healthz', '/static/app.js', '/login', '/search?q=sed']
WORDS = 'the of and a to in is was he for it with as his on be at by house water people there which would about'.split()

# For each input, patterns that are common, rare and never found in it.
ENDS = {
    'log': ['/:00:1/', '/ 404 /', '/healthz/', '/POST.*curl/', '/ 10.1/', '/^10\\.2/', '/:0[0-9]:59 /', '/zzz/'],
    'prose': ['/^$/', '/the/', '/^t/', '/wat/', '/water$/', '/house of/', '/zzz/'],
    'numbers': ['/00$/', '/^1/', '/77/', '/000$/', '/12345/', '/9$/', '/zzz/'],
}
VERBS = ['d', 'p', 's/e/E/g', 's/[0-9]*/<&>/', '{/a/d;s/1/one/g\n}', 'y/abc/xyz/', '!d', '!s/^/> /', 'a\\\nxx', '{s/ /_/;p\n}', 'G', 's/[0-9][0-9]*/N/g']
BEFORE = ['s/a/A/', '/x/d', '1d', '$d', '5,10d', 's/[a-z]/x/g', '$!d', '3q']

WHERE = ['', '', '', '', '/a/', '/1/', '/^$/', '/\\\\$/', '/the/', '$', '$!', '/e/!', '/0$/', '/[05]$/', '/x/']
STEPS = ['N', 'N', 'n', 'p', 's/\\n/ /', 's/\\\\\\n//', 's/a/A/g', 's/[0-9]*/<&>/', 's/\\(.*\\)\\n\\(.*\\)/\\2 \\1/', 'P', 'D', 'd', 'y/abc/xyz/', 'G', 'l 30',
         'a\\\nafter', 'i\\\nbefore', 'c\\\ninstead', 'z', 's/^/> /', 'n;n', 's/e/&&/2', 's/\\n.*//', 'ta', 'Tb', '{N;N\n}', '{s/ /_/;n\n}', '$!{N;/1/d\n}',
         ':@;/\\\\$/{N;s/\\\\\\n//;b@\n}', ':@;/^.\\{1,40\\}$/{$!N;s/\\n/ /;t@\n}', ':@;s/\\(.\\)\\([ .]\\)\\(.*\\)$/\\3\\1/;t@']
# With something left over from most cycles, but not from all.
KEEPS = ['h', 'H', 'x', 'g', 'G', 'x;G', 'H;x;s/\\n/,/g', '{x;p;x\n}', '$!{H;d\n}', '{H;$!d\n}', '{x;s/^\\n//;s/\\n/ /g\n}', '$!N;P;D', 'N;P;D', '$!N;s/a/b/;P;D', '$!N;/^\\(.*\\)\\n\\1$/!P;D']
WHOLE = [
    'n;d', '$!N;s/\\n/ /', 'N;N;s/\\n/+/g', '$!n;s/a/A/;$!n;/e/d', 'N;/a/d;s/\\n/ /',
    '$!N;/^\\(.*\\)\\n\\1$/!P;D', '$!N;s/^\\(.*\\)\\n\\1$/\\1/;t;D', '$!N;/^\\([^\\n]*\\)\\n\\1$/!D;s/\\n.*//',
    '/./{H;$!d\n}\nx;/the/!d;s/^\\n//', '/./{H;d\n}\nx;s/\\n/ /g', ':a;$!N;s/\\n[ab]/ /;ta;P;D', ':a;/\\\\$/{N;s/\\\\\\n//;ta\n}', 'H;$!d;x;s/\\n/,/g',
    '$!N;$!D', '$!{h;d\n}\nx;G', '/^$/{N;/^\\n$/D\n}', '/the/{x;p;x;G\n}', '/^$/!{H;d\n}\n/^$/{x;s/\\n/|/g;G\n}', '$!N;$!N;s/\\n/+/g', '$!N;$!N;P;D', 'x;/^$/d', 'x;$G', '/0$/{x;d\n}\nH;x;s/\\n/ /;h;d',
]

# These have gone wrong before.
KNOWN = [('/^$/,${/a/d\n}', 'prose'), ('1,${/a/d;s/1/one/g\n}', 'prose')] + [(s, f) for s in WHOLE[:9] for f in ('prose', 'numbers', 'blank')] + [('$!N;$!D', 'long'), ('$!N;P;D', 'numbers')] + [(s, f) for s in ('p;n', 'n;n;s/a/A/g', '0~3G') for f in ('prose', 'numbers', 'open')]


def make(r, where):
    """Writes the inputs, a few MB in all."""
    def log(i):
        return f'10.{r.randint(0, 3)}.{r.randint(0, 255)}.7 - - [02/Jan/2025:{i // 3600 % 24:02}:{i // 60 % 60:02}:{i % 60:02} +0000] "{r.choice(["GET", "GET", "POST"])} {r.choice(PATHS)} HTTP/1.1" {r.choice([200, 200, 304, 404])} {r.randint(0, 99999)} "curl/8"\n'

    def prose():
        return ''.join(' '.join(r.choice(WORDS) for _ in range(r.randint(1, 14))) + '\n' if r.random() > .1 else '\n' for _ in range(300))

    def joined(ends):
        return ''.join(' '.join(r.choice(WORDS) for _ in range(r.randint(0, 9))) + ('\\\n' if r.random() < ends else '\n') for _ in range(300))

    files = {
        'log': ''.join(log(i * 7) for i in range(16000)),
        'prose': 'first\n\nnothing of the kind here\n' + prose() * 140 + 'that was all\n',
        'numbers': ''.join(f'{r.randint(0, 10 ** r.randint(1, 9))}\n' for _ in range(180000)),
        'joined': ''.join(joined(.4) for _ in range(60)),
        'chains': ''.join(joined(.97) for _ in range(40)),
        'crlf': (prose() * 14).replace('\n', '\r\n'),
        'blank': ''.join(r.choice(['\n', '\n', '\n', 'a\n', '1 b\\\n', 'the\n']) for _ in range(300000)),
        'open': joined(.4) * 25 + 'no end\\',
        'long': prose() * 6 + 'x y 1 ' * 90000 + '\n' + prose() * 6,
    }
    for name, text in files.items():
        with open(os.path.join(where, name), 'w', newline='') as f:
            f.write(text)
    return list(files)


def ranges(r, _):
    """Lines in bulk, with ranges from one pattern to another."""
    name = r.choice(list(ENDS))
    one = lambda: f'{r.choice(ENDS[name])},{r.choice(ENDS[name] + ["$"])}{r.choice(VERBS)}'
    script = [one() for _ in range(r.choice([0, 1, 1, 1, 2, 3]))]
    if not script or r.random() < .2:
        script.insert(0, r.choice(BEFORE))
    # Lines there are far longer than a block, or have no end.
    return '\n'.join(script), r.choice([name, name, 'long', 'open']) if name == 'prose' else name


def counted(r, names):
    """Every so many lines, with a step or with `n`."""
    verb = lambda: r.choice(VERBS + ['/a/d', '/1/s/$/!/', 's/^/>/', '{/0$/p\n}'])
    if r.random() < .5:
        some = [verb() for _ in range(r.randint(1, 4))]
        return '\n'.join('\n'.join([x, 'n'][:r.randint(1, 2) if r.random() < .3 else 2]) for x in some), r.choice(names)
    return '\n'.join(r.choice([f'{r.randint(0, 5)}~{r.randint(1, 5)}', f'{r.randint(0, 999)}~{r.randint(1, 99)}', '', '/a/']) + verb() for _ in range(r.randint(1, 3))), r.choice(names)


def texts(r, names):
    """One text for another, something put in every line, and patterns that are known by a byte in their middle."""
    new = lambda: ''.join(r.choice('xyz <>12') for _ in range(r.choice([0, 1, 2, 3, 7, 31, 32, 33, 60])))
    old = lambda: r.choice(WORDS + ['e', 'th', ' the ', 'er b', '404', 'GET /', 'curl/8"', '1', '00', 'e t', '\\/', '-', ' +0000] "', 'nothing of the kind here'])
    far = lambda: r.choice(['[0-9]\\{2\\}:[0-9]\\{2\\}', '[0-9]*\\.[0-9]*\\.', '[a-z]\\{3\\} t', '..w', '[^ ]of', '[a-z][a-z]*/[a-z]', '\\(..\\)-', '[A-Z]\\{3,4\\} /', '.\\{5\\}h'])
    def one():
        verb = r.choice([f's/{old()}/{new()}/{r.choice(["", "g", "2", "p"])}', f's/{old()}/{new()}/{r.choice(["", "g"])}', f's/{r.choice("^$")}/{new()}/', f's/{far()}/{r.choice(["", "<&>", new()])}/{r.choice(["", "g"])}',
                         'G', f'a\\\n{new()}', f'i\\\n{new()}', f'{{/{far()}/d\n}}', f's/$/\\n{new()}/'])
        return r.choice(['', '', '', '/a/', '/1/', '$!', '/^$/!', '1,/zzz/']) + verb
    return '\n'.join(one() for _ in range(r.choice([1, 1, 2, 3]))), r.choice(names)


def steps(r, names):
    """Commands that take lines as they go."""
    if r.random() < .3:
        return r.choice(WHOLE), r.choice(names)
    script = []
    steps = STEPS + KEEPS * r.choice([0, 1, 3])
    for i in range(r.randint(1, 5)):
        step = r.choice(steps).replace('@', str(i))
        # A label can't have an address.
        script.append(step if step[0] == ':' else r.choice(WHERE) + step)
    script = '\n'.join(script)
    for label in 'ab':
        if f'{"t" if label == "a" else "T"}{label}' in script:
            script += f'\n:{label}'
    return script, r.choice(names)


def run(sed, args, where, env, seconds):
    """The exit code, how much it printed, and a hash of that. None if it takes too long or prints too much."""
    size, seen = 0, hashlib.sha1()
    with subprocess.Popen(['sed'] + args, executable=sed, cwd=where, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as p:
        timer = threading.Timer(seconds, p.kill)
        timer.start()
        while text := p.stdout.read(1 << 16):
            size += len(text)
            seen.update(text)
            if size > MOST:
                p.kill()
        timer.cancel()
    return None if p.returncode == -signal.SIGKILL else (p.returncode, size, seen.digest())


def main():
    p = argparse.ArgumentParser()
    p.add_argument('bsed')
    p.add_argument('--gnu', default=shutil.which('gsed') or shutil.which('sed'))
    p.add_argument('--seconds', type=float, default=20)
    p.add_argument('--seed', default=str(int(time.time())))
    p.add_argument('--most', type=int, default=10, help='differences to show')
    o = p.parse_args()
    r = random.Random(o.seed)
    gnu = os.path.abspath(shutil.which(o.gnu))
    env = {'PATH': os.environ['PATH'], 'LC_ALL': 'C'}
    count = bad = 0
    end = time.monotonic() + o.seconds
    with tempfile.TemporaryDirectory(prefix='bsed-cores-') as where:
        names = make(r, where)
        known = list(KNOWN)
        while time.monotonic() < end or known:
            script, name = known.pop() if known else r.choice([ranges, ranges, steps, steps, counted, texts, texts])(r, names)
            args = r.choice([[], [], ['-n'], ['-s'], ['-z']] if count >= len(KNOWN) else [[]]) + [script] + [name] * (r.choice([1, 1, 2]) if count >= len(KNOWN) else 2 if script[:2] == '$!' else 1)
            # bsed looks right at files that nobody has touched for a while, and reads others.
            when = r.choice([1e9, time.time()])
            os.utime(os.path.join(where, name), (when, when))
            theirs = run(gnu, args, where, env, 5)
            # Some scripts have no end, print more than anyone would want, or take forever on the longest
            # line. And with an exit code of 4, GNU sed has given up on a text that gets larger and larger.
            if not theirs or theirs[0] == 4:
                continue
            seen = [theirs, run(os.path.abspath(o.bsed), args, where, env, 30)]
            count += 1
            if seen[0] != seen[1]:
                bad += 1
                if bad <= o.most:
                    print(f'differs: sed {shlex.join(args)}\n  GNU: {seen[0][0]}, {seen[0][1]} bytes; bsed: ' + (f'{seen[1][0]}, {seen[1][1]} bytes' if seen[1] else 'no end'))
    print(f'{count} scripts with seed {o.seed}, {bad} differ')
    sys.exit(bad > 0)


if __name__ == '__main__':
    main()
