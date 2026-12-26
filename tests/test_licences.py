"""python3 -m unittest discover tests"""
import importlib.util
import pathlib
import unittest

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
        name = licences.licence_of(text)
        return name in licences.BAD or licences.is_gpl(name or "")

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

    def test_no_text_is_no_licence(self):
        self.assertIsNone(licences.licence_of("int x;\n"))


class Declared(unittest.TestCase):
    def test_the_nearest_folder_wins(self):
        projects = {"src/a": 1, "src/a/b": 2, "src/a/b/c.c": 3}
        self.assertEqual(licences.declared("src/a/x.c", projects), 1)
        self.assertEqual(licences.declared("src/a/b/x.c", projects), 2)
        self.assertEqual(licences.declared("src/a/b/c.c", projects), 3)
        self.assertIsNone(licences.declared("src/ab/x.c", projects))


if __name__ == "__main__":
    unittest.main()
