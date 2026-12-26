#!/usr/bin/env python3
"""The licence check: fails if any file the library was compiled from is under a
GPL licence without an exception, or under a licence nobody can name.

The list of files comes from the compilers (work/deps/*.txt, written by build.sh),
so it has every header in it and nothing that was only lying around. A file's
licence is its SPDX line or the text at its top. A file without either takes the
licence licences/projects.json declares for its folder, and that entry names the
project's own file it is taken from.

Writes work/licences.json: the licences found, and the files behind each.
"""
import collections
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOLCHAIN = "/opt/toolchain/"

# What a file's own text says. The first match wins, so the exceptions and the
# LGPL come before the GPL whose words they contain.
TEXTS = [
    ("GPL-with-Bison-exception", r"special exception.{0,400}(skeleton|Bison)"),
    ("GPL-with-GCC-exception", r"GCC Runtime Library Exception"),
    ("LGPL-3.0-or-later", r"Lesser General Public License.{0,300}version 3.{0,80}any later version"),
    ("LGPL-2.1-or-later", r"(Lesser|Library) General Public\s*License.{0,300}version 2(\.1)?.{0,120}any later version"),
    ("LGPL-2.1-or-later", r"\bLGPL ?v?2(\.1)?\+"),
    ("LGPL-unclear", r"(Lesser|Library) General Public License"),
    ("GPL", r"GNU General Public License"),
    ("GPL", r"\bGPL ?v?[23]"),
    ("Apache-2.0", r"Licensed under the Apache License,? Version 2\.0"),
    ("FTL", r"FreeType project license, *LICENSE\.TXT"),
    ("MPL-1.1", r"Mozilla Public License Version 1\.1"),
    ("BSD-3-Clause", r"Redistribution and use in source and binary forms.{0,1500}(Neither the name|names? of .{0,80} may not be used|may be used to endorse)"),
    ("BSD-2-Clause", r"Redistribution and use in source and binary forms"),
    ("ISC", r"Permission to use, copy, modify, and/?(or)? ?distribute this software"),
    ("MIT", r"Permission is hereby granted,? (free of charge|without written agreement)"),
    ("HPND", r"Permission to use, copy, modify,? (and|distribute).{0,200}(is hereby granted|for any purpose)"),
    ("Zlib", r"provided 'as-is', without any express or implied warranty"),
    ("Zlib", r"conditions of distribution and use, see copyright notice in zlib\.h"),
    ("Public-Domain", r"(placed in|is in|released (in)?to|in) the public domain|No copyright is claimed|has no copyright assigned"),
]
TEXTS = [(name, re.compile(pattern, re.I | re.S)) for name, pattern in TEXTS]
SPDX = re.compile(r"SPDX-License-Identifier:\s*(.+?)\s*(\*/|-->|$)", re.M)

BAD = {"GPL", "LGPL-unclear"}


def plain(text):
    """Comment signs and line breaks removed, so that a sentence reads as one."""
    text = re.sub(r"(?m)^\s*(//+|/\*+|;[;*\s]*|\*+/?|#+|%+|dnl|\.\. )", " ", text)
    return re.sub(r"\s+", " ", text)


def from_spdx(expression):
    """The licence of an SPDX line. With `OR` the one that suits us is taken."""
    choices = re.split(r"\s+OR\s+", expression.strip("() "))
    names = [c.strip("() ") for c in choices]
    good = [n for n in names if not is_gpl(n)]
    return (good or names)[0]


def is_gpl(name):
    return re.match(r"(A?GPL)\b", name) is not None and "exception" not in name.lower()


def licence_of(text):
    """The licence a file's own text names, or None."""
    head = text[:12000]
    found = SPDX.search(head)
    if found:
        return from_spdx(found.group(1))
    head = plain(head)
    for name, pattern in TEXTS:
        if pattern.search(head):
            # Several files offer a choice, MPL 1.1 / GPL 2 / LGPL 2.1 for one.
            if name.startswith(("GPL", "LGPL")) and re.search(r"Mozilla Public License|MPL 1\.1", head):
                return "MPL-1.1 (chosen from MPL/GPL/LGPL)"
            return name
    return None


def declared(path, projects):
    """The entry for the longest folder that contains `path`."""
    best = max((p for p in projects if path == p or path.startswith(p + "/")), key=len, default=None)
    return projects.get(best)


def normalise(line, library):
    """`line` relative to the root, or an absolute path into the toolchain."""
    path = line.strip().replace("/build/", f"{ROOT}/", 1) if line.startswith("/build/") else line.strip()
    if path.startswith(TOOLCHAIN):
        return path
    base = ROOT / "work" / library
    full = pathlib.Path(path if path.startswith("/") else base / path)
    try:
        return str(pathlib.Path(*full.resolve().parts).relative_to(ROOT))
    except ValueError:
        return path


def files():
    for listing in sorted((ROOT / "work/deps").glob("*.txt")):
        library = listing.stem
        for line in listing.read_text().splitlines():
            path = normalise(line, library)
            if path.endswith((".o", ".obj", ".a")) or not path:
                continue
            # Helper programs that run on the build machine and are thrown away.
            if path.startswith("/usr/"):
                continue
            # Installed headers are copies of files listed under their own library.
            if path.startswith("work/prefix/"):
                continue
            yield path


def main():
    projects = json.loads((ROOT / "licences/projects.json").read_text())
    exceptions = json.loads((ROOT / "licences/exceptions.json").read_text())
    for folder, entry in projects.items():
        source = ROOT / entry["from"] if not entry["from"].startswith("/") else pathlib.Path(entry["from"])
        if source.exists() and entry["says"] not in " ".join(source.read_text(errors="replace").split()):
            sys.exit(f"{entry['from']} no longer says {entry['says']!r}, so {folder} has no declared licence")
    found, problems, used = collections.defaultdict(list), [], set()
    for path in sorted(set(files())):
        real = pathlib.Path(path) if path.startswith("/") else ROOT / path
        text = real.read_text(errors="replace") if real.is_file() else ""
        if not real.is_file() and not path.startswith(TOOLCHAIN):
            problems.append(f"{path}: listed by the compiler, but not there")
            continue
        name = licence_of(text)
        if name is None:
            entry = declared(path, projects)
            name = entry["licence"] + " (declared)" if entry else None
        if name is None:
            problems.append(f"{path}: no licence found")
            continue
        if is_gpl(name) or name in BAD:
            reason = declared(path, exceptions)
            if not reason:
                problems.append(f"{path}: {name}")
                continue
            used.add(path)
            name = f"{name}, allowed: {reason['why']}"
        found[name].append(path)
    (ROOT / "work/licences.json").write_text(json.dumps(found, indent=1, sort_keys=True))
    for name, paths in sorted(found.items(), key=lambda e: -len(e[1])):
        print(f"{len(paths):6} {name}")
    if problems:
        print(f"\n{len(problems)} problem(s):")
        print("\n".join(problems))
        sys.exit(1)


if __name__ == "__main__":
    main()
