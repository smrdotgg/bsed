#!/usr/bin/env python3
"""Runs random scripts through GNU sed and bsed, and shows where they differ.

    tests/fuzz.py [--kind KIND] [--seed N] [--seconds N] [--jobs N] [--gnu PATH] [--ours PATH]

Exits with 1 if anything differs. A failing case prints as a command that can be run again.
"""
import argparse, multiprocessing, os, random, re, shlex, shutil, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCALES = ['C.UTF-8', 'C']


class Maker:
    """Makes random cases of one kind."""

    def __init__(self, rng, kind):
        self.r = rng
        self.kind = kind
        self.utf8 = kind == 'utf8' or rng.random() < 0.05
        self.letters = rng.choice(['ab', 'abc', 'aAbB', 'ab_ ', 'abc\t', 'xyz01', 'ab.*'])
        if self.utf8:
            self.letters = rng.choice(['aé', 'éèa', 'ß→a', '日本a', 'äÄaA', 'é\u0301a', '😀a'])

    def chance(self, p):
        return self.r.random() < p

    def char(self):
        return self.r.choice(self.letters)

    # Patterns.

    def in_list(self):
        r = self.r
        n = r.randint(1, 3)
        out = []
        for _ in range(n):
            k = r.random()
            if k < 0.6:
                c = self.char()
                out.append(c if c not in ']^-[\\' else 'a')
            elif k < 0.8:
                # GNU sed orders other characters as the locale does, or refuses them.
                a, b = sorted(r.choice([c for c in self.letters if c < '\x7f'] + ['a', 'c']) for _ in range(2))
                out.append(f'{a}-{b}')
            else:
                out.append('[:' + r.choice(['alpha', 'digit', 'space', 'upper', 'lower', 'alnum', 'punct', 'blank', 'xdigit', 'print', 'graph', 'cntrl']) + ':]')
        s = ''.join(out)
        if self.chance(0.1):
            s = ']' + s
        if self.chance(0.1):
            s += '-'
        if self.chance(0.05):
            s += '\\n'
        return '[' + ('^' if self.chance(0.3) else '') + s + ']'

    def atom(self, depth):
        r = self.r
        k = r.random()
        if k < 0.5:
            c = self.char()
            return {'.': '\\.', '*': '\\*', '[': '\\['}.get(c, c)
        if k < 0.6:
            return '.'
        if k < 0.72:
            return self.in_list()
        if k < 0.77:
            return r.choice(['\\w', '\\W', '\\s', '\\S'])
        if k < 0.80:
            return '\\n'
        if k < 0.83 and self.groups > 0:
            self.back = True
            return '\\' + str(r.randint(1, min(9, self.groups)))
        if depth > 0:
            self.opened += 1
            mine = self.opened
            s = self.alternatives(depth - 1)
            self.groups = max(self.groups, mine) if self.opened == mine else self.opened
            return f'({s})' if self.e else f'\\({s}\\)'
        return self.char()

    def times(self):
        r = self.r
        k = r.random()
        plus = '' if self.e else '\\'
        if k < 0.45:
            return '*'
        if k < 0.6:
            return plus + '+'
        if k < 0.75:
            return plus + '?'
        a = r.randint(0, 3)
        b = r.choice(['', ',', f',{a + r.randint(0, 2)}'])
        return f'{plus}{{{a}{b}{plus}}}'

    def branch(self, depth):
        r = self.r
        out = []
        if self.chance(0.12):
            out.append('^')
        for _ in range(r.choice([0, 1, 1, 2, 2, 3, 4])):
            if self.chance(0.06):
                out.append(r.choice(['\\b', '\\B', '\\<', '\\>', '\\`', "\\'"]))
            a = self.atom(depth)
            if self.chance(0.35):
                a += self.times()
            out.append(a)
        if self.chance(0.12):
            out.append('$')
        return ''.join(out)

    def alternatives(self, depth):
        n = self.r.choice([1, 1, 1, 1, 2, 2, 3])
        return ('|' if self.e else '\\|').join(self.branch(depth) for _ in range(n))

    def pattern(self):
        self.groups = self.opened = 0
        self.back = False
        p = self.alternatives(self.r.choice([0, 1, 1, 2, 3]))
        return p.replace('/', '\\/')

    # Input.

    def text(self, most=6):
        r = self.r
        lines = []
        for _ in range(r.randint(0, most)):
            n = r.choice([0, 1, 2, 3, 5, 8, 13, 40])
            lines.append(''.join(self.char() for _ in range(r.randint(0, n))))
        s = '\n'.join(lines).encode()
        if lines and self.chance(0.85):
            s += b'\n'
        if self.utf8 and self.chance(0.2) and s:
            b = bytearray(s)
            for _ in range(r.randint(1, 3)):
                b[r.randrange(len(b))] = r.choice([0xff, 0xc3, 0x80, 0xe2, 0xf0, 0x61])
            s = bytes(b)
        if self.z:
            s = bytes(r.choice(b'\n\0') if c == 10 and self.chance(0.7) else c for c in s)
        return s

    # Scripts.

    def replacement(self):
        r = self.r
        out = []
        for _ in range(r.randint(0, 4)):
            k = r.random()
            if k < 0.35:
                out.append(self.char().replace('\\', 'a'))
            elif k < 0.5:
                out.append('&')
            elif k < 0.75 and self.groups:
                out.append('\\' + str(r.randint(0, min(9, self.groups))))
            elif k < 0.85:
                out.append(r.choice(['\\U', '\\L', '\\u', '\\l', '\\E']))
            elif k < 0.9:
                out.append('\\n')
            else:
                out.append(r.choice(['<', '>', '\\&', 'xyz']))
        return ''.join(out)

    def substitution(self):
        r = self.r
        p = self.pattern()
        if p == '' and self.chance(0.9):
            p = self.char()
        f = r.choice(['', '', 'g', 'g', 'g', '2', '3g', 'p', 'gp', 'I', 'gI', 'M', 'Mg', 'gMI'])
        return f's/{p}/{self.replacement()}/{f}'

    def address(self):
        r = self.r
        k = r.random()
        if k < 0.3:
            return str(r.randint(1, 7))
        if k < 0.45:
            return '$'
        if k < 0.55:
            return f'{r.randint(0, 4)}~{r.randint(0, 3)}'
        return '/' + (self.pattern() or 'a') + '/' + r.choice(['', '', '', 'I', 'M'])

    def addresses(self):
        r = self.r
        k = r.random()
        if k < 0.4:
            return ''
        a = self.address()
        if k > 0.7:
            e = r.random()
            if e < 0.1:
                a = '0'
                b = '/' + (self.pattern() or 'a') + '/'
            elif e < 0.25:
                b = f'+{r.randint(0, 3)}'
            elif e < 0.4:
                b = f'~{r.randint(0, 4)}'
            else:
                b = self.address()
            a = f'{a},{b}'
        return a + ('!' if self.chance(0.2) else '')

    def command(self, depth):
        r = self.r
        k = r.random()
        a = self.addresses()
        one = a.split(',')[0] if ',' in a and '/' not in a else a
        if k < 0.3:
            return a + self.substitution()
        if k < 0.65:
            return a + r.choice('pdDgGhHnNPxz=pGHNPDxh')
        if k < 0.70:
            return a + r.choice(['a\\\n', 'i\\\n', 'c\\\n', 'a ', 'i ', 'c ']) + r.choice(['foo', 'x\\\ny', '  z', '', '\\tq'])
        if k < 0.75:
            x, y = self.letters[:2], self.letters[1::-1]
            return f'{a}y/{x}/{y}/'.replace('*', 'a').replace('.', 'b')
        if k < 0.78:
            return a + r.choice(['l', 'l 5', 'l 1', 'l 0', 'F'])
        if k < 0.82:
            return a + r.choice(['r in1', 'r nope', 'R in2', 'R in1', 'w /dev/stdout', 'w out', 'W out', 'W /dev/stdout'])
        if k < 0.84:
            return ('' if ',' in a else a) + r.choice(['q', 'Q', 'q5', 'Q7'])
        if k < 0.92 and depth > 0:
            body = '\n'.join(self.command(depth - 1) for _ in range(r.randint(1, 3)))
            return f'{a}{{\n{body}\n}}'
        if k < 0.96:
            self.labels += 1
            return f'{a}{r.choice("btT")}l{r.randint(1, 2)}'
        return a + r.choice('btT')

    def script(self):
        self.groups = 0
        self.labels = 0
        out = [self.command(2) for _ in range(self.r.randint(1, 5))]
        # Labels go anywhere, so some of these scripts never end.
        for i in (1, 2):
            if any(f'l{i}' in c for c in out):
                at = len(out) if self.chance(0.7) else self.r.randint(0, len(out))
                out.insert(at, f':l{i}')
        return '\n'.join(out)

    # Which lines commands are for, with nothing else that is hard.

    def spot(self):
        r = self.r
        k = r.random()
        if k < 0.35:
            return str(r.randint(1, 12))
        if k < 0.42:
            return '$'
        if k < 0.47:
            return f'{r.randint(0, 6)}~{r.randint(0, 4)}'
        return r.choice(['/a/', '/b/', '/c/', '/a/', '/b/', '/^$/', '/q/', '/./', '//' if self.chance(0.3) else '/ab/'])

    def spots(self):
        r = self.r
        k = r.random()
        if k < 0.25:
            return ''
        a = self.spot()
        if k > 0.55:
            e = r.random()
            b = f'+{r.randint(0, 5)}' if e < 0.1 else f'~{r.randint(0, 5)}' if e < 0.2 else self.spot()
            a = f'{a},{b}'
        return a + ('!' if self.chance(0.2) else '')

    def part(self, depth):
        r = self.r
        k = r.random()
        if k < 0.35 and depth > 0:
            return self.spots() + '{\n' + '\n'.join(self.part(depth - 1) for _ in range(r.randint(1, 3))) + '\n}'
        if k < 0.9:
            return self.spots() + r.choice(['p', 'p', 'p', 'd', 'd', 's/a/b/', 's/b/a/p', 's/a/xa/g', 's/c/&&/', 's//z/', 'y/abc/bca/', 'G', 'P', '=', 'a\\\nX', 'i\\\nY', 'bl1', 'b'])
        return self.spots() + r.choice(['n', 'N', 'D', 'h', 'H', 'g', 'x', 'q', 'tl1', 'T', 'l', 'z', 'c\\\nZ', 'w out'])

    def parts(self):
        s = '\n'.join(self.part(3) for _ in range(self.r.randint(1, 4)))
        return s + '\n:l1' + ('\n' + self.part(1) if self.chance(0.5) else '') if 'l1' in s else s

    def few(self):
        """Many short lines."""
        r = self.r
        pool = r.choice([['a', 'b', 'c', ''], ['a', 'b', 'ab', 'c'], ['a'], [''], ['b', 'c', 'd', 'd', 'd', 'a'], ['d', 'e', 'f', 'g', 'ab']])
        s = ''.join(r.choice(pool) + '\n' for _ in range(r.choice([r.randint(0, 6), r.randint(4, 16), r.randint(10, 60)])))
        return (s[:-1] if self.chance(0.1) else s).encode()

    def broken(self):
        s = list(self.script())
        r = self.r
        for _ in range(r.randint(1, 3)):
            i = r.randint(0, len(s))
            k = r.random()
            if k < 0.4 and i < len(s):
                del s[i]
            elif k < 0.8:
                s.insert(i, r.choice('/\\[](){},;!~+*^$#0123 \n}{sypdqwrabct:=&'))
            elif i < len(s):
                s[i] = r.choice('/\\[](){},;!~+*^$')
        s = ''.join(s)
        # Nothing here should run programs or write files with odd names.
        return re.sub(r'[eWwrR]', 'p', s)

    def case(self):
        r = self.r
        self.e = self.chance(0.5)
        self.z = self.chance(0.1)
        args = []
        if self.e:
            args.append('-E')
        if self.z:
            args.append('-z')
        if self.chance(0.3):
            args.append('-n')
        if self.chance(0.05):
            args.append(r.choice(['-u', '-s', '--posix', '-s']))
        if self.kind == 'regex' or self.kind == 'utf8' and self.chance(0.7):
            s = self.substitution()
            if self.chance(0.3):
                s = r.choice(['N;', 'N;N;', '$!N;']) + s
        elif self.kind == 'broken':
            s = self.broken()
        elif self.kind == 'lines':
            s = self.parts()
            self.text = lambda most=0: self.few()
        else:
            s = self.script()
        args += ['-e', s]
        files = {'in1': self.text(), 'in2': self.text()}
        stdin = b''
        k = r.random()
        if self.kind in ('regex', 'utf8') or k < 0.5:
            stdin = self.text(12)
        elif k < 0.6:
            args += ['-i', 'in1', 'in2']
        elif k < 0.65:
            args += ['-i.bak', 'in1', 'nope', 'in2']
        elif k < 0.8:
            args += ['in1', 'in2']
        elif k < 0.9:
            args += ['-s', 'in1', 'in2']
        else:
            args += ['in1', '-', 'nope']
            stdin = self.text()
        # Some that don't fit into one buffer.
        if stdin.endswith(b'\n') and self.chance(0.03):
            stdin *= r.choice([100, 3000, 30000]) // len(stdin) * 20 + 1
        locale = 'C.UTF-8' if self.utf8 and self.chance(0.9) else r.choice(LOCALES)
        return args, stdin, files, locale


