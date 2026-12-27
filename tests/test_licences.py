"""python3 -m unittest discover tests"""
import contextlib
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location("licences", pathlib.Path(__file__).parent.parent / "scripts/licences.py")
licences = importlib.util.module_from_spec(spec)
spec.loader.exec_module(licences)

# The top of libzvbi's src/packet-830.c, the file that put GPL code into mpv's
# official "lgpl" build. This check exists because of it.
PACKET_830 = """/*
 *  libzvbi - Teletext packet decoder, packet 8/30
 *
 *  Copyright (C) 2003, 2004 Michael H. Schimek
 *
 *  This program is free software; you can redistribute it and/or modify
 *  it under the terms of the GNU General Public License version 2 as
 *  published by the Free Software Foundation.
 */"""

LGPL_ASM = """;******************************************************************************
;* This file is part of FFmpeg.
;*
;* FFmpeg is free software; you can redistribute it and/or
;* modify it under the terms of the GNU Lesser General Public
;* License as published by the Free Software Foundation; either
;* version 2.1 of the License, or (at your option) any later version.
"""

BISON = """/* This program is free software: you can redistribute it and/or modify
   it under the terms of the GNU General Public License as published by
   the Free Software Foundation, either version 3 of the License, or
   (at your option) any later version.  */

/* As a special exception, you may create a larger work that contains
   part or all of the Bison parser skeleton and distribute that work
   under terms of your choice.  */"""

TRIPLE = """/* ***** BEGIN LICENSE BLOCK *****
 * Version: MPL 1.1/GPL 2.0/LGPL 2.1
 * The contents of this file are subject to the Mozilla Public License Version
 * 1.1 (the "License"); you may not use this file except in compliance with
 * Alternatively, the contents of this file may be used under the terms of
 * either the GNU General Public License Version 2 or later (the "GPL") */"""


