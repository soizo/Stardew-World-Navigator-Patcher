#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_MODS_ROOT = Path(
    "/Users/soizoktantas/Library/Application Support/Steam/steamapps/common/Stardew Valley/Contents/MacOS/Mods"
)
DEFAULT_SVE_CP = DEFAULT_MODS_ROOT / "Stardew Valley Expanded" / "[CP] Stardew Valley Expanded"
DEFAULT_PACKAGE_ROOT = DEFAULT_MODS_ROOT / "[CP] World Navigator SVE DisplayName Bridge"
DEFAULT_STAGING_ROOT = PROJECT_ROOT / "locationDisplayNameCpBridge" / "[CP] World Navigator SVE DisplayName Bridge"
DEFAULT_PATCH_SOURCE = PROJECT_ROOT / "i18nPatchSource"

DISPLAY_TOKEN_RE = re.compile(r"^\{\{i18n:(DisplayName\.[^}]+)\}\}$")


def strip_jsonc(text: str) -> str:
    out: list[str] = []
    i = 0
    in_string = False
    escape = False
    while i < len(text):
        ch = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if in_string:
            out.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and nxt == "/":
            while i < len(text) and text[i] not in "\r\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < len(text) and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    cleaned = "".join(out)
    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
    return cleaned


def load_jsonc(path: Path) -> object:
    try:
        return json.loads(strip_jsonc(path.read_text(encoding="utf-8-sig")))
    except Exception as exc:
        raise RuntimeError(f"Failed to parse JSONC file: {path}\n{exc}") from exc


def collect_world_map_mappings(node: object) -> dict[str, str]:
    mappings: dict[str, str] = {}

    def collect_custom_ids(value: object) -> set[str]:
        found: set[str] = set()
        if isinstance(value, dict):
            for key, child in value.items():
                if key in {"Id", "LocationName"} and isinstance(child, str) and child.startswith("Custom_"):
                    found.add(child)
                else:
                    found.update(collect_custom_ids(child))
        elif isinstance(value, list):
            for item in value:
                found.update(collect_custom_ids(item))
        return found

    def visit(value: object) -> None:
        if isinstance(value, dict):
            scroll_text = value.get("ScrollText")
            if isinstance(scroll_text, str):
                match = DISPLAY_TOKEN_RE.match(scroll_text)
                if match:
                    display_key = match.group(1)
                    for location_id in collect_custom_ids(value):
                        mappings.setdefault(location_id, display_key)
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for item in value:
                visit(item)

    visit(node)
    return dict(sorted(mappings.items()))