def run(program, args, stdin, files, locale, where, most=0.5):
    for f in os.listdir(where):
        os.unlink(os.path.join(where, f))
    for name, data in files.items():
        with open(os.path.join(where, name), 'wb') as f:
            f.write(data)
    env = {'LC_ALL': locale, 'PATH': os.environ['PATH']}
    try:
        p = subprocess.run(['sed'] + args, executable=program, input=stdin, capture_output=True, cwd=where, env=env, timeout=most)
    except subprocess.TimeoutExpired:
        return 'endless'
    left = {}
    for name in sorted(os.listdir(where)):
        with open(os.path.join(where, name), 'rb') as f:
            left[name] = f.read()
    return p.returncode, p.stdout, p.stderr, left


def count_stray(r):
    """How many bytes of the output and the files aren't part of a character."""
    return sum(1 for d in [r[1], *r[3].values()] for c in d.decode(errors='surrogateescape') if '\udc80' <= c <= '\udcff')


def is_known(case, a, b):
    """Whether this is one of the differences that the README lists, or comes from a bug in GNU sed."""
    args, stdin, files, locale = case
    script = args[args.index('-e') + 1]
    if isinstance(a, str) or isinstance(b, str):
        return False
    # A script that makes no sense already leaves the files that it writes empty.
    if a[0] == b[0] == 1 and a[1:3] == b[1:3] and a[3].get('out') == b'' and 'out' not in b[3]:
        return True
    # Back references to groups that repeat make it miss matches, print garbage or crash.
    patterns = [m[1] for m in re.findall(r'(?:^|[;{},!\s0-9]|s)([/|,])((?:\\.|\[\^?\]?[^]]*\]|(?!\1).)*)(?=\1)', script, re.S)]
    if any(re.search(r'\\[1-9]', x) and re.search(r'\)\\?[*+?{]', x) for x in patterns):
        return True
    # With -z, one part of it lets `^` match after a newline within a match, and another doesn't.
    if '-z' in args and any(re.search(r'[^[]\^', x) for x in patterns):
        return True
    # An end of the text with more after it matches before a newline in an address, but not in an `s`.
    if any(re.search(r"\$\\?\)|\\'.", x, re.S) for x in patterns):
        return True
    if not script.isascii():
        # Other characters can't end a range in every locale, and GNU sed says so.
        if a[0] == b[0] == 1 and b'Invalid collation character' in a[2] and b'Invalid range end' in b[2]:
            return True
    if locale == 'C':
        # Changing the case of a byte that isn't ASCII gives 0xFF.
        return a[0] == b[0] and a[1].count(b'\xff') > b[1].count(b'\xff') and re.search(r'\\[ULul]', script) is not None
    if a[0] != b[0] or a[2] != b[2]:
        return False
    # It takes characters apart when it matches nothing between their bytes.
    if count_stray(a) > count_stray(b):
        return True
    if re.search(r'[/|,][gpMIi]*[0-9]+[gpMIi]*(?:[\n;}]|$)', script) and not (stdin.isascii() and all(d.isascii() for d in files.values())):
        return True
    # Stray bytes make `y` skip or repeat others, and count as letters next to letters.
    return any(count_stray((0, d, b'', {})) for d in [stdin, *files.values()]) and re.search(r'y/|\\[bB<>]', script) is not None


