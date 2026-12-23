#!/usr/bin/env python3
"""Runs searches that have a loop of their own, over many bytes at once, and compares with GNU sed.

    tests/loops.py BSED [--gnu PATH] [--seconds N] [--seed N] [--most N]

The inputs are made of few different characters, so that there are many matches and near matches, and are
around the sizes where a loop starts, ends, or leaves the rest to others. Exits with 1 if anything differs.
"""
import argparse, os, random, shlex, shutil, subprocess, sys, tempfile, time

SIZES = [5, 10, 40, 63, 64, 65, 127, 128, 129, 300, 1000, 5000, 40000, 300000, 1500000]
UTF8 = 'en_US.UTF-8' if sys.platform == 'darwin' else 'C.UTF-8'


def quoted(text):
    return ''.join('\\' + c if c in '.*[\\/' else c for c in text)


def text_in(r, units, size):
    """Lines from `units` until there are `size` characters. The last one may have no end."""
    lines, got = [], 0
    while got < size:
        lines.append(r.choice(units))
        got += len(lines[-1]) + 1
    return '\n'.join(lines) + r.choice(['\n', '\n', ''])


def finds(r):
    """Lines with a text in them, and the text for another that is just as long."""
    few = r.choice(['ab', 'abc ', 'ab \t.', 'aA0', 'xyzé ', 'aaab'])
    word = lambda n: ''.join(r.choice(few) for _ in range(n))
    line = r.choice([0, 1, 3, 20, 60, 64, 150, 3000])
    text = word(r.choice([1, 2, 3, 5, 8, 9, 16, 31, 32, 33, 40]))
    often = r.choice([0, .1, .5, .95])
    units = [word(r.randint(0, 2 * line + 1)) + (text if r.random() < often else '') + word(r.randint(0, line)) for _ in range(40)]
    if r.random() < .3:
        text = text[:r.randint(1, len(text))]
    t, same = quoted(text), ''.join(r.choice(few.replace('.', '-')) for _ in text)
    how = r.choice(['', 'g'])
    return units, r.choice([
        [f'/{t}/d'], ['-n', f'/{t}/p'], [f'/{t}/!d'], ['-n', f'/{t}/!p'], [f's/{t}/{same}/{how}'], [f's/{t}/{same}/{how};/{quoted(text[0])}/d'],
        [f'/{t}/d;s/a/bb/'], [f'2,$s/{t}/{same}/{how}'], ['-n', f'/{t}/!s/a/b/gp'], ['-z', f'/{t}/d'],
    ])


def edges(r):
    """What a line starts with, ends with, or is all of."""
    few = r.choice([' ab', ' \t', 'a \t', '#a ', '\ra', 'xyz é ', '  \n', 'a\0 '])
    word = lambda n: ''.join(r.choice(few) for _ in range(n))
    run = lambda: r.choice([' ', '\t', 'a', '#', '\r']) * r.choice([0, 0, 0, 1, 2, 63, 64, 65, 200])
    line = r.choice([0, 1, 2, 5, 30, 64, 130, 1000])
    units = [r.choice([run(), '']) + word(r.randint(0, line)) + r.choice([run(), '']) for _ in range(40)] + [run(), ''] * r.choice([0, 0, 5, 40])
    x = r.choice(['[ \t]', '[[:space:]]', ' ', 'a', '[ab]', '[^a]', '#', '\\r', '[[:alpha:]]', '[^[:space:]]', '.', '[a-c ]', 'é', '[é ]'])
    some = lambda: x + x + '*' if r.random() < .1 else x + r.choice(['*', '*', '*', '\\+', ''])
    p = r.choice([f'^{some()}', f'{some()}$', f'^{some()}$', '^$', '^', '$'])
    new = ''.join(r.choice('XY- ') for _ in range(r.choice([0, 0, 0, 1, 4, 31, 32, 33])))
    how = r.choice(['', '', '', 'g', '2'])
    return units, r.choice([
        [f's/{p}/{new}/{how}'], [f's/{p}/{new}/{how}'], [f'/{p}/d'], ['-n', f'/{p}/p'], [f'/{p}/!d'], ['-n', f'/{p}/!p'], [f's/{p}/{new}/{how};/{r.choice(["^$", p])}/d'],
        [f'/a/s/{p}/{new}/'], [f'/{p}/s/a/{new}/g'], ['-z', f's/{p}/{new}/'], ['-n', f's/{p}/{new}/p'], [f'/{p}/{{s/a/b/;d\n}}'],
    ])


def joins(r):
    """Every so many lines on one."""
    word = lambda n: ''.join(r.choice('ab ') for _ in range(n))
    line = r.choice([0, 1, 3, 20, 60, 150, 3000])
    units = [word(r.randint(0, 2 * line)) for _ in range(40)]
    more = r.choice(['N', '$!N'])
    n = r.choice([1, 1, 1, 2, 3, 8])
    new = r.choice(['', ' ', '\\t', ', ', '<&>', '\\n', 'x' * 33])
    return units, [';'.join([more] * n + [f's/\\n/{new}/' + ('g' if n > 1 or r.random() < .5 else '')])]


