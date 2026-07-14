"""Repository-level checks for distributable bridge assets."""

from __future__ import annotations

import importlib.util
import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CP_PACKAGE = ROOT / "locationDisplayNameCpBridge" / "[CP] World Navigator SVE DisplayName Bridge"
I18N_TOKEN = re.compile(r"^\{\{i18n:([^}]+)\}\}$")


def load_module(filename: str):
    spec = importlib.util.spec_from_file_location(filename.removesuffix(".py"), ROOT / filename)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


WORLDNAV_BRIDGE = load_module("install_sve_worldnav_i18n_bridge.py")
DISPLAYNAME_BRIDGE = load_module("install_sve_location_displayname_cp_bridge.py")


class RepositoryAssetsTests(unittest.TestCase):
    def test_all_json_and_jsonc_assets_parse(self) -> None:
        for path in ROOT.rglob("*.json"):
            with self.subTest(path=path.relative_to(ROOT)):
                data = WORLDNAV_BRIDGE.load_jsonc(path)
                self.assertIsInstance(data, dict)

    def test_manual_translation_locales_have_matching_keys(self) -> None:
        default = DISPLAYNAME_BRIDGE.load_jsonc(ROOT / "i18nPatchSource" / "default.json")
        zh = DISPLAYNAME_BRIDGE.load_jsonc(ROOT / "i18nPatchSource" / "zh.json")
        self.assertIsInstance(default, dict)
        self.assertIsInstance(zh, dict)
        self.assertEqual(set(default), set(zh))

    def test_content_patcher_i18n_tokens_are_defined(self) -> None:
        content = json.loads((CP_PACKAGE / "content.json").read_text(encoding="utf-8"))
        fields = content["Changes"][0]["Fields"]
        for locale in ("default", "zh"):
            translations = json.loads((CP_PACKAGE / "i18n" / f"{locale}.json").read_text(encoding="utf-8"))
            for location_id, field in fields.items():
                token = field["DisplayName"]
                match = I18N_TOKEN.fullmatch(token)
                self.assertIsNotNone(match, f"{location_id} has invalid token: {token}")
                self.assertIn(match.group(1), translations, f"{locale}: missing {token}")

    def test_content_patcher_manifest_is_well_formed(self) -> None:
        manifest = json.loads((CP_PACKAGE / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["UniqueID"], "soizo.WorldNavigatorSVEDisplayNameBridge")
        self.assertEqual(manifest["ContentPackFor"]["UniqueID"], "Pathoschild.ContentPatcher")
        self.assertTrue(manifest["Dependencies"][0]["IsRequired"])


if __name__ == "__main__":
    unittest.main()
