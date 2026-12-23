#!/usr/bin/env python3
"""Runs the command lines in cases.jsonl and compares what they do with what GNU sed 4.10 did.

usage: tests/cases.py BSED [--jobs N]
       tests/cases.py --record GNU_SED      writes down again what GNU sed does

Each line of the file has a locale, arguments, the input, the output, messages, the exit code, and
the files that came to be or changed.
"""
import concurrent.futures, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, 'cases.jsonl')
FILES = {'f3': '1\n2\n3\n', 'n10': ''.join(f'{i}\n' for i in range(1, 11)), 'nn': 'A\nB', 'nonl': 'a\nb', 'x1': '1\n2\n3\n', 'x2': '4\n5\n6\n', 'empty': ''}


def text(b):
    return b.decode('utf8', 'surrogateescape')


def run(sed, locale, args, given, extra=None):
    where = tempfile.mkdtemp(prefix='bsed-cases-')
    try:
        for name, d in FILES.items():
            with open(os.path.join(where, name), 'w') as f:
                f.write(d)
        env = {'PATH': os.environ['PATH'], 'LC_ALL': locale, **(extra or {})}
        raw = [os.fsencode(a) for a in args]
        r = subprocess.run([b'sed'] + raw, executable=sed, input=os.fsencode(given), capture_output=True, env=env, cwd=where, timeout=5)
        # Only what comes before the usage is about the mistake.
        err = r.stderr.split(b'Usage: sed')[0]
        files = {}
        for name in sorted(os.listdir(where)):
            with open(os.path.join(where, name), 'rb') as f:
                d = text(f.read())
            if FILES.get(name) != d:
                files[name] = d
        return [text(r.stdout), text(err), r.returncode, files]
    finally:
        shutil.rmtree(where)


def work(job):
    sed, (locale, args, given, extra, *_) = job
    try:
        return run(sed, locale, args, given, extra)
    except subprocess.TimeoutExpired:
        return ['', 'TIMEOUT', None, {}]


def main():
    args = sys.argv[1:]
    record = args[0] == '--record'
    sed = os.path.abspath(args[1 if record else 0])
    jobs = int(args[args.index('--jobs') + 1]) if '--jobs' in args else os.cpu_count()
    with open(FILE) as f:
        cases = [json.loads(line) for line in f]
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        seen = list(pool.map(work, [(sed, c) for c in cases]))
    if record:
        with open(FILE, 'w') as f:
            for c, s in zip(cases, seen):
                f.write(json.dumps(c[:4] + s, separators=(',', ':')) + '\n')
        return
    bad = 0
    for c, s in zip(cases, seen):
        if c[4:] != s:
            bad += 1
            if bad <= 20:
                print(f'LC_ALL={c[0]} sed {c[1]} {c[3] or ""} <<< {c[2]!r}\n  expected {c[4:]}\n  but got  {s}')
    print(f'{len(cases)} cases, {bad} differ')
    sys.exit(bad > 0)


if __name__ == '__main__':
    main()