def load_patch_source(patch_source: Path, locale: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    default_path = patch_source / "default.json"
    locale_path = patch_source / f"{locale}.json"
    for path in [default_path, locale_path]:
        if not path.exists():
            continue
        data = load_jsonc(path)
        if not isinstance(data, dict):
            raise RuntimeError(f"Expected object in {path}")
        for key, value in data.items():
            if key == "$schema":
                continue
            if isinstance(key, str) and key.startswith("Custom_") and isinstance(value, str) and value:
                mapping[key] = value
    return dict(sorted(mapping.items()))


def valid_location_keys(sve_cp: Path) -> set[str]:
    keys: set[str] = set()
    content_path = sve_cp / "content.json"
    content = load_jsonc(content_path)
    if isinstance(content, dict):
        for location in content.get("CustomLocations", []):
            if isinstance(location, dict):
                name = location.get("Name")
                if isinstance(name, str):
                    keys.add(name)
    locations_data_path = sve_cp / "code" / "Locations" / "LocationsData.json"
    if locations_data_path.exists():
        locations_data = load_jsonc(locations_data_path)
        if isinstance(locations_data, dict):
            for change in locations_data.get("Changes", []):
                if not isinstance(change, dict) or change.get("Target") != "Data/Locations":
                    continue
                entries = change.get("Entries")
                if isinstance(entries, dict):
                    keys.update(str(key) for key in entries)
    return keys


def collect_data_location_display_names(sve_cp: Path) -> dict[str, str]:
    locations_data_path = sve_cp / "code" / "Locations" / "LocationsData.json"
    if not locations_data_path.exists():
        return {}
    locations_data = load_jsonc(locations_data_path)
    mappings: dict[str, str] = {}
    if not isinstance(locations_data, dict):
        return mappings
    for change in locations_data.get("Changes", []):
        if not isinstance(change, dict) or change.get("Target") != "Data/Locations":
            continue
        entries = change.get("Entries")
        if not isinstance(entries, dict):
            continue
        for location_id, entry in entries.items():
            if not isinstance(location_id, str) or not location_id.startswith("Custom_") or not isinstance(entry, dict):
                continue
            display_name = entry.get("DisplayName")
            if isinstance(display_name, str) and display_name:
                mappings[location_id] = display_name
    return dict(sorted(mappings.items()))


def build_display_key_mapping(sve_cp: Path, patch_source: Path) -> tuple[dict[str, str], dict[str, str]]:
    world_map_path = sve_cp / "code" / "Locations" / "WorldMap.json"
    world_map = load_jsonc(world_map_path)
    mapping = collect_world_map_mappings(world_map)
    for location_id, display_name in collect_data_location_display_names(sve_cp).items():
        if display_name.startswith("{{i18n:") and display_name.endswith("}}"):
            mapping.setdefault(location_id, display_name.removeprefix("{{i18n:").removesuffix("}}"))
        else:
            mapping.setdefault(location_id, f"data.{location_id}")
    for location_id in load_patch_source(patch_source, "default"):
        mapping[location_id] = f"manual.{location_id}"

    valid_keys = valid_location_keys(sve_cp)
    filtered = {key: value for key, value in mapping.items() if key in valid_keys}
    skipped = {key: value for key, value in mapping.items() if key not in valid_keys}
    return dict(sorted(filtered.items())), dict(sorted(skipped.items()))


def load_cp_unique_id(sve_cp: Path) -> str:
    manifest_path = sve_cp / "manifest.json"
    data = load_jsonc(manifest_path)
    if not isinstance(data, dict) or not isinstance(data.get("UniqueID"), str):
        raise RuntimeError(f"Could not read UniqueID from {manifest_path}")
    return data["UniqueID"]


def make_manifest(sve_unique_id: str) -> dict[str, object]:
    return {
        "Name": "World Navigator SVE DisplayName Bridge",
        "Author": "soizo",
        "Version": "1.0.0",
        "Description": "Applies Stardew Valley Expanded world-map display names to GameLocation DisplayName fields for World Navigator and other mods.",
        "UniqueID": "soizo.WorldNavigatorSVEDisplayNameBridge",
        "MinimumApiVersion": "4.1.7",
        "ContentPackFor": {
            "UniqueID": "Pathoschild.ContentPatcher"
        },
        "Dependencies": [
            {
                "UniqueID": sve_unique_id,
                "IsRequired": True
            }
        ]
    }


def make_content(mapping: dict[str, str]) -> dict[str, object]:
    fields = {
        location_id: {
            "DisplayName": "{{i18n:" + display_key + "}}"
        }
        for location_id, display_key in mapping.items()
    }
    return {
        "Format": "2.0.0",
        "Changes": [
            {
                "Action": "EditData",
                "Target": "Data/Locations",
                "Fields": fields
            }
        ]
    }


def load_display_values(sve_cp: Path, locale: str, default_values: dict[str, str] | None = None) -> dict[str, str]:
    path = sve_cp / "i18n" / f"{locale}.json"
    values: dict[str, str] = dict(default_values or {})
    if not path.exists():
        return values
    data = load_jsonc(path)
    if not isinstance(data, dict):
        raise RuntimeError(f"Expected object in {path}")
    for key, value in data.items():
        if isinstance(key, str) and isinstance(value, str):
            values[key] = value
    return values


def resolve_display_name(value: str, locale_values: dict[str, str]) -> str | None:
    match = re.fullmatch(r"\{\{i18n:([^}]+)\}\}", value)
    if match:
        return locale_values.get(match.group(1))
    return value


def make_i18n(sve_cp: Path, patch_source: Path, mapping: dict[str, str], locale: str) -> dict[str, str]:
    default_values = load_display_values(sve_cp, "default")
    locale_values = load_display_values(sve_cp, locale, default_values)
    manual_values = load_patch_source(patch_source, locale)
    data_display_values = collect_data_location_display_names(sve_cp)
    output: dict[str, str] = {}
    missing: list[str] = []
    for display_key in sorted(set(mapping.values())):
        if display_key.startswith("manual.Custom_"):
            location_id = display_key.removeprefix("manual.")
            value = manual_values.get(location_id)
            if value:
                output[display_key] = value
            else:
                missing.append(display_key)
            continue
        if display_key.startswith("data.Custom_"):
            location_id = display_key.removeprefix("data.")
            source_value = data_display_values.get(location_id)
            value = resolve_display_name(source_value, locale_values) if source_value else None
            if value:
                output[display_key] = value
            else:
                missing.append(display_key)
            continue
        value = locale_values.get(display_key)
        if value:
            output[display_key] = value
        else:
            missing.append(display_key)
    if missing:
        print(f"Warning: {locale} is missing {len(missing)} display values: {', '.join(missing)}", file=sys.stderr)
    return output


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def remove_tree(path: Path) -> bool:
    if not path.exists():
        return False
    if not path.is_dir():
        raise RuntimeError(f"Refusing to remove non-directory path: {path}")
    manifest = path / "manifest.json"
    if not manifest.exists():
        raise RuntimeError(f"Refusing to remove directory without manifest.json: {path}")
    data = load_jsonc(manifest)
    if not isinstance(data, dict) or data.get("UniqueID") != "soizo.WorldNavigatorSVEDisplayNameBridge":
        raise RuntimeError(f"Refusing to remove directory with unexpected UniqueID: {path}")
    shutil.rmtree(path)
    return True


def install_package(target: Path, args: argparse.Namespace) -> int:
    if target.exists() and any(target.iterdir()):
        remove_tree(target)
    mapping, skipped = build_display_key_mapping(args.sve_cp, args.patch_source)
    sve_unique_id = load_cp_unique_id(args.sve_cp)
    write_json(target / "manifest.json", make_manifest(sve_unique_id))
    write_json(target / "content.json", make_content(mapping))
    for locale in args.locales:
        write_json(target / "i18n" / f"{locale}.json", make_i18n(args.sve_cp, args.patch_source, mapping, locale))
    print(f"Installed Content Patcher bridge at {target}")
    print(f"Generated {len(mapping)} Data/Locations DisplayName patches.")
    if skipped:
        print(f"Skipped {len(skipped)} mappings not present in SVE Data/Locations: {', '.join(skipped)}")
    return len(mapping)


def targets(args: argparse.Namespace) -> list[Path]:
    result: list[Path] = []
    if args.target in {"staging", "both"}:
        result.append(args.staging_root)
    if args.target in {"installed", "both"}:
        result.append(args.package_root)
    return result


def cmd_report(args: argparse.Namespace) -> int:
    mapping, skipped = build_display_key_mapping(args.sve_cp, args.patch_source)
    print(f"Would generate {len(mapping)} Data/Locations DisplayName patches:")
    for location_id, display_key in mapping.items():
        print(f"  Data/Locations/{location_id}/DisplayName = {{{{i18n:{display_key}}}}}")
    if skipped:
        print(f"Would skip {len(skipped)} mappings not present in SVE Data/Locations:")
        for location_id, display_key in skipped.items():
            print(f"  {location_id} -> {display_key}")
    return 0


def cmd_install(args: argparse.Namespace) -> int:
    for target in targets(args):
        install_package(target, args)
    print("Restart the game or reload Content Patcher assets for Data/Locations changes to apply.")
    return 0


def cmd_uninstall(args: argparse.Namespace) -> int:
    for target in targets(args):
        removed = remove_tree(target) if target.exists() else False
        print(("Removed" if removed else "No package at") + f" {target}")
    print("Restart the game or reload Content Patcher assets for Data/Locations changes to clear.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build or remove a World Navigator compatibility bridge that applies SVE DisplayName keys to Data/Locations."
    )
    parser.add_argument("command", choices=["report", "install", "uninstall"])
    parser.add_argument("--sve-cp", type=Path, default=DEFAULT_SVE_CP)
    parser.add_argument("--package-root", type=Path, default=DEFAULT_PACKAGE_ROOT)
    parser.add_argument("--staging-root", type=Path, default=DEFAULT_STAGING_ROOT)
    parser.add_argument("--patch-source", type=Path, default=DEFAULT_PATCH_SOURCE)
    parser.add_argument("--target", choices=["staging", "installed", "both"], default="staging")
    parser.add_argument("--locales", nargs="+", default=["default", "zh"])
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.command == "report":
            return cmd_report(args)
        if args.command == "install":
            return cmd_install(args)
        if args.command == "uninstall":
            return cmd_uninstall(args)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
