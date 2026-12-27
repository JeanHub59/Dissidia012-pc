import json
import struct
import sys
from pathlib import Path

sys.path.append("tools")
from package_archive import Archive
import character_text as ct

def decode_entry(raw):
    if raw is None:
        return None
    if isinstance(raw, str):
        return raw
    if len(raw) >= 2 and raw[-2:] == b"\x00\x00":
        raw = raw[:-2]
    out = []
    for i in range(0, len(raw), 2):
        unit = int.from_bytes(raw[i:i+2], "little")
        if unit == 0x000A:
            out.append("\n")
        elif unit < 0x0020 or (0xE000 <= unit <= 0xF8FF) or unit >= 0xFF00:
            out.append(f"<U+{unit:04X}>")
        else:
            out.append(chr(unit))
    return "".join(out)

def main():
    base_dir = Path("extracted_all")
    mess_dir = base_dir / "mess_pak"
    menu_dir = base_dir / "menu_pak"
    for d in (mess_dir, menu_dir):
        d.mkdir(parents=True, exist_ok=True)

    archive = Archive("dissidia012.iso")
    total_mess_strings = 0
    total_menu_strings = 0
    summary = []

    for hash_key, (sector, size) in sorted(archive.records.items()):
        if size < 16:
            continue
        offset = archive.package["extent_lba"] * 2048 + sector * 2048
        head = archive.iso.read(offset, 16)
        magic = head[:8]
        if magic not in (b"mess pak", b"menu pak"):
            continue

        data = archive.iso.read(offset, size)
        cnt = struct.unpack_from("<H", data, 10)[0]
        subtables = []
        file_strings = 0

        for sub_idx in range(cnt):
            sub_off, sub_sz = struct.unpack_from("<II", data, 16 + sub_idx * 8)
            if sub_sz < 4 or sub_off + sub_sz > len(data):
                continue
            sub_data = data[sub_off:sub_off + sub_sz]
            # Vérifie si le sous-fichier est une table de messages valide
            try:
                raw_strings = ct.read_table(sub_data)
            except Exception:
                continue

            entries = []
            for str_id, raw in enumerate(raw_strings):
                txt = decode_entry(raw)
                if txt is not None:
                    entries.append({"id": str_id, "en": txt, "fr": ""})
                    file_strings += 1
            if entries:
                subtables.append({
                    "sub_index": sub_idx,
                    "count": len(entries),
                    "entries": entries
                })

        if subtables:
            kind = "mess" if magic == b"mess pak" else "menu"
            target_dir = mess_dir if kind == "mess" else menu_dir
            fname = f"{kind}_{hash_key:08X}.json"
            (target_dir / fname).write_text(
                json.dumps({
                    "hash": f"0x{hash_key:08X}",
                    "type": kind,
                    "subtable_count": len(subtables),
                    "total_strings": file_strings,
                    "subtables": subtables
                }, indent=2, ensure_ascii=False),
                encoding="utf-8"
            )
            if kind == "mess":
                total_mess_strings += file_strings
            else:
                total_menu_strings += file_strings
            sample = subtables[0]["entries"][0]["en"][:45].replace("\n", " ")
            summary.append(f"{fname:22s} | sous-tables:{len(subtables):2d} | lignes:{file_strings:5d} | ex: {sample}")

    (base_dir / "_INDEX_MENUS.txt").write_text("\n".join(summary), encoding="utf-8")
    print(f"Extraction terminée !")
    print(f"  - mess_pak : {total_mess_strings} chaînes extraites")
    print(f"  - menu_pak : {total_menu_strings} chaînes extraites")
    print("\n--- Aperçu des fichiers ---")
    for line in summary[:30]:
        print(line)

if __name__ == "__main__":
    main()
