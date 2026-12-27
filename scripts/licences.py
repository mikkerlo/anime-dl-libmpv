#!/usr/bin/env python3
"""The licence check: fails if any file the library was compiled from is under a
GPL licence without an exception, or under a licence nobody can name.

The list of files comes from the compilers (work/deps/*.txt, written by build.sh),
so it has every header in it and nothing that was only lying around. A file's
licence is its SPDX line or the text at its top. A file without either takes the
licence licences/projects.json declares for its folder, and that entry names the
project's own file it is taken from.

licences/listings.json says which library writes a listing and how many files it
has at least, so that a listing that got lost can't pass as a clean one.

Writes work/licences.json: the licences found, and the files behind each.
"""
import collections
import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOLCHAIN = "/opt/toolchain/"

# What a file's own text says. The first match wins, so the exceptions come
# before the GPL text they are attached to. A file that has both an LGPL and a
# GPL text is not decided here: see licence_of().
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

# The licences that may be in the library, by SPDX id. Every other one fails, so
# that a new one is looked at by a person before it is added here. Of the LGPL,
# only versions that can be combined with the Apache-2.0 parts, which need
# version 3: "only 2.1" can't.
SPDX_GOOD = {
    "MIT", "MIT-0", "MIT-Modern-Variant", "BSD-2-Clause", "BSD-3-Clause", "0BSD", "ISC", "Zlib", "HPND",
    "Apache-2.0", "BSL-1.0", "FTL", "IJG", "MPL-2.0", "ZPL-2.1", "Unicode-3.0", "Unicode-DFS-2016",
    "CC0-1.0", "Unlicense",
    "LGPL-2.0-or-later", "LGPL-2.0+", "LGPL-2.1-or-later", "LGPL-2.1+",
    "LGPL-3.0", "LGPL-3.0-only", "LGPL-3.0-or-later", "LGPL-3.0+",
}
# Names of our own, from TEXTS and licences/projects.json.
OWN_GOOD = {"Public-Domain", "GPL-with-Bison-exception", "GPL-with-GCC-exception", "BSD-3-Clause and others"}
# Exceptions that let GPL code be part of a library under another licence.
GPL_EXCEPTIONS = {"Bison-exception-2.2", "GCC-exception-3.1"}
# A header that offers the MPL as a choice, not one that only mentions it.
MPL_CHOICE = re.compile(r"MPL 1\.1 ?/ ?L?GPL|Mozilla Public License.{0,1500}Alternatively, the contents of this file", re.I | re.S)


def plain(text):
    """Comment signs and line breaks removed, so that a sentence reads as one."""
    text = re.sub(r"(?m)^\s*(//+|/\*+|;[;*\s]*|\*+/?|#+|%+|dnl|\.\. )", " ", text)
    return re.sub(r"\s+", " ", text)


class Unreadable(ValueError):
    """An SPDX expression that doesn't follow the grammar."""


def judge(expression):
    """(may it be in the library, the part that applies) for an SPDX expression.
    With `OR` the first choice that suits us applies; an `AND` needs every part.
    Operators are upper case, and `AND` binds tighter than `OR`."""
    tokens = re.findall(r"[()]|[^\s()]+", expression)

    def take(kind):
        if tokens and tokens[0] == kind:
            return tokens.pop(0)
        return None

    def either():
        choices = [every()]
        while take("OR"):
            choices.append(every())
        return next((c for c in choices if c[0]), (False, " OR ".join(name for _, name in choices)))

    def every():
        parts = [single()]
        while take("AND"):
            parts.append(single())
        return all(good for good, _ in parts), " AND ".join(name for _, name in parts)

    def single():
        if take("("):
            inside = either()
            if not take(")"):
                raise Unreadable(expression)
            return inside
        name = word()
        if not take("WITH"):
            return name in SPDX_GOOD, name
        exception = word()
        good = name in SPDX_GOOD if exception == "LLVM-exception" else name.startswith("GPL-") and exception in GPL_EXCEPTIONS
        return good, f"{name} WITH {exception}"

    def word():
        if not tokens or tokens[0] in ("(", ")", "AND", "OR", "WITH") or not re.fullmatch(r"[A-Za-z0-9.+:-]+", tokens[0]):
            raise Unreadable(expression)
        return tokens.pop(0)

    result = either()
    if tokens:
        raise Unreadable(expression)
    return result


def from_spdx(expression):
    """The licence an SPDX line names, or a name that is_bad() refuses."""
    try:
        good, name = judge(expression)
    except Unreadable:
        return f"unreadable SPDX line: {expression}"
    return name if good else f"SPDX, not allowed: {name}"


def is_bad(name):
    """True for a licence that may not be in the library: any that isn't named above."""
    name = re.sub(r"( \([^()]*\))+$", "", name)
    if name in OWN_GOOD:
        return False
    try:
        return not judge(name)[0]
    except Unreadable:
        return True