class LicenceOf(unittest.TestCase):
    def bad(self, text):
        return licences.is_bad(licences.licence_of(text) or "")

    def test_gpl_is_found(self):
        self.assertTrue(self.bad(PACKET_830))
        self.assertTrue(self.bad(PACKET_830.replace("version 2 as", "version 2 or any later version as")))
        self.assertTrue(self.bad("// SPDX-License-Identifier: GPL-3.0-or-later\n"))
        self.assertTrue(self.bad("/* licensed under the GPL v2 */"))

    def test_lgpl_is_not_gpl(self):
        self.assertEqual(licences.licence_of(LGPL_ASM), "LGPL-2.1-or-later")
        self.assertEqual(licences.licence_of(LGPL_ASM.replace(";*", "; *")), "LGPL-2.1-or-later")
        self.assertFalse(self.bad("// SPDX-License-Identifier: LGPL-2.1-or-later"))
        # An LGPL text without a version has to be looked at by a person.
        self.assertTrue(self.bad("/* under the GNU Lesser General Public License */"))

    def test_exceptions_and_choices(self):
        self.assertFalse(self.bad(BISON))
        self.assertFalse(self.bad(TRIPLE))
        self.assertEqual(licences.licence_of("// SPDX-License-Identifier: GPL-2.0-only OR MIT"), "MIT")
        self.assertTrue(self.bad("// SPDX-License-Identifier: GPL-2.0-only OR GPL-3.0-only"))

    def spdx_is_bad(self, expression):
        return self.bad(f"// SPDX-License-Identifier: {expression}\n")

    def test_spdx_lgpl_needs_a_version_that_fits(self):
        for name in ("LGPL-2.1-only", "LGPL-2.0-only", "LGPL-2.1", "LGPL"):
            self.assertTrue(self.spdx_is_bad(name), name)
        for name in ("LGPL-2.0-or-later", "LGPL-2.1-or-later", "LGPL-3.0-only", "LGPL-3.0-or-later"):
            self.assertFalse(self.spdx_is_bad(name), name)

    def test_spdx_exceptions_are_a_named_list(self):
        self.assertTrue(self.spdx_is_bad("GPL-2.0-only WITH Autoconf-exception-2.0"))
        self.assertTrue(self.spdx_is_bad("GPL-3.0-or-later WITH LLVM-exception"))
        for old in ("GPL-2.0-with-autoconf-exception", "GPL-3.0-with-autoconf-exception", "GPL-2.0-with-classpath-exception",
                    "GPL-2.0-with-font-exception", "GPL-with-GCC-exception"):
            self.assertTrue(self.spdx_is_bad(old), old)
        self.assertFalse(self.spdx_is_bad("GPL-3.0-or-later WITH Bison-exception-2.2"))
        self.assertFalse(self.spdx_is_bad("GPL-3.0-or-later WITH GCC-exception-3.1"))
        self.assertFalse(self.spdx_is_bad("Apache-2.0 WITH LLVM-exception"))

    def test_spdx_and_needs_every_part(self):
        self.assertTrue(self.spdx_is_bad("MIT AND GPL-2.0-or-later"))
        self.assertFalse(self.spdx_is_bad("MIT AND BSD-3-Clause"))
        self.assertFalse(self.spdx_is_bad("GPL-2.0-only OR (MIT AND ISC)"))
        self.assertTrue(self.spdx_is_bad("GPL-2.0-only AND (MIT OR BSD-3-Clause)"))
        self.assertTrue(self.spdx_is_bad("(MIT OR BSD-3-Clause) AND GPL-2.0-only"))
        self.assertTrue(self.spdx_is_bad("GPL-2.0-only AND MIT OR GPL-3.0-only AND ISC"))
        self.assertFalse(self.spdx_is_bad("MIT OR ISC AND GPL-2.0-only"))

    def test_spdx_that_does_not_parse_fails(self):
        for expression in ("MIT and GPL-2.0-only", "MIT or ISC", "MIT ISC", "(MIT", "MIT)", "MIT AND", "OR MIT",
                           "MIT (GPL-2.0-only)", "MIT WITH", "MIT License"):
            self.assertTrue(self.spdx_is_bad(expression), expression)

    def test_an_spdx_id_nobody_allowed_fails(self):
        for name in ("CDDL-1.0", "EPL-1.0", "SSPL-1.0", "CC-BY-NC-4.0", "LicenseRef-Proprietary", "Public-Domain",
                     "GPL-2.0-only OR CDDL-1.0"):
            self.assertTrue(self.spdx_is_bad(name), name)

    def test_mpl_1_alone_fails(self):
        self.assertTrue(self.spdx_is_bad("MPL-1.1"))
        self.assertEqual(licences.licence_of(TRIPLE), "LGPL-2.1-or-later (chosen from MPL/GPL/LGPL)")

    def test_an_spdx_line_does_not_hide_a_gpl_text(self):
        self.assertTrue(self.bad("// SPDX-License-Identifier: MIT\n" + PACKET_830))
        self.assertFalse(self.bad("// SPDX-License-Identifier: LGPL-2.1-or-later\n" + LGPL_ASM))

    def test_every_spdx_line_counts(self):
        self.assertTrue(self.bad("// SPDX-License-Identifier: MIT\n// SPDX-License-Identifier: GPL-2.0-only\n"))
        self.assertFalse(self.bad("// SPDX-License-Identifier: MIT\n// SPDX-License-Identifier: ISC\n"))

    def test_mentioning_the_mpl_is_not_a_choice(self):
        self.assertTrue(self.bad(PACKET_830 + "\n/* The tables come from a file under the Mozilla Public License. */"))

    def test_gpl_beside_lgpl_is_for_a_person(self):
        self.assertTrue(self.bad(LGPL_ASM + PACKET_830))
        self.assertTrue(self.bad(PACKET_830 + LGPL_ASM))

    def test_no_text_is_no_licence(self):
        self.assertIsNone(licences.licence_of("int x;\n"))