def numbers(r):
    """Numbers of lines, all of them or some."""
    word = lambda n: ''.join(r.choice('ab ') for _ in range(n))
    line = r.choice([0, 0, 1, 3, 20, 60, 1000])
    units = [word(r.randint(0, 2 * line)) for _ in range(40)]
    which = r.choice(['', '', '/a/', '/ab*a/', '/^$/', '/b/!', '3~4', '5,99', '$!', '$', '/aa/,/bb/', '9,/b/'])
    return units, r.choice([[f'{which}='], [f'{which}='], ['-n', f'{which}='], [f's/a/xy/;{which}='], ['-n', f's/a/xy/;{which}='], [f'/a/d;{which}='], [f'{which}=;s/b/c/'], ['-n', f'{which}{{=;p\n}}'], ['-z', f'{which}='], ['-n', f'{which}=;/b/p']])


def cases(r):
    """A text in either case, as a flag has it or in brackets."""
    few = r.choice(['abAB', 'aA ', 'thTH e', 'kKsS', 'xX1@`[{', 'éÉeE', 'zZ-_'])
    word = lambda n: ''.join(r.choice(few) for _ in range(n))
    line = r.choice([0, 3, 20, 60, 150])
    text = word(r.choice([1, 1, 2, 3, 4, 7, 8, 9, 12, 17, 33, 40]))
    turned = lambda: ''.join(r.choice([c.upper(), c.lower()]) for c in text)
    units = [word(r.randint(0, 2 * line)) + (turned() if r.random() < .3 else '') + word(r.randint(0, line)) for _ in range(40)]
    t = quoted(text)
    both = ''.join(f'[{c.lower()}{c.upper()}]' if c.isascii() and c.isalpha() and r.random() < .6 else quoted(c) for c in text)
    new, how = r.choice(['', 'x', 'XYZ', '<&>', '-' * len(text), 'y' * 33]), r.choice(['', 'g', 'g', '2'])
    return units, r.choice([
        [f's/{t}/{new}/I{how}'], [f'/{t}/Id'], ['-n', f'/{t}/Ip'], ['-n', f'/{t}/I!p'], [f's/{both}/{new}/{how}'], [f'/{both}/d'], ['-E', f's/{t}+x?/{new}/I{how}'],
        ['-n', f'/x*{t}/Ip'], [f's/a.*{t}/{new}/I'], [f'/{t}/I,/{quoted(text[0])}/Id'], ['-n', f'h;s/{t}/{new}/Ip'],
    ])


# Sets of characters, some that they have, and how else to write them.
SETS = {'[a-c]': 'abc', '[ab]': 'ab', 'a': 'a', 'x': 'x', ' ': ' ', ',': ',', '-': '-', '"': '"', '[0-9]': '0127', '[^ ]': 'ab,-é0"', '[^,]': 'ab -x', '[^"]': 'ab, é', '[[:alpha:]]': 'abxé', '[[:space:]]': ' \t',
        '[^[:space:]]': 'a0,é', '.': 'a ,é', '\\.': '.', '[é,]': 'é,', 'é': 'é', '[a-c0-9_]': 'ab01_', '\\w': 'a0_é', '[,;:. ]': ',;. '}


