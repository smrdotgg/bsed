# bsed

GNU `sed`, rewritten from scratch in [Blood](https://blood-lang.org). Same options, same scripts, same output.

> Early days: it works, but there are no releases yet, and making it fast comes next.

## Build

Needs [Blood](https://blood-lang.org) 0.0.19 and Clang 16 or later.

```sh
blood build --release -o bsed
```

Use it as you would `sed`:

```sh
./bsed -i.bak -E 's/([a-z]+)_id/\1Id/g' *.ts
```

## Compatibility

All commands and options of GNU sed 4.9 are there: `-E`, `-i`, `-n`, `-s`, `-u`, `-z`, `--posix`, `--debug`, `--sandbox`, `--follow-symlinks`, and so on. The output is the same byte for byte, error messages and exit codes included. Regular expressions are bsed's own and act like those of the GNU C library, down to what groups hold after a loop.

Every push is tested on Linux x64 and arm64:

- the tests of GNU sed 4.9
- 3730 command lines, compared with what GNU sed did
- thousands of random scripts and inputs, compared with GNU sed on the same machine

What differs, all of it on purpose:

- `--version` says bsed, and messages are in English whatever the locale.
- In UTF-8, an empty match never splits a character. GNU sed 4.9 turns `é` into broken bytes for `s/x*/-/g`.
- Ranges like `[a-é]` go by code point. GNU sed refuses them in `C.UTF-8` and goes by the locale's order elsewhere.
- Back references to groups in loops, as in `\(a*\)*b\1`, find the longest match. GNU sed can miss it, print garbage or crash.
- When a script has a mistake, the files it would write to are left alone. GNU sed empties them first.

## Test

```sh
blood test                    # unit tests
tests/gnu.sh ./bsed           # the tests of GNU sed
tests/cases.py ./bsed         # what GNU sed did with 3730 command lines
tests/fuzz.py --ours ./bsed   # random scripts, against the system's GNU sed
```

## License

[MIT](LICENSE). The GNU tests are downloaded when needed and aren't part of this repository. Blood's own repository has a sed among its examples, also called bsed. This one is unrelated and was written without looking at its code.
