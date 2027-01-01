import codecs
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

import rv_maxplayers_gui as tool


class ConfigTests(unittest.TestCase):
    def test_repeated_sections(self):
        source = ("[Other]\r\nMaxPlayers=44\r\n[/Script/Engine.GameSession] ; host\r\n"
                  " MaxPlayers = 8 ; café\r\n;MaxPlayers=15\n[Else]\nMaxPlayers=2\n"
                  "[/script/engine.gamesession]\n  MAXPLAYERS=4 # keep this\nUnrelated=yes")
        expected = source.replace("= 8 ;", "= 17 ;").replace("  MAXPLAYERS=4 #", "  #")
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, LOCALAPPDATA=folder):
            game = Path(folder, "Ride/Saved/Config/Windows/Game.ini")
            game.parent.mkdir(parents=True)
            for bom, encoding in ((b"", "utf-8"), (codecs.BOM_UTF8, "utf-8"),
                                  (codecs.BOM_UTF16_LE, "utf-16-le"), (codecs.BOM_UTF16_BE, "utf-16-be")):
                with self.subTest(encoding=encoding, bom=bom):
                    original = bom + source.encode(encoding)
                    game.write_bytes(original)
                    game.chmod(stat.S_IREAD)
                    try:
                        _, changed, backup, _, locked = tool.apply_maxplayers(17)
                        self.assertTrue(changed and locked)
                        self.assertTrue(game.stat().st_file_attributes & stat.FILE_ATTRIBUTE_READONLY)
                        self.assertEqual(Path(backup).read_bytes(), original)
                        self.assertEqual(game.read_bytes(), bom + expected.encode(encoding))
                        self.assertFalse(tool.apply_maxplayers(17)[1])
                    finally:
                        game.chmod(stat.S_IWRITE)

    def test_same_section_duplicates(self):
        source = tool.SECTION_HEADER + "\r\nMaxPlayers=8\r\nmaxplayers=4\r\n#MaxPlayers=10\r\n"
        expected = tool.SECTION_HEADER + "\r\nMaxPlayers=17\r\n#MaxPlayers=10\r\n"
        self.assertEqual(tool.ensure_maxplayers(source, 17), (expected, True))
        _, entries = tool.scan_settings(source.splitlines(keepends=True))
        self.assertIsNone(tool.saved_count(entries))

    def test_missing_entries(self):
        for before, after in [
            ("", tool.SECTION_HEADER + "\r\nMaxPlayers=17\r\n"),
            (tool.SECTION_HEADER, tool.SECTION_HEADER + "\r\nMaxPlayers=17"),
            (tool.SECTION_HEADER + "\n[Other]\nx", tool.SECTION_HEADER + "\nMaxPlayers=17\n[Other]\nx"),
            ("[Other]\rMaxPlayers=4", "[Other]\rMaxPlayers=4\r" + tool.SECTION_HEADER + "\rMaxPlayers=17\r"),
        ]:
            with self.subTest(before=before):
                self.assertEqual(tool.ensure_maxplayers(before, 17), (after, True))

    def test_unreadable_config_preserved(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, LOCALAPPDATA=folder):
            game = Path(folder, "Ride/Saved/Config/Windows/Game.ini")
            game.parent.mkdir(parents=True)
            raw = codecs.BOM_UTF16_LE + b"\x41"
            game.write_bytes(raw)
            with self.assertRaises(UnicodeError):
                tool.apply_maxplayers(17)
            self.assertEqual(game.read_bytes(), raw)
            self.assertEqual(list(game.parent.iterdir()), [game])
