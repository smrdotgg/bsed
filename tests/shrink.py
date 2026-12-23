#!/usr/bin/env python3
"""Cuts off files while bsed reads them. It should print what it got until then, and never crash.

    tests/shrink.py BSED [--seconds N]
"""
import argparse, os, random, subprocess, sys, tempfile, time

SCRIPTS = [
    ['s/nothing/x/'], ['s/fox/cat/'], ['s/fox/cat/2'], ['/7$/d'], ['/^line [0-9]*7 /!d'], ['-E', 's/[0-9]+/N/g'], ['-n', '/99/,/98/p'],
    ['y/abc/xyz/'], ['$!N;P;D'], ['p'], ['G'], ['s/^/> /'], ['s/$/ ./'], ['-E', r's/(fox) ([0-9]+)$/\2 \1/'], ['s/q.*w/X/g'],
    ['-E', r's/\b(.)/\U\1/g'], ['-E', r's/(.)\1/<\1>/g'], ['-n', 's/9 of/&/p'], ['-n', '/5/{s/e/E/gp}'], ['s/[aeiou]//g;s/ *$//'],
    ['-E', '/(one|two|fox) 1/d'], ['a after'], ['=']]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('bsed')
    p.add_argument('--seconds', type=float, default=20)
    p.add_argument('--quiet', action='store_true', help='make the files look like nobody has touched them for long')
    o = p.parse_args()
    r = random.Random(1)
    whole = ''.join(f'line {i} of the quick brown fox {i * 7919 % 100003}\n' for i in range(700000)).encode()
    bsed = os.path.abspath(o.bsed)
    count = cut = bad = 0
    with tempfile.TemporaryDirectory(prefix='bsed-shrink-') as where:
        path = os.path.join(where, 'in')
        with open(path, 'wb') as f:
            f.write(whole)
        want, took = [], []
        for s in SCRIPTS:
            began = time.perf_counter()
            want.append(subprocess.run([bsed] + s + [path], capture_output=True, check=True).stdout)
            with open(os.devnull, 'wb') as null:
                began = time.perf_counter()
                subprocess.run([bsed] + s + [path], stdout=null, check=True)
            took.append(time.perf_counter() - began)
        end = time.monotonic() + o.seconds
        while time.monotonic() < end:
            with open(path, 'wb') as f:
                f.write(whole)
            if o.quiet:
                os.utime(path, (1e9, 1e9))
            k = r.randrange(len(SCRIPTS))
            size = r.choice([0, r.randrange(len(whole)), r.randrange(len(whole)), 4096 * r.randrange(len(whole) // 4096)])
            with open(os.path.join(where, 'out'), 'w+b') as out:
                run = subprocess.Popen([bsed] + SCRIPTS[k] + [path], stdout=out, stderr=subprocess.PIPE)
                time.sleep(r.random() * took[k] * 1.5)
                os.truncate(path, size)
                err = run.communicate()[1]
                out.seek(0)
                got = out.read()
            count += 1
            # The last line can be cut off, and so be another one than it was.
            sure = got[:got.rfind(b'\n', 0, max(len(got) - 200, 0)) + 1]
            cut += len(got) < len(want[k])
            if run.returncode or err or not want[k].startswith(sure) or b'\0' in got:
                bad += 1
                at = next((i for i in range(min(len(got), len(want[k]))) if got[i] != want[k][i]), None) if bad < 4 else None
                print(f'{SCRIPTS[k]} cut to {size} of {len(whole)}: exit code {run.returncode}, {err[:200]!r}, {len(got)} bytes of output of {len(want[k])}, wrong from {at} on, {got.count(0)} zeros')
    print(f'{count} runs, {cut} of them cut short, {bad} wrong')
    sys.exit(bad > 0)


if __name__ == '__main__':
    main()
