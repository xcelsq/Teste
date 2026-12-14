#!/usr/bin/env python3
import os, sys, json, re, xml.etree.ElementTree as ET
from pathlib import Path

def collect_android_strings(decoded_dir):
    """Collect strings from res/values*/strings.xml, arrays.xml, plurals.xml"""
    items = []
    res_dir = Path(decoded_dir) / "res"
    if not res_dir.exists():
        return items
    for xml_path in sorted(res_dir.rglob("*.xml")):
        # focus on values folders (default and localized)
        rel = xml_path.relative_to(decoded_dir).as_posix()
        if not re.search(r'res/values[^/]*/(strings|arrays|plurals)\.xml$', rel):
            continue
        try:
            tree = ET.parse(xml_path)
            root = tree.getroot()
        except Exception as e:
            items.append({"type": "xml_parse_error", "file": rel, "error": str(e)})
            continue
        for el in root.iter():
            if el.tag == "string":
                name = el.get("name", "")
                translatable = el.get("translatable", "true")
                # get inner text including nested tags
                text = inner_xml(el)
                items.append({
                    "type": "android_string",
                    "file": rel,
                    "name": name,
                    "translatable": translatable,
                    "value": text,
                })
            elif el.tag in ("string-array", "integer-array", "array"):
                name = el.get("name", "")
                translatable = el.get("translatable", "true")
                children = []
                for child in el:
                    if child.tag == "item":
                        children.append(inner_xml(child))
                items.append({
                    "type": "android_array",
                    "file": rel,
                    "name": name,
                    "translatable": translatable,
                    "items": children,
                })
            elif el.tag == "plurals":
                name = el.get("name", "")
                translatable = el.get("translatable", "true")
                children = {}
                for child in el:
                    if child.tag == "item":
                        children[child.get("quantity", "")] = inner_xml(child)
                items.append({
                    "type": "android_plurals",
                    "file": rel,
                    "name": name,
                    "translatable": translatable,
                    "items": children,
                })
    return items

def inner_xml(el):
    """Return the inner content of an element as text (preserving simple markup)."""
    if len(list(el)) == 0:
        return el.text if el.text is not None else ""
    # Reconstruct inner XML
    result = el.text or ""
    for child in el:
        result += ET.tostring(child, encoding='unicode')
    return result

def collect_asset_texts(decoded_dir):
    """Collect translatable-looking text files from assets/ and other locations."""
    items = []
    decoded = Path(decoded_dir)
    skip_exts = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.mp3', '.ogg', '.wav', '.mp4',
                 '.webm', '.ttf', '.otf', '.so', '.dex', '.arsc', '.bin', '.dat', '.pak',
                 '.zip', '.gz', '.bz2', '.xz', '.pdf', '.ico', '.9.png', '.keystore',
                 '.jks', '.p12', '.der', '.pem'}
    search_dirs = [decoded / "assets", decoded / "res" / "raw"]
    for sdir in search_dirs:
        if not sdir.exists():
            continue
        for p in sorted(sdir.rglob("*")):
            if not p.is_file():
                continue
            ext_lower = p.suffix.lower()
            if ext_lower in skip_exts:
                continue
            rel = p.relative_to(decoded_dir).as_posix()
            try:
                size = p.stat().st_size
            except Exception:
                continue
            # Try to read as text
            try:
                data = p.read_bytes()
            except Exception:
                continue
            # skip very large files
            if size > 8 * 1024 * 1024:
                items.append({"type": "asset_file", "file": rel, "size": size, "skipped": "too_large"})
                continue
            # detect binary
            sample = data[:4096]
            if b'\x00' in sample:
                items.append({"type": "asset_file", "file": rel, "size": size, "skipped": "binary"})
                continue
            try:
                text = data.decode('utf-8')
            except Exception:
                try:
                    text = data.decode('latin-1')
                except Exception:
                    items.append({"type": "asset_file", "file": rel, "size": size, "skipped": "decode_error"})
                    continue
            items.append({
                "type": "asset_text",
                "file": rel,
                "size": size,
                "ext": ext_lower,
                "line_count": text.count('\n') + 1,
                "preview": text[:800],
            })
    return items

