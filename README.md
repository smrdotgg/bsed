# bsed

GNU `sed`, rewritten from scratch in [Blood](https://blood-lang.org). Same options, same scripts, same output, and typically 15 times faster on Linux.

## Install

On Linux (x64, arm64) and macOS 15 or later (Apple silicon):

```sh
curl -fsSL https://raw.githubusercontent.com/smrdotgg/bsed/main/install.sh | sh
```

This puts one file, `bsed`, in `~/.local/bin`. Run it again to update. Set `BSED_DIR` to put it elsewhere, or `BSED_VERSION` to get a certain version:

```sh
curl -fsSL https://raw.githubusercontent.com/smrdotgg/bsed/main/install.sh | sudo BSED_DIR=/usr/local/bin sh
```

The archives and their checksums are on the [releases page](https://github.com/smrdotgg/bsed/releases). The Linux builds need no libraries, so they run on any distribution, Alpine included. Where there is no `curl`, `wget -qO-` does instead of `curl -fsSL`. There is no build for Intel Macs or Windows.

Use it as you would `sed`:

```sh
bsed -i.bak -E 's/([a-z]+)_id/\1Id/g' *.ts
```

Or make it your `sed`, in scripts and Makefiles too. This works wherever that folder comes before `/usr/bin` in your `PATH`:

```sh
ln -s bsed ~/.local/bin/sed
```

To go back, remove that link. On a Mac, note that the `sed` that comes with it is Apple's: bsed takes GNU's options, as `gsed` from Homebrew does. The one that trips people up is `-i`, which has no separate argument here: `sed -i 's/a/b/' file`, not `sed -i '' 's/a/b/' file`.

## Benchmarks

Seconds for files of 10 to 150 MB on 4 x64 cores, against GNU sed 4.9. Shorter is better.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="bench/results/chart-dark.svg">
  <img alt="Bar chart of the seconds GNU sed and bsed take for eleven tasks, as in the table below." src="bench/results/chart-light.svg">
</picture>

How many times faster than GNU sed, on three machines:

<!-- results: bench/report.py -->
| | Script | Locale | linux-x64 | linux-arm64 | macos-arm64 |
|---|---|---|---:|---:|---:|
| Copy | `` '' `` | C | 15.1× | 11.7× | 28.9× |
| Copy short lines | `` '' `` | C | 116× | 84.8× | 127× |
| Word that isn't there | `` s/Chrome/Chromium/ `` | C | 13.3× | 12.7× | 22.5× |
| Word that isn't there | `` s/Chrome/Chromium/ `` | en_US | 12.3× | 12.7× | 25.7× |
| Pattern that isn't there | `` -E 's/(PUT\|PATCH) [^ ]+ HTTP/-/' `` | C | 11.5× | 11.4× | 14.0× |
| Word | `` s/Mozilla/Netscape/ `` | C | 14.0× | 15.5× | 15.9× |
| Word | `` s/Mozilla/Netscape/ `` | en_US | 15.7× | 14.8× | 15.5× |
| Letter, everywhere | `` s/e/E/g `` | C | 82.4× | 100× | 113× |
| Common word, everywhere | `` s/the/THE/g `` | en_US | 27.7× | 30.5× | 31.4× |
| Word in any case | `` s/the/a/Ig `` | C | 54.7× | 54.9× | 37.7× |
| One of several words | `` -E 's/(water\|light\|house)s?/[&]/g' `` | en_US | 20.2× | 23.5× | 22.6× |
| Numbers | `` -E 's/[0-9]+/N/g' `` | C | 49.5× | 68.0× | 56.7× |
| Numbers | `` -E 's/[0-9]+/N/g' `` | en_US | 149× | 209× | 95.6× |
| Spaces at the end | `` 's/[[:space:]]*$//' `` | C | 172× | 183× | 122× |
| Carriage returns | `` 's/\r$//' `` | C | 26.2× | 33.8× | 32.3× |
| Start of the line | `` 's/^/> /' `` | C | 10.3× | 11.1× | 16.3× |
| Second field | `` -E 's/\t[^\t]*/\t-/2' `` | C | 7.6× | 11.6× | 11.2× |
| First word | `` 's/[^ ]* //' `` | C | 8.0× | 9.2× | 11.8× |
| Quoted texts | `` 's/"[^"]*"/""/g' `` | C | 13.4× | 19.6× | 19.0× |
| Every word, capitalized | `` -E 's/\b[a-z]/\U&/g' `` | en_US | 349× | 431× | 243× |
| Groups, swapped | `` -E 's/^([^\t]*)\t([^\t]*)\t/\2\t\1\t/' `` | C | 37.0× | 56.8× | 50.4× |
| Groups, swapped | `` -E 's/^([^\t]*)\t([^\t]*)\t/\2\t\1\t/' `` | en_US | 60.9× | 84.0× | 51.2× |
| Fields of a log | `` -E 's/^([^ ]+) [^ ]+ [^ ]+ \[([^]]+)\] \"([A-Z]+) ([^ ]+).*… `` | C | 51.2× | 65.8× | 44.8× |
| Dates, reordered | `` -E 's/([0-9]{4})-([0-9]{2})-([0-9]{2})/\3.\2.\1/g' `` | C | 58.9× | 82.5× | 52.1× |
| Pairs of words, swapped | `` -E 's/([a-z]+) ([a-z]+)/\2 \1/g' `` | C | 137× | 209× | 151× |
| Double letters | `` 's/\(.\)\1/<\1>/g' `` | C | 58.2× | 86.6× | 75.1× |
| Repeated words | `` -E 's/\b([a-z]+) \1\b/\1/g' `` | C | 6.1× | 11.5× | 7.0× |
| Lines with a word | `` -n '/ 404 /p' `` | C | 12.0× | 12.4× | 14.8× |
| Lines with a pattern | `` -nE '/\" 5[0-9]{2} /p' `` | en_US | 13.4× | 15.3× | 19.7× |
| Lines without a word | `` '/ 200 /d' `` | C | 14.1× | 16.5× | 16.6× |
| Lines by number | `` -n 1000,2000p `` | C | 76.4× | 78.1× | 84.6× |
| First lines | `` 10q `` | C | 1.5× | 1.6× | 1.1× |
| Last line | `` -n '$p' `` | C | 83.0× | 83.5× | 74.2× |
| Every other line | `` -n 'p; n' `` | C | 8.0× | 13.2× | 18.7× |
| Between two patterns | `` -n /:10:00:/,/:10:05:/p `` | C | 8.5× | 9.6× | 13.2× |
| Count lines | `` -n '$=' `` | C | 27.9× | 40.3× | 35.7× |
| Transliterate | `` y/0123456789/9876543210/ `` | C | 12.7× | 12.2× | 14.8× |
| Redact a log | `` 4 commands `` | C | 13.7× | 17.8× | 11.6× |
| Clean up a table | `` '/^#/d; s/\t\./\tNA/g; s/\.$/NA/' `` | C | 28.1× | 30.2× | 27.2× |
| A line after each | `` 'a\; ---' `` | C | 7.5× | 7.7× | 15.8× |
| Remove repeated lines | `` '$!N; /^\(.*\)\n\1$/!P; D' `` | C | 54.2× | 116× | 116× |
| Double spacing | `` G `` | C | 9.6× | 9.0× | 11.5× |
| Lines in reverse order | `` '1!G; h; $!d' `` | C | 3.1× | 2.7× | 1.5× |
| Everything on one line | `` 4 commands `` | C | 3.9× | 4.8× | 8.4× |
| Continued lines | `` 6 commands `` | C | 4.5× | 7.0× | 9.8× |
| Paragraphs with a word | `` 7 commands `` | C | 5.6× | 8.6× | 8.6× |
| Many commands | `` 299 commands `` | C | 22.1× | 15.8× | 17.4× |
| Reverse each line | `` 4 commands `` | C | 8.6× | 16.6× | 18.0× |
| Add one to each number | `` 25 commands `` | C | 4.9× | 9.5× | 10.9× |
| Accents | `` 's/é/e/g' `` | en_US | 23.8× | 26.1× | 32.9× |
| Accents, transliterated | `` 'y/àâäéèêëîïôöùûüç/aaaeeeeiioouuuc/' `` | en_US | 194× | 182× | 63.9× |
| Any letter | `` 's/[[:alpha:]]\{8,\}/<&>/g' `` | en_US | 23.1× | 31.1× | 14.8× |
| From a pipe | `` cat log \| sed s/Mozilla/Netscape/ `` | C | 8.1× | 7.1× | 5.4× |
| Into a file | `` s/e/E/g `` | C | 17.2× | 25.9× | 21.6× |
| In place | `` -i 's/ 404 / 410 /' `` | C | 4.1× | 4.4× | 11.6× |
| 200 runs on three lines | `` s/a/b/ `` | en_US | 1.9× | 1.6× | 1.1× |
<!-- end of results -->

Half of the 56 tasks are at least 14 times faster on Linux, and 19 times on the Mac. That is with all cores, while GNU sed uses one. Added up over the cores, bsed still takes less time in every task, half of them at least 5 times less.

- "First lines" and "200 runs on three lines" mostly time how long a program takes to start.
- "Into a file" and "In place" write to memory on Linux, as the disks of these machines would hide the rest.
- The machines are GitHub's: two kinds of AMD EPYC for x64, a Neoverse N2 for arm64, and 3 cores of an Apple M1. All programs do a task on the same one.
- Times on the Mac vary a lot from one run to the next.
- GNU sed is 4.9 on Linux, as in Ubuntu 24.04, and 4.10 on the Mac.

### Other versions

How long other programs take, as a multiple of bsed's time, on 4 x64 cores. ✗ means that the output isn't what GNU sed prints, or that the program fails or takes more than a minute.

<!-- rivals: bench/report.py -->
| | `s/word/other/` | `s/e/E/g` | `s/[0-9]+/N/g` | Swap groups | `-n /word/p` | Redact a log | Join lines | Reverse lines | `-i` | Three lines, 200 runs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [Blood's own example](https://github.com/anomalyco/blood/tree/v0.0.19/apps/bsed) | 2.0× | 1.2× | 2.3× | 56.5× | 1.8× | 6.6× | 3.0× | 28.0× | 1.3× | 1.5× |
| [sedes](https://github.com/jasisz/sedes) | 4.2× | 27.8× | 18.3× | 3.0× | 8.0× | 3.5× | 1.6× | 1.7× | ✗ | 2.0× |
| [ripgsed](https://github.com/small-gear-lab/ripgsed) | 4.7× | 19.8× | 23.0× | 29.7× | 2.7× | 4.4× | 3.6× | 25.5× | 1.4× | 2.1× |
| [fast-sed](https://github.com/jagprog5/fast-sed) | 5.1× | 34.4× | 52.1× | 35.9× | 5.8× | 11.7× | 3.6× | 8.4× | 2.6× | 2.9× |
| [uutils sed 0.3](https://github.com/uutils/sed) | 8.2× | 74.3× | 80.1× | 7.9× | 4.5× | 8.3× | 2.6× | 4.0× | 2.4× | 3.2× |
| [red 1.0.2](https://github.com/uutils/red) | 71.3× | 144.5× | 591.3× | 199.3× | 51.0× | 576.3× | 142.2× | 112.5× | 12.6× | 2.0× |
| [sed-rs 3.0.0](https://github.com/quinnjr/sed-rs) | 11.5× | 64.9× | 70.1× | 8.5× | 6.9× | 7.1× | 4.0× | 4.3× | 3.1× | 2.1× |
| [GNU sed 4.10](https://www.gnu.org/software/sed/) | 15.4× | 87.6× | 53.6× | 40.9× | 12.9× | 14.8× | 5.1× | 9.8× | 4.4× | 1.4× |
| [Toybox 0.8.15](https://landley.net/toybox/) | 31.3× | 128.3× | 140.7× | 77.6× | 24.3× | 61.4× | 11.0× | ✗ | 14.6× | 1.5× |
| [Unix V7 sed](https://github.com/dspinellis/sed-research-v7) | 48.1× | 125.0× | ✗ | ✗ | 26.6× | ✗ | 7.3× | 1.6× | ✗ | 1.1× |
<!-- end of rivals -->

Of the 168 times above, bsed's is the best of all of these in 163. The other five are within 6%: writing into a file on x64 (even) and the Mac (2%), where Blood's own example is as fast, and on arm64 and the Mac tasks that are over as soon as they start, where Unix V7 sed is 2 to 6% faster. How close those are changes from one machine to the next. In [15 to 75 more runs of each](https://github.com/smrdotgg/bsed/actions/runs/51449330591) on four Macs and four x64 machines, bsed wrote into a file faster than Blood's own example on seven of the eight, and Unix V7 sed did the 200 runs on the Macs in 1 to 21% less time. Those have the example of Blood 0.0.20 and of its development version as well, which are about as fast as the one above.

To run them yourself, on your machine or on GitHub's:

```sh
bench/bench.py ./bsed         # ten minutes and 1 GB of disk
gh workflow run Benchmark     # in a fork
```

## Compatibility

All commands and options of GNU sed 4.10 are there: `-E`, `-i`, `-n`, `-s`, `-u`, `-z`, `--posix`, `--debug`, `--sandbox`, `--follow-symlinks`, and so on. The output is the same byte for byte, error messages and exit codes included. Regular expressions are bsed's own and act like those of the GNU C library, down to what groups hold after a loop.

Every push is tested on Linux x64, Linux arm64 and macOS:

- the tests of GNU sed 4.10, on Linux: 65 pass, and the 9 others don't apply or need more than GitHub's runners have
- 6,014 command lines, compared with what GNU sed did, on Linux
- tens of thousands of random scripts and inputs, compared with GNU sed on the same machine
- hundreds of random scripts on files large enough for several threads

What differs, all of it on purpose:

- `--version` says bsed, `compatible with GNU sed`, and messages are in English whatever the locale.
- In UTF-8, an empty match never splits a character. GNU sed turns `é` into broken bytes for `s/x*/-/g`.
- Ranges go by code point, so `[a-é]` works in every UTF-8 locale and `[a-z]` has no `é` in it. GNU sed refuses the first in `C.UTF-8`, and elsewhere goes by the locale's order.
- Back references to groups in loops, as in `\(a*\)*b\1`, find the longest match. GNU sed can miss it, print garbage or crash.
- `^` and `\b` count each time around a group. GNU sed takes both commas of `x,,` for `(\b,)+`, though there is no edge between them, and finds nothing in `xaxa` for `(x|^a)+`.
- What a pattern finds in a line never depends on the lines before. With GNU sed, `(x[^,]{1,3})\>` finds `x-x` in `x-x-`, but all of it if a line with `x b` came first.
- `\U` and `\L` leave bytes beyond ASCII alone in the C locale. GNU sed makes them all `\xFF`.
- When a script has a mistake, the files it would write to are left alone. GNU sed empties them first.
- On a Linux without the GNU C library's locales, such as Alpine, letters beyond ASCII are those of Unicode.

## How it works

- Most scripts never see a line. bsed works out what a script does to every line of a block at once, such as "replace this, then drop lines with that", and runs each step over the whole block. Only lines that need it, for `N`, `D`, `x` and the like, go through the script one by one, and even then on several cores.
- Text that a match has to contain is searched for 32 to 64 bytes at a time, so lines without it are skipped and copied as they are, or stay where they are.
- Many patterns can only match in one way, such as `"[^"]*"` or `([a-z]+) ([a-z]+)`. Those need no automaton: the ends of all runs of letters in 64 bytes are found at once.
- What's left goes through automata that are built as they're needed, a table lookup per byte, and find the groups on the way. Only back references need trying things out.
- One core starts, and the others join if the rest would take it more than a few milliseconds, as starting threads takes time too. They work on blocks of 128 KB, written in order. For ranges and for scripts that join or keep lines, each core guesses how its part starts, and what turns out wrong is done again.
- On Linux everything is in the program itself, so it starts faster than GNU sed does.
- Large files are looked at right where the system keeps them. If one was written to in the last two seconds, it's read instead, as it may still change.

## Build

Needs [Blood](https://blood-lang.org) 0.0.19 and Clang 16 or later. On Linux it also needs the static C library, which is `libc6-dev` on Debian and Ubuntu, and `glibc-static` on Fedora.

```sh
./build.sh
```

## Test

```sh
blood test                    # unit tests
tests/gnu.sh ./bsed           # the tests of GNU sed
tests/cases.py ./bsed         # what GNU sed did with 6,014 command lines
tests/fuzz.py --ours ./bsed   # random scripts, against the system's GNU sed
tests/cores.py ./bsed         # the same on large files
tests/loops.py ./bsed         # simple searches on texts with many near matches
```

## License

[MIT](LICENSE). The GNU tests are downloaded when needed and aren't part of this repository. The Linux builds contain the GNU C Library, which is under the LGPL; its license is in the archives.

Blood's own repository has a sed among its examples, also called bsed. This one is a different program and has none of its code, but parts of that one were read for ideas on speed.