def shown(case, a, b):
    args, stdin, files, locale = case
    out = [f'LC_ALL={locale} sed {shlex.join(args)}', f'  stdin {stdin!r}']
    if any(f in ' '.join(args) for f in files):
        out.append(f'  files {files!r}')
    if isinstance(a, str) or isinstance(b, str):
        return '\n'.join(out + [f'  gnu  {a!r}'[:300], f'  ours {b!r}'[:300]])
    for name, x, y in zip(('code', 'stdout', 'stderr', 'files'), a, b):
        if x != y:
            out += [f'  gnu  {name} {x!r}'[:600], f'  ours {name} {y!r}'[:600]]
    return '\n'.join(out)


def work(job):
    kind, seed, seconds, gnu, ours, most = job
    end = time.time() + seconds
    done, known, bad = 0, 0, []
    where = tempfile.mkdtemp(prefix='bsed-fuzz-')
    try:
        while time.time() < end and len(bad) < most:
            case = Maker(random.Random(f'{kind}/{seed}/{done}'), kind).case()
            if any('\0' in a for a in case[0]):
                continue
            a = run(gnu, *case, where)
            done += 1
            if a == 'endless':
                continue
            # The machine may be busy, but this one should come to an end as well.
            b = run(ours, *case, where, 5)
            # With -u it takes lines one at a time, and otherwise many at once where it can.
            c = run(ours, ['-u'] + case[0], *case[1:], where, 5)
            if b != c and 'endless' not in (b, c):
                bad.append(f'[{kind}/{seed}/{done - 1}] with and without -u: ' + shown(case, c, b))
            elif a != b and is_known(case, a, b):
                known += 1
            elif a != b:
                bad.append(f'[{kind}/{seed}/{done - 1}] ' + shown(case, a, b))
    finally:
        shutil.rmtree(where)
    return kind, done, known, bad


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--kind', default='regex,script,utf8,lines,broken')
    p.add_argument('--seed', default=str(int(time.time())))
    p.add_argument('--seconds', type=float, default=20)
    p.add_argument('--jobs', type=int, default=os.cpu_count())
    p.add_argument('--most', type=int, default=20, help='differences to show for each kind')
    p.add_argument('--allow', type=float, default=0, help='share of cases that can differ, as GNU sed has faults that nothing here knows of')
    p.add_argument('--gnu', default=shutil.which('gsed') or shutil.which('sed'))
    p.add_argument('--ours', default=os.path.join(ROOT, 'build', 'bsed'))
    o = p.parse_args()
    kinds = o.kind.split(',')
    rounds = max(1, -(-o.jobs // len(kinds)))
    jobs = [(k, f'{o.seed}.{i}', o.seconds * o.jobs / (len(kinds) * rounds), os.path.abspath(shutil.which(o.gnu)), os.path.abspath(o.ours), o.most) for i in range(rounds) for k in kinds]
    with multiprocessing.Pool(o.jobs) as pool:
        results = pool.map(work, jobs, chunksize=1)
    total = 0
    for kind, done, known, bad in results:
        for b in bad:
            print(b)
        total += len(bad)
        print(f'{kind}: {done} cases, {len(bad)} differ, {known} known')
    print(f'seed {o.seed}')
    sys.exit(total > o.allow * sum(done for _, done, _, _ in results))


if __name__ == '__main__':
    main()