def scan_all_files(decoded_dir):
    """Get a general inventory of all files."""
    decoded = Path(decoded_dir)
    inventory = []
    for p in sorted(decoded.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(decoded_dir).as_posix()
        try:
            size = p.stat().st_size
        except Exception:
            size = -1
        inventory.append({"file": rel, "size": size})
    return inventory

def main():
    decoded_dir = sys.argv[1]
    out_json = sys.argv[2]
    out_report = sys.argv[3]

    android_strings = collect_android_strings(decoded_dir)
    asset_texts = collect_asset_texts(decoded_dir)
    inventory = scan_all_files(decoded_dir)

    dump = {
        "android_strings": android_strings,
        "asset_texts": asset_texts,
        "inventory_count": len(inventory),
    }

    with open(out_json, 'w', encoding='utf-8') as f:
        json.dump(dump, f, ensure_ascii=False, indent=2)

    # Build report
    lines = []
    lines.append(f"INVENTORY TOTAL FILES: {len(inventory)}")
    lines.append("")

    # summarize by top-level dir
    by_dir = {}
    for it in inventory:
        top = it['file'].split('/')[0] if '/' in it['file'] else it['file']
        by_dir.setdefault(top, 0)
        by_dir[top] += 1
    lines.append("TOP-LEVEL COUNTS:")
    for k in sorted(by_dir):
        lines.append(f"  {k}: {by_dir[k]}")
    lines.append("")

    # android strings
    str_items = [x for x in android_strings if x['type'] == 'android_string']
    arr_items = [x for x in android_strings if x['type'] == 'android_array']
    plu_items = [x for x in android_strings if x['type'] == 'android_plurals']
    lines.append(f"ANDROID STRINGS: {len(str_items)}")
    lines.append(f"ANDROID ARRAYS: {len(arr_items)}")
    lines.append(f"ANDROID PLURALS: {len(plu_items)}")
    lines.append("")

    # show string files
    files_seen = sorted(set(x['file'] for x in android_strings if 'file' in x))
    lines.append("STRING FILES:")
    for fn in files_seen:
        count = len([x for x in android_strings if x.get('file') == fn])
        lines.append(f"  {fn} ({count} entries)")
    lines.append("")

    # translatable vs not
    translatable = [x for x in str_items if x.get('translatable', 'true') != 'false']
    non_translatable = [x for x in str_items if x.get('translatable', 'true') == 'false']
    lines.append(f"TRANSLATABLE STRINGS: {len(translatable)}")
    lines.append(f"NON-TRANSLATABLE STRINGS: {len(non_translatable)}")
    lines.append("")

    # sample strings
    lines.append("SAMPLE STRINGS (first 120):")
    for s in translatable[:120]:
        val = s.get('value', '')
        val = val.replace('\n', '\\n')[:160]
        lines.append(f"  [{s['file']}] {s['name']} = {val}")
    lines.append("")

    # asset texts
    text_assets = [x for x in asset_texts if x['type'] == 'asset_text']
    binary_assets = [x for x in asset_texts if x.get('skipped') == 'binary']
    other_assets = [x for x in asset_texts if x['type'] == 'asset_file' and x.get('skipped') != 'binary']
    lines.append(f"ASSET TEXT FILES: {len(text_assets)}")
    lines.append(f"ASSET BINARY FILES: {len(binary_assets)}")
    lines.append(f"ASSET OTHER SKIPPED: {len(other_assets)}")
    lines.append("")

    lines.append("ASSET TEXT FILES LIST (first 300):")
    for a in text_assets[:300]:
        lines.append(f"  {a['file']}  ({a['size']} bytes, {a.get('line_count',0)} lines)")
    lines.append("")

    if binary_assets:
        lines.append("BINARY ASSETS (first 120):")
        for a in binary_assets[:120]:
            lines.append(f"  {a['file']}  ({a['size']} bytes)")
        lines.append("")

    # full inventory for small repos
    lines.append("FULL INVENTORY (first 400):")
    for it in inventory[:400]:
        lines.append(f"  {it['size']:>10}  {it['file']}")
    if len(inventory) > 400:
        lines.append(f"  ... and {len(inventory) - 400} more")

    with open(out_report, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

    print(f"Wrote {out_json} and {out_report}")
    print(f"android_strings={len(android_strings)} asset_texts={len(text_assets)} inventory={len(inventory)}")

if __name__ == '__main__':
    main()