def licence_of(text):
    """The licence a file's own text names, or None."""
    head = text[:12000]
    lines = [match.group(1) for match in SPDX.finditer(head)]
    if lines:
        # More than one line: the file has parts under each of them.
        name = from_spdx(lines[0] if len(set(lines)) == 1 else " AND ".join(f"({line})" for line in lines))
        rest = from_text(head)
        return f"{name}, but its text says {rest}" if rest and "GPL" in rest and is_bad(rest) else name
    return from_text(head)


def from_text(head):
    """The licence that the words at the top of a file name, or None."""
    head = plain(head)
    names = [name for name, pattern in TEXTS if pattern.search(head)]
    if not names:
        return None
    if names[0].startswith(("GPL", "LGPL")) and "Mozilla Public License" in head:
        return "LGPL-2.1-or-later (chosen from MPL/GPL/LGPL)" if MPL_CHOICE.search(head) else "MPL and GPL"
    # Which of the two is the file's own can't be told from the words.
    if names[0].startswith("LGPL") and "GPL" in names:
        return "LGPL and GPL"
    return names[0]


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


def listed(library):
    """The files a library was compiled from, without those of the build machine."""
    listing = ROOT / "work/deps" / f"{library}.txt"
    if not listing.is_file():
        return
    for line in listing.read_text().splitlines():
        path = normalise(line, library)
        # /usr/ is for helper programs that run on the build machine and are thrown away.
        if path and not path.endswith((".o", ".obj", ".a")) and not path.startswith("/usr/"):
            yield path


def missing_files(found, sources, listings, copied):
    """What is wrong with the listings themselves: `found` is {library: its files},
    `copied` is {installed header: its source file}."""
    everything = set().union(*found.values())
    for name in sorted(set(sources) | set(found)):
        entry = listings.get(name)
        if entry is None:
            yield f"{name}: licences/listings.json doesn't say where its files are listed"
        elif "in" in entry:
            if not any(copied.get(path, path).startswith(f"src/{name}/") for path in found.get(entry["in"], ())):
                yield f"{name}: none of its files are in {entry['in']}'s listing"
        elif len(found.get(name, ())) < entry["atLeast"]:
            yield f"{name}: {len(found.get(name, ()))} files listed, and it has to be at least {entry['atLeast']}"
    if not everything:
        yield "no files listed at all"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def originals(paths):
    """{installed header: the source file it is a copy of}. The headers' own text
    is checked; this is for those without one, which need their project's folder."""
    wanted = {digest(ROOT / p): p for p in paths if (ROOT / p).is_file()}
    names = {pathlib.Path(p).name for p in paths}
    result = {}
    # src/ first: work/ is only for headers that a build generated.
    places = [f for folder in ("src", "work") for f in sorted((ROOT / folder).rglob("*"))] if wanted else []
    for source in places:
        if source.name in names and source.is_file() and not source.is_relative_to(ROOT / "work/prefix"):
            copy = digest(source)
            if copy in wanted:
                result.setdefault(copy, str(source.relative_to(ROOT)))
    return {p: result[digest(ROOT / p)] for p in paths if (ROOT / p).is_file() and digest(ROOT / p) in result}


def main():
    projects = json.loads((ROOT / "licences/projects.json").read_text())
    exceptions = json.loads((ROOT / "licences/exceptions.json").read_text())
    listings = json.loads((ROOT / "licences/listings.json").read_text())
    sources = [source["name"] for source in json.loads((ROOT / "manifest.json").read_text())["sources"]]
    for folder, entry in projects.items():
        source = ROOT / entry["from"] if not entry["from"].startswith("/") else pathlib.Path(entry["from"])
        if source.exists() and entry["says"] not in " ".join(source.read_text(errors="replace").split()):
            sys.exit(f"{entry['from']} no longer says {entry['says']!r}, so {folder} has no declared licence")
    by_library = {f.stem: set(listed(f.stem)) for f in (ROOT / "work/deps").glob("*.txt")}
    everything = sorted(set().union(*by_library.values()))
    copied = originals([p for p in everything if p.startswith("work/prefix/")])
    found, problems = collections.defaultdict(list), list(missing_files(by_library, sources, listings, copied))
    for path in everything:
        real = pathlib.Path(path) if path.startswith("/") else ROOT / path
        text = real.read_text(errors="replace") if real.is_file() else ""
        if not real.is_file() and not path.startswith(TOOLCHAIN):
            problems.append(f"{path}: listed by the compiler, but not there")
            continue
        name = licence_of(text)
        if name is None:
            entry = declared(copied.get(path, path), projects)
            name = entry["licence"] + " (declared)" if entry else None
        if name is None:
            problems.append(f"{path}: no licence found")
            continue
        if is_bad(name):
            reason = declared(path, exceptions)
            if not reason:
                problems.append(f"{path}: {name}")
                continue
            name = f"{name}, allowed: {reason['why']}"
        found[name].append(path)
    (ROOT / "work/licences.json").write_text(json.dumps(found, indent=1, sort_keys=True))
    for name, paths in sorted(found.items(), key=lambda e: -len(e[1])):
        print(f"{len(paths):6} {name}")
    print(f"{len(everything):6} files in total")
    if problems:
        print(f"\n{len(problems)} problem(s):")
        print("\n".join(problems))
        sys.exit(1)


if __name__ == "__main__":
    main()
