#!/usr/bin/env python3
"""Self-contained codec tests. Run: python3 -m unittest discover -s tests"""
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import codec  # noqa: E402


SLOT = {
    "playerData": {
        "version": "1.1.33339",
        "playTime": 450221.344,
        "profileID": 4,
        "visitedBellhart": True,
    },
    "sceneData": {"x": 1, "y": 2},
}
SHARED = {"pairs": [
    {"Key": "M2H_lastLanguage", "Value": "ZH"},
    {"Key": "GameLang", "Value": "199"},
    {"Key": "lastVersion", "Value": "1.0.0.0"},
    {"Key": "menuStyle", "Value": "2"},
]}


class CodecTests(unittest.TestCase):
    def test_roundtrip_slot_encrypted(self):
        obj = codec.decode_save(codec.encode_save(SLOT, codec.ENCRYPTED))
        self.assertEqual(obj, SLOT)

    def test_roundtrip_slot_plain(self):
        obj = codec.decode_save(codec.encode_save(SLOT, codec.PLAIN))
        self.assertEqual(obj, SLOT)

    def test_roundtrip_shared(self):
        obj = codec.decode_save(codec.encode_save(SHARED, codec.ENCRYPTED))
        self.assertEqual(obj, SHARED)

    def test_format_detection(self):
        self.assertTrue(codec.is_encrypted(codec.encode_save(SLOT, codec.ENCRYPTED)))
        self.assertEqual(codec.detect_format(codec.encode_save(SLOT, codec.PLAIN)), codec.PLAIN)
        self.assertEqual(codec.detect_format(codec.encode_save(SLOT, codec.ENCRYPTED)), codec.ENCRYPTED)

    def test_meta_helpers(self):
        self.assertEqual(codec.play_time(SLOT), 450221.344)
        self.assertEqual(codec.slot_id(SLOT), 4)
        self.assertEqual(codec.slot_version(SLOT), "1.1.33339")

    def test_adapt(self):
        out = codec.adapt(SLOT, slot=3, version="1.0.0.0")
        self.assertEqual(codec.slot_id(out), 3)
        self.assertEqual(codec.slot_version(out), "1.0.0.0")
        # original untouched
        self.assertEqual(codec.slot_id(SLOT), 4)

    def test_force_language(self):
        english = {"pairs": [
            {"Key": "GameLang", "Value": "44"},
            {"Key": "M2H_lastLanguage", "Value": "EN"},
            {"Key": "menuStyle", "Value": "0"},
        ]}
        out = codec.set_language(english)
        lang = codec.read_language(out)
        self.assertEqual(lang["GameLang"], "199")
        self.assertEqual(lang["M2H_lastLanguage"], "ZH")
        self.assertEqual(codec.pair_map(out)["menuStyle"]["Value"], "0")

    def test_cross_format_conversion(self):
        # PC encrypted -> Switch plain
        pc_bytes = codec.encode_save(SLOT, codec.ENCRYPTED)
        obj = codec.decode_save(pc_bytes)
        switch_bytes = codec.encode_save(codec.adapt(obj, slot=4, version="1.0.0.0"),
                                        codec.PLAIN)
        self.assertEqual(json.loads(switch_bytes.decode())["playerData"]["version"], "1.0.0.0")
        # Switch plain -> PC encrypted
        restored = codec.decode_save(codec.encode_save(
            codec.decode_save(switch_bytes), codec.ENCRYPTED))
        self.assertEqual(codec.play_time(restored), 450221.344)


if __name__ == "__main__":
    unittest.main()
