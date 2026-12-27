# libmpv for Anime DL

A small build of [libmpv](https://mpv.io) for Windows x64, made for [Anime DL](https://github.com/mikkerlo/anime-downloader). It plays what anime releases use and nothing else: no encoders, no network, no scripts, no plugins. The library is about 28 MB, where mpv's own build is 126 MB.

mpv's official Windows build is called `lgpl`, but it contains libzvbi's `packet-830.c`, which is under GPL version 2 only. This one is checked file by file.

## Licence

The library is under the **GNU Lesser General Public License, version 3**. mpv and FFmpeg are LGPL-2.1-or-later, and parts used for shaders are Apache-2.0, which can be combined only with version 3. Every release contains:

- the library and its C headers;
- the licence texts of all projects in it (`licences/`), and the licence found for every compiled file (`licences.json`);
- the complete source with the scripts that build it (`…-source.tar.xz`);
- the compiler it was built with.

**Releases are never deleted or changed.** The licence requires the source to stay available as long as the library is.

The scripts in this repository are under the MIT licence (`LICENSE`).

## Building

```bash
python3 scripts/fetch.py                    # the sources, at the commits in manifest.json
scripts/docker.sh bash scripts/build.sh     # out/libmpv-2.dll
scripts/docker.sh python3 scripts/licences.py
scripts/package.sh                          # dist/
```

- `manifest.json` pins every source by commit, and the compiler and the container by hash.
- `scripts/config.sh` lists what goes in, with a reason for each item. Everything else is off.
- `scripts/licences.py` reads the list of files from the compilers themselves, headers included, and fails on a GPL licence without an exception and on a file whose licence it can't tell. `licences/exceptions.json` holds the exceptions with their reasons. `licences/listings.json` says how many files each library has at least, so that a lost list fails too: after an update that really removes files, lower the number there.
- `tests/formats.txt` lists the formats. For each one, a generated file is played on Windows, and picture, sound and subtitles have to arrive.

## Releasing

1. Raise `version` in `manifest.json`: mpv's version and a build number, such as `0.42.0-2`.
2. Tag the commit `v<version>`. The workflow builds, checks, tests and publishes.
