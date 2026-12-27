import json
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
    out_dir = Path("extracted_texts")
    out_dir.mkdir(exist_ok=True)
    archive = Archive("dissidia012.iso")
    summary = []
    errors = []
    idx = 0

    for hash_key, (sector, size) in sorted(archive.records.items()):
        if size < 4:
            continue
        offset = archive.package["extent_lba"] * 2048 + sector * 2048
        if archive.iso.read(offset, 4) != b"mlng":
            continue
        chunk = archive.iso.read(offset, size)
        try:
            num_langs = len(ct._tables(chunk))
            en_list = ct.read(chunk, 0) if num_langs > 0 else []
            fr_list = ct.read(chunk, 2) if num_langs > 2 else []
        except Exception as exc:
            errors.append(f"0x{hash_key:08X} (taille {size}): {exc}")
            continue

        entries = []
        max_len = max(len(en_list), len(fr_list))
        same_as_en = 0
        for i in range(max_len):
            en_txt = decode_entry(en_list[i]) if i < len(en_list) else None
            fr_txt = decode_entry(fr_list[i]) if i < len(fr_list) else None
            if en_txt and fr_txt == en_txt:
                same_as_en += 1
            entries.append({
                "id": i,
                "en": en_txt,
                "fr": fr_txt
            })

        filename = f"table_{idx:02d}_{hash_key:08X}.json"
        (out_dir / filename).write_text(
            json.dumps({
                "hash": f"0x{hash_key:08X}",
                "num_langs": num_langs,
                "count": max_len,
                "entries": entries
            }, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )
        sample = next((e["en"] for e in entries if e["en"]), "")[:45].replace("\n", " ")
        summary.append(f"{filename} | langs:{num_langs} | lignes:{max_len:4d} | EN=FR:{same_as_en:4d} | ex: {sample}")
        idx += 1

    (out_dir / "_INDEX.txt").write_text("\n".join(summary + ["--- ERREURS ---"] + errors), encoding="utf-8")
    print(f"Extraction terminée : {idx} fichiers JSON extraits, {len(errors)} ignorés.")
    for line in summary:
        print(line)
    if errors:
        print("\nFichiers spéciaux ignorés :", len(errors))
        for e in errors[:5]:
            print(" ", e)

if __name__ == "__main__":
    main()