def chains(r):
    """Characters of one kind after those of another, so that it's mostly clear where each kind ends."""
    parts = []
    for _ in range(r.choice([1, 2, 2, 3, 3, 4, 5, 6, 9])):
        x = r.choice([k for k in SETS if not parts or k != parts[-1][0]])
        parts.append((x, r.choice(['', '', '', '+', '+', '*', '*', '?', '{2}', '{1,3}', '{2,}', '{3}'])))
    count = lambda q: {'': 1, '+': r.choice([1, 1, 2, 3, 7, 40]), '*': r.choice([0, 1, 2, 5, 33]), '?': r.choice([0, 1]), '{2}': 2, '{1,3}': r.choice([1, 2, 3, 4]), '{2,}': r.choice([1, 2, 5]), '{3}': 3}[q]

    def sample():
        out = ''.join(r.choice(SETS[x]) for x, q in parts for _ in range(count(q)))
        if r.random() < .3 and out:
            i = r.randrange(len(out))
            out = out[:i] + r.choice(['', ' ', 'a', ',', '0']) + out[i + 1:]
        return out
    few = ''.join(SETS[x] for x, _ in parts) + ' '
    often = r.choice([.05, .5, .9])
    units = [''.join(sample() if r.random() < often else ''.join(r.choice(few) for _ in range(r.randint(0, 9))) for _ in range(r.choice([0, 1, 2, 5, 20]))) for _ in range(40)]
    # Groups around some of the parts, but not across each other.
    p, groups, i = '', 0, 0
    # GNU sed gets those wrong in loops.
    wordy = r.random() < .3
    edge = lambda: r.choice([r'\b', r'\<', r'\>']) if wordy and r.random() < .2 else ''
    while i < len(parts):
        n = r.randint(1, len(parts) - i) if groups < 9 and r.random() < .4 else 0
        body = ''.join(edge() + x + q for x, q in parts[i:i + max(n, 1)])
        if n and r.random() < .2 and n > 1 and groups < 8:
            k = r.randint(1, n - 1)
            body = '(' + ''.join(x + q for x, q in parts[i:i + k]) + ')' + ''.join(x + q for x, q in parts[i + k:i + n])
            groups += 1
        if n:
            groups += 1
            body = f'({body})' + ('{2}' if not wordy and r.random() < .1 else '')
        p += body
        i += max(n, 1)
    p = r.choice([''] * 6 + ['^']) + p + edge() + r.choice([''] * 9 + ['$'])
    piece = lambda: r.choice(['&', '-', '', 'xyz', ', ', 'long ' * 7] + [f'\\{g + 1}' for g in range(groups)] * 3)
    new = ''.join(piece() for _ in range(r.choice([0, 1, 2, 3, 5]))).replace('&', r.choice(['&', '&', '<&>', '&' if wordy else r'\U&\E']))
    return units, r.choice([['-E', f's/{p}/{new}/g']] * 5 + [['-E', f's/{p}/{new}/'], ['-E', f's/{p}/{new}/2'], ['-nE', f's/{p}/{new}/gp'], ['-nE', f'/{p}/p'], ['-E', f'/{p}/d'], ['-E', f'/a/s/{p}/{new}/g'],
                            ['-E', f's/{p}/{new}/Ig'], ['-E', f'$!N;s/{p}/{new}/g'], ['-zE', f's/{p}/{new}/g'], ['-E', f'/x/{{s/{p}/{new}/;t\ns/a/b/\n}}'], ['-E', f's/{p}/{new}/3g']])


def forgets(gnu, args, env, text, theirs, ours):
    """Whether GNU sed says the same as bsed about each line in question if it's the only one. What it finds
    can depend on the lines before: with (x[^,]{1,3})\\>, x-x- ends in a word after a line with x b."""
    lines, theirs, ours = text.encode().split(b'\n'), theirs.split(b'\n'), ours.split(b'\n')
    if not len(lines) == len(theirs) == len(ours):
        return False
    odd = [i for i in range(len(lines)) if theirs[i] != ours[i]]
    return len(odd) <= 50 and all(subprocess.run(['sed'] + args, executable=gnu, env=env, input=lines[i], capture_output=True).stdout == ours[i] for i in odd)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('bsed')
    p.add_argument('--gnu', default=shutil.which('gsed') or shutil.which('sed'))
    p.add_argument('--seconds', type=float, default=20)
    p.add_argument('--seed', default=str(int(time.time())))
    p.add_argument('--most', type=int, default=10, help='differences to show')
    o = p.parse_args()
    r = random.Random(o.seed)
    seds = [os.path.abspath(shutil.which(o.gnu)), os.path.abspath(o.bsed)]
    count = bad = known = 0
    end = time.monotonic() + o.seconds
    with tempfile.TemporaryDirectory(prefix='bsed-loops-') as where:
        path = os.path.join(where, 'in')
        while time.monotonic() < end:
            units, args = r.choice([finds, finds, edges, cases, joins, numbers, chains, chains, chains])(r)
            size = r.choice(SIZES)
            text = text_in(r, units, size)
            with open(path, 'w', newline='', encoding='utf-8') as f:
                f.write(text)
            # bsed looks right at files that nobody has touched for a while, and reads others.
            when = r.choice([1e9, time.time()])
            os.utime(path, (when, when))
            # GNU sed's \\U makes 0xFF of all that isn't ASCII in the C locale, and in others it finds edges
            # of words next to that.
            script = ' '.join(args)
            locale = UTF8 if '\\U' in script else 'C' if '\\b' in script or '\\<' in script or '\\>' in script else r.choice(['C', UTF8])
            env = {'PATH': os.environ['PATH'], 'LC_ALL': locale, 'BLOOD_THREADS': r.choice(['1', '4'])}
            seen = []
            for sed in seds:
                done = subprocess.run(['sed'] + args + ['in'], executable=sed, cwd=where, env=env, capture_output=True)
                seen.append((done.returncode, done.stdout))
            count += 1
            if seen[0] != seen[1]:
                if seen[0][0] == seen[1][0] and forgets(seds[0], args, env, text, seen[0][1], seen[1][1]):
                    known += 1
                    continue
                bad += 1
                if bad <= o.most:
                    print(f'differs: LC_ALL={env["LC_ALL"]} sed {shlex.join(args)}\n  {size} bytes with lines like {units[0][:60]!r}, {units[1][:60]!r}\n'
                          f'  GNU: {seen[0][0]}, {len(seen[0][1])} bytes; bsed: {seen[1][0]}, {len(seen[1][1])} bytes')
    print(f'{count} searches with seed {o.seed}, {bad} differ, {known} known')
    sys.exit(bad > 0)


if __name__ == '__main__':
    main()
