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

The archives and their checksums are on the [releases page](https://github.com/smrdotgg/bsed/releases). The Linux builds need no libraries, so they run on any distribution, Alpine included. There is no build for Intel Macs or Windows.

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
| Copy | `` '' `` | C | 14.2× | 11.4× | 22.5× |
| Copy short lines | `` '' `` | C | 104× | 92.6× | 117× |
| Word that isn't there | `` s/Chrome/Chromium/ `` | C | 10.7× | 12.5× | 22.1× |
| Word that isn't there | `` s/Chrome/Chromium/ `` | en_US | 12.5× | 13.5× | 19.6× |
| Pattern that isn't there | `` -E 's/(PUT\|PATCH) [^ ]+ HTTP/-/' `` | C | 12.3× | 11.5× | 23.6× |
| Word | `` s/Mozilla/Netscape/ `` | C | 16.0× | 14.2× | 16.8× |
| Word | `` s/Mozilla/Netscape/ `` | en_US | 12.1× | 14.4× | 19.5× |
| Letter, everywhere | `` s/e/E/g `` | C | 82.9× | 88.6× | 109× |
| Common word, everywhere | `` s/the/THE/g `` | en_US | 34.6× | 31.4× | 29.8× |
| Word in any case | `` s/the/a/Ig `` | C | 55.7× | 56.7× | 56.9× |
| One of several words | `` -E 's/(water\|light\|house)s?/[&]/g' `` | en_US | 20.9× | 21.6× | 19.4× |
| Numbers | `` -E 's/[0-9]+/N/g' `` | C | 45.4× | 70.3× | 51.7× |
| Numbers | `` -E 's/[0-9]+/N/g' `` | en_US | 153× | 208× | 65.8× |
| Spaces at the end | `` 's/[[:space:]]*$//' `` | C | 174× | 186× | 118× |
| Carriage returns | `` 's/\r$//' `` | C | 27.1× | 33.4× | 53.1× |
| Start of the line | `` 's/^/> /' `` | C | 10.6× | 9.4× | 12.3× |
| Second field | `` -E 's/\t[^\t]*/\t-/2' `` | C | 8.1× | 11.8× | 11.9× |
| First word | `` 's/[^ ]* //' `` | C | 7.8× | 9.4× | 12.7× |
| Quoted texts | `` 's/"[^"]*"/""/g' `` | C | 15.5× | 19.7× | 20.1× |
| Every word, capitalized | `` -E 's/\b[a-z]/\U&/g' `` | en_US | 389× | 459× | 379× |
| Groups, swapped | `` -E 's/^([^\t]*)\t([^\t]*)\t/\2\t\1\t/' `` | C | 34.9× | 47.4× | 57.6× |
| Groups, swapped | `` -E 's/^([^\t]*)\t([^\t]*)\t/\2\t\1\t/' `` | en_US | 54.3× | 75.7× | 53.3× |
| Fields of a log | `` -E 's/^([^ ]+) [^ ]+ [^ ]+ \[([^]]+)\] \"([A-Z]+) ([^ ]+).*… `` | C | 45.7× | 62.8× | 45.5× |
| Dates, reordered | `` -E 's/([0-9]{4})-([0-9]{2})-([0-9]{2})/\3.\2.\1/g' `` | C | 65.6× | 78.8× | 58.9× |
| Pairs of words, swapped | `` -E 's/([a-z]+) ([a-z]+)/\2 \1/g' `` | C | 141× | 210× | 182× |
| Double letters | `` 's/\(.\)\1/<\1>/g' `` | C | 53.7× | 79.8× | 59.2× |
| Repeated words | `` -E 's/\b([a-z]+) \1\b/\1/g' `` | C | 6.1× | 11.4× | 7.4× |
| Lines with a word | `` -n '/ 404 /p' `` | C | 11.9× | 12.4× | 13.7× |
| Lines with a pattern | `` -nE '/\" 5[0-9]{2} /p' `` | en_US | 15.6× | 15.5× | 23.1× |
| Lines without a word | `` '/ 200 /d' `` | C | 14.8× | 16.9× | 18.1× |
| Lines by number | `` -n 1000,2000p `` | C | 77.0× | 98.7× | 77.7× |
| First lines | `` 10q `` | C | 1.4× | 1.3× | 1.0× |
| Last line | `` -n '$p' `` | C | 87.3× | 85.1× | 60.9× |
| Every other line | `` -n 'p; n' `` | C | 8.3× | 12.8× | 23.5× |
| Between two patterns | `` -n /:10:00:/,/:10:05:/p `` | C | 9.3× | 9.6× | 19.3× |
| Count lines | `` -n '$=' `` | C | 38.7× | 48.2× | 57.6× |
| Transliterate | `` y/0123456789/9876543210/ `` | C | 7.8× | 11.5× | 18.8× |
| Redact a log | `` 4 commands `` | C | 14.2× | 16.9× | 10.9× |
| Clean up a table | `` '/^#/d; s/\t\./\tNA/g; s/\.$/NA/' `` | C | 29.7× | 30.0× | 30.3× |
| A line after each | `` 'a\; ---' `` | C | 8.3× | 7.9× | 18.9× |
| Remove repeated lines | `` '$!N; /^\(.*\)\n\1$/!P; D' `` | C | 62.8× | 136× | 161× |
| Double spacing | `` G `` | C | 8.0× | 9.0× | 16.7× |
| Lines in reverse order | `` '1!G; h; $!d' `` | C | 3.1× | 2.7× | 1.4× |
| Everything on one line | `` 4 commands `` | C | 5.0× | 4.6× | 6.8× |
| Continued lines | `` 6 commands `` | C | 4.5× | 7.2× | 10.7× |
| Paragraphs with a word | `` 7 commands `` | C | 5.4× | 9.0× | 9.9× |
| Many commands | `` 299 commands `` | C | 12.6× | 19.0× | 24.2× |
| Reverse each line | `` 4 commands `` | C | 9.5× | 15.6× | 16.6× |
| Add one to each number | `` 25 commands `` | C | 5.7× | 9.2× | 10.8× |
| Accents | `` 's/é/e/g' `` | en_US | 26.1× | 26.0× | 32.2× |
| Accents, transliterated | `` 'y/àâäéèêëîïôöùûüç/aaaeeeeiioouuuc/' `` | en_US | 187× | 163× | 92.0× |
| Any letter | `` 's/[[:alpha:]]\{8,\}/<&>/g' `` | en_US | 18.5× | 30.5× | 16.1× |
| From a pipe | `` cat log \| sed s/Mozilla/Netscape/ `` | C | 4.9× | 7.0× | 3.2× |
| Into a file | `` s/e/E/g `` | C | 16.4× | 14.0× | 14.9× |
| In place | `` -i 's/ 404 / 404 /' `` | C | 4.4× | 4.9× | 9.6× |
| 200 runs on three lines | `` s/a/b/ `` | en_US | 1.9× | 1.9× | 1.2× |
<!-- end of results -->

Half of the 56 tasks are at least 15 times faster on Linux, and 21 times on the Mac. That is with all cores, while GNU sed uses one. Added up over the cores, bsed still takes less time in every task, half of them at least 5 times less.

- "First lines" and "200 runs on three lines" mostly time how long a program takes to start.
- "Into a file" and "In place" write to memory on Linux, as the disks of these machines would hide the rest.
- The machines are GitHub's, which has several kinds: AMD EPYC and Intel Xeon for x64, Neoverse N2 and V3 for arm64, and 3 cores of an Apple M1. All programs do a task on the same one, but one task can't be compared with another.
- Times on the Mac vary a lot from one run to the next.
- GNU sed is 4.9 on Linux, as in Ubuntu 24.04, and 4.10 on the Mac.

### Other versions

How long other programs take, as a multiple of bsed's time, on 4 x64 cores. ✗ means that the output isn't what GNU sed prints, or that the program fails or takes more than a minute.

<!-- rivals: bench/report.py -->
| | `s/word/other/` | `s/e/E/g` | `s/[0-9]+/N/g` | Swap groups | `-n /word/p` | Redact a log | Join lines | Reverse lines | `-i` | Three lines, 200 runs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [Blood's own example](https://github.com/anomalyco/blood/tree/v0.0.19/apps/bsed) | 1.9× | 1.5× | 2.8× | 53.4× | 2.1× | 6.6× | 3.0× | 25.7× | 1.1× | 1.6× |
| [sedes](https://github.com/jasisz/sedes) | 4.4× | 28.1× | 17.0× | 2.5× | 8.9× | 3.6× | 1.6× | 1.6× | ✗ | 2.0× |
| [ripgsed](https://github.com/small-gear-lab/ripgsed) | 5.3× | 19.0× | 19.7× | 27.8× | 2.8× | 4.4× | 3.6× | 22.0× | 1.6× | 2.1× |
| [fast-sed](https://github.com/jagprog5/fast-sed) | 5.6× | 32.4× | 46.5× | 33.8× | 6.0× | 12.0× | 3.6× | 9.2× | 2.8× | 3.0× |
| [uutils sed 0.3](https://github.com/uutils/sed) | 9.2× | 69.5× | 72.1× | 7.0× | 4.1× | 7.7× | 2.7× | 3.8× | 2.6× | 3.3× |
| [red 1.0.2](https://github.com/uutils/red) | 79.7× | 132.1× | 563.7× | 168.5× | 51.4× | 509.6× | 141.4× | 108.1× | 13.4× | 2.0× |
| [sed-rs 3.0.0](https://github.com/quinnjr/sed-rs) | 12.3× | 59.1× | 67.3× | 7.2× | 6.7× | 6.8× | 4.0× | 4.1× | 3.4× | 2.2× |
| [GNU sed 4.10](https://www.gnu.org/software/sed/) | 17.6× | 83.3× | 44.7× | 39.1× | 12.5× | 14.0× | 5.1× | 10.7× | 4.7× | 1.5× |
| [Toybox 0.8.15](https://landley.net/toybox/) | 32.0× | 89.5× | 123.5× | 67.0× | 22.9× | 60.3× | 11.0× | ✗ | 15.7× | 1.5× |
| [Unix V7 sed](https://github.com/dspinellis/sed-research-v7) | 52.6× | 114.9× | ✗ | ✗ | 23.1× | ✗ | 7.3× | 1.7× | ✗ | 1.1× |
<!-- end of rivals -->

bsed is the fastest of all of these in all 56 tasks on x64, and in 55 on arm64, where Unix V7 sed prints the first lines in 4% less time. On the Mac it's 50. There, Blood's own example takes 20% less time in place and 8 to 15% less where a word isn't there, sedes 33% less from a pipe, and GNU sed 4.10 and Unix V7 sed 9 to 12% less where there is hardly anything to do.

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