class Declared(unittest.TestCase):
    def test_the_nearest_folder_wins(self):
        projects = {"src/a": 1, "src/a/b": 2, "src/a/b/c.c": 3}
        self.assertEqual(licences.declared("src/a/x.c", projects), 1)
        self.assertEqual(licences.declared("src/a/b/x.c", projects), 2)
        self.assertEqual(licences.declared("src/a/b/c.c", projects), 3)
        self.assertIsNone(licences.declared("src/ab/x.c", projects))


class WholeCheck(unittest.TestCase):
    """main() on a small build: one library `a`, and `b` compiled into it."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name).resolve()
        self.write("manifest.json", json.dumps({"sources": [{"name": "a"}, {"name": "b"}]}))
        self.write("licences/projects.json", json.dumps(
            {"src/a": {"from": "src/a/COPYING", "licence": "MIT", "says": "MIT"}}))
        self.write("licences/exceptions.json", "{}")
        self.write("licences/listings.json", json.dumps({"a": {"atLeast": 3}, "b": {"in": "a"}}))
        self.write("src/a/COPYING", "MIT")
        self.write("src/a/a.c", "int a;")
        self.write("src/a/a.h", "extern int a;")
        self.write("src/b/b.c", LGPL_ASM)
        self.write("work/prefix/include/a.h", "extern int a;")
        self.listing = ["../../src/a/a.c", "../../src/b/b.c", "../prefix/include/a.h"]

    def write(self, path, text):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def check(self):
        self.write("work/deps/a.txt", "\n".join(self.listing))
        output = io.StringIO()
        with mock.patch.object(licences, "ROOT", self.root), contextlib.redirect_stdout(output):
            try:
                licences.main()
            except SystemExit as stop:
                self.assertEqual(stop.code, 1)
                return output.getvalue().split("problem(s):")[1]
        return ""

    def test_a_clean_build_passes(self):
        self.assertEqual(self.check(), "")

    def test_a_gpl_file_fails(self):
        self.write("src/a/packet-830.c", PACKET_830)
        self.listing.append("../../src/a/packet-830.c")
        self.assertIn("src/a/packet-830.c: GPL", self.check())

    def test_a_project_declared_under_another_licence_fails(self):
        self.write("licences/projects.json", json.dumps(
            {"src/a": {"from": "src/a/COPYING", "licence": "CDDL-1.0", "says": "MIT"}}))
        self.assertIn("src/a/a.c: CDDL-1.0", self.check())

    def test_an_empty_listing_fails(self):
        self.listing = []
        self.assertIn("a: 0 files listed", self.check())

    def test_a_missing_listing_fails(self):
        self.write("licences/listings.json", json.dumps({"a": {"atLeast": 3}, "b": {"atLeast": 1}}))
        self.assertIn("b: 0 files listed", self.check())

    def test_a_shrunk_listing_fails(self):
        self.listing.pop()
        self.assertIn("a: 2 files listed", self.check())

    def test_a_library_nobody_described_fails(self):
        self.write("manifest.json", json.dumps({"sources": [{"name": "a"}, {"name": "b"}, {"name": "c"}]}))
        self.assertIn("c: licences/listings.json", self.check())

    def test_a_library_missing_from_the_one_it_is_built_into_fails(self):
        self.listing[1] = "../../src/a/a.h"
        self.assertIn("b: none of its files", self.check())

    def test_a_library_of_installed_headers_only_is_found(self):
        self.write("src/b/include/b.h", LGPL_ASM + "b")
        self.write("work/prefix/include/b.h", LGPL_ASM + "b")
        self.listing[1] = "../prefix/include/b.h"
        self.assertEqual(self.check(), "")

    def test_a_gpl_header_in_the_prefix_fails(self):
        self.write("work/prefix/include/vulkan/x.h", PACKET_830)
        self.listing.append("../prefix/include/vulkan/x.h")
        self.assertIn("work/prefix/include/vulkan/x.h: GPL", self.check())

    def test_a_header_in_the_prefix_from_nowhere_fails(self):
        self.write("work/prefix/include/x.h", "int x;")
        self.listing.append("../prefix/include/x.h")
        self.assertIn("work/prefix/include/x.h: no licence found", self.check())


if __name__ == "__main__":
    unittest.main()
