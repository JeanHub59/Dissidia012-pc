import json
import re
import re
import struct
import sys
from pathlib import Path

sys.path.append("tools")
from package_archive import Archive
import character_text as ct

TAG_RE = re.compile(r"<U\+([0-9A-Fa-f]{4})>")


def encode_entry(text):
    if text is None:
        return None
    out = bytearray()
    pos = 0
    for match in TAG_RE.finditer(text):
        chunk = text[pos:match.start()]
        out += chunk.encode("utf-16-le")
        unit = int(match.group(1), 16)
        out += struct.pack("<H", unit)
        pos = match.end()
    out += text[pos:].encode("utf-16-le")
    out += b"\x00\x00"
    return bytes(out)


def patch_mlng_to_clean_fr(chunk_bytes):
    buf = bytearray(chunk_bytes)
    if buf[:4] != b"mlng" or len(buf) < 8:
        return bytes(buf)
    cnt = struct.unpack_from("<I", buf, 4)[0]
    if cnt <= 2 or 8 + cnt * 8 > len(buf):
        return bytes(buf)
    off2 = struct.unpack_from("<I", buf, 8 + 2 * 4)[0]
    sz2 = struct.unpack_from("<I", buf, 8 + (cnt + 2) * 4)[0]
    struct.pack_into("<I", buf, 8, off2)
    struct.pack_into("<I", buf, 8 + cnt * 4, sz2)
    return bytes(buf)


def patch_mlng_l0(chunk_bytes, patched_table_bytes):
    if chunk_bytes[:4] != b"mlng" or len(chunk_bytes) < 8:
        return chunk_bytes
    cnt = struct.unpack_from("<I", chunk_bytes, 4)[0]
    offsets = list(struct.unpack_from(f"<{cnt}I", chunk_bytes, 8))
    sizes = list(struct.unpack_from(f"<{cnt}I", chunk_bytes, 8 + cnt * 4))
    tables = [chunk_bytes[offsets[i]:offsets[i]+sizes[i]] for i in range(cnt)]
    tables[0] = patched_table_bytes
    head_sz = 8 + cnt * 8
    out = bytearray(head_sz)
    out[:8] = chunk_bytes[:8]
    for i, tbl in enumerate(tables):
        struct.pack_into("<I", out, 8 + i * 4, len(out))
        struct.pack_into("<I", out, 8 + (cnt + i) * 4, len(tbl))
        out += tbl
        pad = (-len(out)) & 3
        if pad:
            out += b"\x00" * pad
    return bytes(out)


def rebuild_arc(orig_arc, replaced_subs):
    cnt = struct.unpack_from("<I", orig_arc, 4)[0]
    entries = []
    for i in range(cnt):
        eoff = 16 + i * 16
        etype, name, soff, ssz = struct.unpack_from("<I4sII", orig_arc, eoff)
        sub_data = replaced_subs.get(i, orig_arc[soff:soff+ssz])
        entries.append([etype, name, soff, sub_data])
    first_off = min(e[2] for e in entries) if entries else 16
    out = bytearray(orig_arc[:first_off])
    for i, (etype, name, _, sub_data) in enumerate(entries):
        pad = (-len(out)) & 15
        if pad:
            out += b"\x00" * pad
        cur_off = len(out)
        struct.pack_into("<I4sII", out, 16 + i * 16, etype, name, cur_off, len(sub_data))
        out += sub_data
    return bytes(out)


def load_mapped_translations(mapping_file, batch_names):
    mapping_path = Path("batches") / mapping_file
    id_to_en = {}
    if mapping_path.exists():
        en_to_id = json.loads(mapping_path.read_text(encoding="utf-8"))
        id_to_en = {uid: en for en, uid in en_to_id.items()}
    trans = {}
    for bname in batch_names:
        p = Path("batches_done") / bname
        if not p.exists():
            continue
        raw = p.read_text(encoding="utf-8").strip()
        if raw.startswith("```"):
            raw = "\n".join(raw.splitlines()[1:-1]).strip()
        for item in json.loads(raw):
            en = item.get("en") or id_to_en.get(item.get("id", ""), "")
            fr = item.get("fr", "").strip()
            if en and fr:
                trans[en] = fr
    return trans


def rebuild_pak_from_meta(archive, meta):
    hash_key = int(meta["hash"], 16)
    sector, size = archive.records[hash_key]
    offset = archive.package["extent_lba"] * 2048 + sector * 2048
    orig_data = bytearray(archive.iso.read(offset, size))
    cnt = struct.unpack_from("<H", orig_data, 10)[0]
    sub_blocks = []
    for idx in range(cnt):
        sub_off, sub_sz = struct.unpack_from("<II", orig_data, 16 + idx * 8)
        sub_blocks.append(bytearray(orig_data[sub_off:sub_off + sub_sz]))

    changed = False
    for sub in meta["subtables"]:
        sub_idx = sub["sub_index"]
        raw_list = ct.read_table(sub_blocks[sub_idx])
        for entry in sub["entries"]:
            fr_txt = entry.get("fr")
            if fr_txt:
                raw_list[entry["id"]] = encode_entry(fr_txt)
                changed = True
        sub_blocks[sub_idx] = bytearray(write_table_sequential(raw_list))

    if not changed:
        return None

    header_size = (16 + cnt * 8 + 15) & ~15
    new_pak = bytearray(header_size)
    new_pak[:16] = orig_data[:16]
    for idx, block in enumerate(sub_blocks):
        cur_off = len(new_pak)
        struct.pack_into("<II", new_pak, 16 + idx * 8, cur_off, len(block))
        new_pak += block
        pad = (-len(new_pak)) & 15
        if pad:
            new_pak += b"\x00" * pad
    return hash_key, bytes(new_pak)


def write_table_sequential(raw_list):
    KEY = (0xED98, 0x90AB, 0x5E28, 0x8442, 0x32B1, 0x2DDA, 0xA657, 0xC8BF,
           0x0033, 0x579A, 0xF227, 0x4B4C, 0x36A7, 0x927D, 0x739D, 0x84CE)
    cnt = len(raw_list)
    start = 2 + cnt * 2
    offsets = [0] * cnt
    body = bytearray()
    for idx, item in enumerate(raw_list):
        if item is None:
            continue
        b = bytes(item)
        offsets[idx] = (start + len(body)) // 2
        masked = bytearray(len(b))
        for j in range(len(b) // 2):
            w = struct.unpack_from("<H", b, j * 2)[0]
            struct.pack_into("<H", masked, j * 2, w ^ KEY[(idx + j) & 15])
        body += struct.pack("<H", len(b)) + masked
    return struct.pack(f"<H{cnt}H", cnt, *offsets) + bytes(body)

def rebuild_mpk_from_meta(archive, meta, trans_dict):
    hash_key = int(meta["hash"], 16)
    sector, size = archive.records[hash_key]
    offset = archive.package["extent_lba"] * 2048 + sector * 2048
    orig_data = bytearray(archive.iso.read(offset, size))
    cnt = struct.unpack_from("<I", orig_data, 8)[0]

    entries_meta = []
    sub_blocks = []
    for idx in range(cnt):
        uid, sub_off, sub_sz, zero = struct.unpack_from("<IIII", orig_data, 16 + idx * 16)
        entries_meta.append((uid, zero))
        sub_blocks.append(bytearray(orig_data[sub_off:sub_off + sub_sz]))

    changed = False
    for sub in meta["subtables"]:
        sub_idx = sub["sub_index"]
        raw_list = ct.read_table(sub_blocks[sub_idx])
        for entry in sub["entries"]:
            fr_txt = entry.get("fr") or trans_dict.get(entry.get("en", ""))
            if fr_txt:
                raw_list[entry["id"]] = encode_entry(fr_txt)
                changed = True
        sub_blocks[sub_idx] = bytearray(ct.write_table(raw_list))

    if not changed:
        return None

    first_off = min(struct.unpack_from("<IIII", orig_data, 16 + i * 16)[1] for i in range(cnt))
    new_mpk = bytearray(orig_data[:first_off])
    for idx, block in enumerate(sub_blocks):
        uid, zero = entries_meta[idx]
        cur_off = len(new_mpk)
        struct.pack_into("<IIII", new_mpk, 16 + idx * 16, uid, cur_off, len(block), zero)
        new_mpk += block
        pad = (-len(new_mpk)) & 15
        if pad:
            new_mpk += b"\x00" * pad
    return hash_key, bytes(new_mpk)



def load_xor_key():
    elf = Path("build/port/game/EBOOT.ELF").read_bytes()
    e_phoff = struct.unpack_from("<I", elf, 28)[0]
    e_phentsize, e_phnum = struct.unpack_from("<HH", elf, 42)
    for i in range(e_phnum):
        p_type, p_offset, p_vaddr, _, p_filesz, _, _, _ = struct.unpack_from("<IIIIIIII", elf, e_phoff + i * e_phentsize)
        if p_type == 1 and p_vaddr <= 0x089D68AA < p_vaddr + p_filesz:
            return elf[p_offset + (0x089D68AA - p_vaddr) : p_offset + (0x089D68AA - p_vaddr) + 32]
    raise RuntimeError("Cle XOR 0x089D68AA introuvable dans EBOOT.ELF")

def encode_utf8_entry(text):
    out = bytearray()
    i = 0
    while i < len(text):
        if text[i:i+5] == "<TAG:":
            end = text.find(">", i)
            if end != -1:
                out += bytes.fromhex(text[i+5:end])
                i = end + 1
                continue
        if text[i:i+6] == "<BYTE:":
            end = text.find(">", i)
            if end != -1:
                out += bytes.fromhex(text[i+6:end])
                i = end + 1
                continue
        if text[i:i+3] == "<U+":
            end = text.find(">", i)
            if end != -1:
                cp = int(text[i+3:end], 16)
                if cp < 0x20:
                    out += struct.pack("<H", cp)
                else:
                    out += chr(cp).encode("utf-8", errors="surrogatepass")
                i = end + 1
                continue
        out += text[i].encode("utf-8")
        i += 1
    out += b"\x00\x00"
    if len(out) % 2 == 1:
        out += b"\x00"
    return bytes(out)

def build_utf8_table(orig_chunk, entries_fr, key_bytes):
    cnt = struct.unpack_from("<I", orig_chunk, 4)[0]
    header_sz = 8 + cnt * 2
    if header_sz % 2 == 1:
        header_sz += 1
    body = bytearray()
    offs = []
    for i in range(cnt):
        orig_off = struct.unpack_from("<H", orig_chunk, 8 + i * 2)[0] * 2
        if orig_off == 0 or orig_off + 2 > len(orig_chunk):
            offs.append(0)
            continue
        if i in entries_fr and entries_fr[i]:
            plain = encode_utf8_entry(entries_fr[i])
            byte_len = len(plain)
            enc = bytearray()
            for j in range(byte_len // 2):
                w = struct.unpack_from("<H", plain, j * 2)[0]
                k = struct.unpack_from("<H", key_bytes, ((i + j) & 15) * 2)[0]
                enc += struct.pack("<H", w ^ k)
            cur_off = (header_sz + len(body)) // 2
            offs.append(cur_off)
            body += struct.pack("<H", byte_len) + enc
        else:
            orig_len = struct.unpack_from("<H", orig_chunk, orig_off)[0]
            raw_slice = orig_chunk[orig_off : orig_off + 2 + orig_len]
            if len(raw_slice) % 2 == 1:
                raw_slice += b"\x00"
            cur_off = (header_sz + len(body)) // 2
            offs.append(cur_off)
            body += raw_slice
    out = bytearray(b"UTF8") + struct.pack("<I", cnt)
    for o in offs:
        out += struct.pack("<H", o)
    out += body
    while len(out) % 16 != 0:
        out += b"\x00"
    return bytes(out)


def load_mapped(mapping_file, batch_names):
    mp = Path("batches") / mapping_file
    en_to_id = json.loads(mp.read_text(encoding="utf-8-sig")) if mp.exists() else {}
    id_to_en = {uid: en for en, uid in en_to_id.items()}
    trans = {}
    for b in batch_names:
        bp = Path("batches_done") / b
        if not bp.exists():
            continue
        raw = bp.read_text(encoding="utf-8-sig").strip()
        if raw.startswith("```"):
            raw = "\n".join(raw.splitlines()[1:-1]).strip()
        for it in json.loads(raw):
            en = it.get("en") or id_to_en.get(it.get("id", ""), "")
            fr = it.get("fr", "").strip()
            if en and fr:
                trans[en] = fr
    return trans


GLOSSARY_RULES = [
    (re.compile(r"\bOrder's Sanctuary\b", re.I), "Sanctuaire de l'Ordre"),
    (re.compile(r"\bSanctuaries\b"), "Sanctuaires"),
    (re.compile(r"\bsanctuaries\b"), "sanctuaires"),
    (re.compile(r"\bSanctuary\b"), "Sanctuaire"),
    (re.compile(r"\bsanctuary\b"), "sanctuaire"),
    (re.compile(r"\bGateways\b"), "Portails"),
    (re.compile(r"\bgateways\b"), "portails"),
    (re.compile(r"\bGateway\b"), "Portail"),
    (re.compile(r"\bgateway\b"), "portail"),
    (re.compile(r"\bManikins\b"), "Simulacres"),
    (re.compile(r"\bmanikins\b"), "simulacres"),
    (re.compile(r"\bManikin\b"), "Simulacre"),
    (re.compile(r"\bmanikin\b"), "simulacre"),
    (re.compile(r"\bZidane\b"), "Djidane"),
    (re.compile(r"\bMoogles\b"), "Mogs"),
    (re.compile(r"\bmoogles\b"), "mogs"),
    (re.compile(r"\bMoogle\b"), "Mog"),
    (re.compile(r"\bmoogle\b"), "mog"),
    (re.compile(r"\bWorld of Darkness\b", re.I), "Monde des TÃ©nÃ¨bres"),
    (re.compile(r"\bLand of Discord\b", re.I), "Terre de la Discorde"),
    (re.compile(r"\bAssists\b"), "Soutiens"),
    (re.compile(r"\bAssist\b"), "Soutien"),
    (re.compile(r"\bOld Chaos Shrine\b", re.I), "Temple du Chaos"),
    (re.compile(r"\bLunar Subterrane\b", re.I), "Souterrain lunaire"),
    (re.compile(r"\bPlanet's Core\b", re.I), "CÅ“ur de la PlanÃ¨te"),
    (re.compile(r"\bCrystal World\b", re.I), "Monde de Cristal"),
    (re.compile(r"\bDream's End\b", re.I), "Bout du RÃªve"),
    (re.compile(r"\bEdge of Madness\b", re.I), "Confins de la Folie"),
    (re.compile(r"\bEmpyreal Paradox\b", re.I), "Paradoxe empyrÃ©en"),
    (re.compile(r"\bOrphan's Cradle\b", re.I), "Berceau d'Orphan"),
    (re.compile(r"\bPhantom Train\b", re.I), "Train FantÃ´me"),
    (re.compile(r"\bCrystal Tower\b", re.I), "Tour de Cristal"),
    (re.compile(r"\bKefka's Tower\b", re.I), "Tour de Kefka"),
    (re.compile(r"\bUltimecia's Castle\b", re.I), "ChÃ¢teau d'Ultimecia"),
    # Corrections des mots manquants / coquilles de la VF Square Enix
    (re.compile(r"\bconfond\s+pas\s+(lui|elle|eux|elles|moi|toi|nous|vous)\b", re.I), r"confonds pas avec \1"),
    (re.compile(r"\bconfonds\s+pas\s+(lui|elle|eux|elles|moi|toi|nous|vous)\b", re.I), r"confonds pas avec \1"),
    (re.compile(r"\bconfondre\s+(lui|elle|eux|elles|moi|toi)\b", re.I), r"confondre avec \1"),
    (re.compile(r"\btout\s+les\b"), "tous les"),
    (re.compile(r"\bTout\s+les\b"), "Tous les"),
    (re.compile(r"\btoute\s+les\b"), "toutes les"),
    (re.compile(r"\bToute\s+les\b"), "Toutes les"),
    (re.compile(r"\bun\s+espÃ¨ce\b"), "une espÃ¨ce"),
    (re.compile(r"\bUn\s+espÃ¨ce\b"), "Une espÃ¨ce"),
    (re.compile(r"  +"), " "),
]

def clean_fr_utf16_bytes(raw_bytes):
    # Decode UTF-16LE en preservant les codes < 0x20 et PUA E000..F8FF
    if len(raw_bytes) < 2:
        return raw_bytes
    has_nul = raw_bytes[-2:] == b"\x00\x00"
    body = raw_bytes[:-2] if has_nul else raw_bytes
    chars = []
    for i in range(0, len(body) - 1, 2):
        u = struct.unpack_from("<H", body, i)[0]
        if u == 0x000A:
            chars.append("\n")
        elif u < 0x0020 or (0xE000 <= u <= 0xF8FF) or u >= 0xFF00:
            chars.append(f"<U+{u:04X}>")
        else:
            chars.append(chr(u))
    s = "".join(chars)
    orig_s = s
    for pat, rep in GLOSSARY_RULES:
        s = pat.sub(rep, s)
    if s == orig_s:
        return raw_bytes
    # Re-encoder en UTF-16LE
    out = bytearray()
    i = 0
    while i < len(s):
        if s[i:i+3] == "<U+":
            end = s.find(">", i)
            if end != -1:
                out += struct.pack("<H", int(s[i+3:end], 16))
                i = end + 1
                continue
        if s[i] == "\n":
            out += b"\x0a\x00"
        else:
            out += s[i].encode("utf-16-le")
        i += 1
    if has_nul:
        out += b"\x00\x00"
    return bytes(out)

def encode_u16_tagged(s):
    out = bytearray()
    i = 0
    while i < len(s):
        if s[i:i+3] == "<U+":
            end = s.find(">", i)
            if end != -1:
                out += struct.pack("<H", int(s[i+3:end], 16))
                i = end + 1
                continue
        if s[i] == "\n":
            out += b"\x0a\x00"
        else:
            out += s[i].encode("utf-16-le")
        i += 1
    out += b"\x00\x00"
    return bytes(out)

def decode_u16_tagged(raw_bytes):
    if len(raw_bytes) < 2:
        return ""
    body = raw_bytes[:-2] if raw_bytes[-2:] == b"\x00\x00" else raw_bytes
    chars = []
    for i in range(0, len(body) - 1, 2):
        u = struct.unpack_from("<H", body, i)[0]
        if u == 0x000A:
            chars.append("\n")
        elif u < 0x0020 or (0xD800 <= u <= 0xF8FF) or u >= 0xFF00:
            chars.append(f"<U+{u:04X}>")
        else:
            chars.append(chr(u))
    return "".join(chars)

def patch_mlng_to_clean_fr(mlng_chunk, story_map=None):
    cnt = struct.unpack_from("<I", mlng_chunk, 4)[0]
    lang_idx = 2 if cnt > 2 else 0
    try:
        items = ct.read(mlng_chunk, lang_idx)
        en_items = ct.read(mlng_chunk, 0) if (story_map and cnt > 2) else None
    except Exception:
        return mlng_chunk
    cleaned = []
    changed = False
    for idx, it in enumerate(items):
        if isinstance(it, bytes):
            en_str = decode_u16_tagged(en_items[idx]) if (en_items and idx < len(en_items) and isinstance(en_items[idx], bytes)) else ""
            if story_map and en_str in story_map:
                c = encode_u16_tagged(story_map[en_str])
            else:
                c = clean_fr_utf16_bytes(it)
            if c != it:
                changed = True
            cleaned.append(c)
        else:
            cleaned.append(it)
    if not changed:
        return patch_mlng_to_clean_fr(mlng_chunk)
    tbl = ct.write_table(cleaned)
    head = 8 + cnt * 8
    out = bytearray(b"mlng") + struct.pack(f"<I{cnt}I{cnt}I", cnt, *([head] * cnt), *([len(tbl)] * cnt)) + tbl
    while len(out) % 16 != 0:
        out += b"\x00"
    return bytes(out)

def rebuild_mpk_generic(raw, replaced):
    mpk_cnt = struct.unpack_from("<I", raw, 8)[0]
    first_soff = min(struct.unpack_from("<I", raw, 16 + idx * 16 + 4)[0] for idx in range(mpk_cnt))
    new_mpk = bytearray(raw[:first_soff])
    cur = first_soff
    for idx in range(mpk_cnt):
        orig_flag, soff, ssz, orig_unk = struct.unpack_from("<IIII", raw, 16 + idx * 16)
        ch = replaced.get(idx, raw[soff:soff+ssz])
        struct.pack_into("<IIII", new_mpk, 16 + idx * 16, orig_flag, cur, len(ch), orig_unk)
        new_mpk += ch
        while len(new_mpk) % 16 != 0:
            new_mpk += b"\x00"
        cur = len(new_mpk)
    return bytes(new_mpk)

def build_xor_word_table(orig_raw, review_json_path):
    KEY = (0xED98, 0x90AB, 0x5E28, 0x8442, 0x32B1, 0x2DDA, 0xA657, 0xC8BF,
           0x0033, 0x579A, 0xF227, 0x4B4C, 0x36A7, 0x927D, 0x739D, 0x84CE)
    items = json.loads(Path(review_json_path).read_text(encoding='utf-8'))
    fr_map = {it['idx']: it['fr'] for it in items if it.get('fr')}
    cnt = struct.unpack_from('<H', orig_raw, 0)[0]
    header_sz = 2 + cnt * 2
    offs = []
    body = bytearray()
    for i in range(cnt):
        orig_off = struct.unpack_from('<H', orig_raw, 2 + i * 2)[0] * 2
        if orig_off == 0 or orig_off + 2 > len(orig_raw):
            offs.append(0)
            continue
        if i in fr_map:
            plain = encode_u16_tagged(fr_map[i])
            blen = len(plain)
            enc = bytearray()
            for j in range(blen // 2):
                w = struct.unpack_from('<H', plain, j * 2)[0]
                enc += struct.pack('<H', w ^ KEY[(i + j) & 15])
            offs.append((header_sz + len(body)) // 2)
            body += struct.pack('<H', blen) + enc
        else:
            orig_blen = struct.unpack_from('<H', orig_raw, orig_off)[0]
            raw_slice = orig_raw[orig_off : orig_off + 2 + orig_blen]
            offs.append((header_sz + len(body)) // 2)
            body += raw_slice
    out = bytearray(struct.pack('<H', cnt))
    for o in offs:
        out += struct.pack('<H', o)
    out += body
    while len(out) % 16 != 0:
        out += b'\x00'
    return bytes(out)

def main():
    mod_dir = Path("build/port/data/mods/traduction-fr")
    by_crc_dir = mod_dir / "package/by_crc"
    by_crc_dir.mkdir(parents=True, exist_ok=True)

    (mod_dir / "mod.json").write_text(
        json.dumps({
            "format": 1,
            "id": "traduction-fr",
            "name": "Traduction FranÃ§aise",
            "version": "1.0",
            "package": "package"
        }, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    archive = Archive("dissidia012.iso")

    mess_dir = Path("extracted_all/mess_pak")
    built_mess = 0
    for json_path in sorted(mess_dir.glob("mess_*.json")):
        meta = json.loads(json_path.read_text(encoding="utf-8"))
        res = rebuild_pak_from_meta(archive, meta)
        if res:
            h, pak_bytes = res
            (by_crc_dir / f"{h:08X}.bin").write_bytes(pak_bytes)
            built_mess += 1


    story_mlng_map = {}
    sml_path = Path("extracted_all/story_mlng_review.json")
    if sml_path.exists():
        for it in json.loads(sml_path.read_text(encoding="utf-8-sig")):
            if it.get("en") and it.get("fr"):
                story_mlng_map[it["en"]] = it["fr"]
    story_wm_map = {}
    swm_path = Path("extracted_all/story_wm_review.json")
    if swm_path.exists():
        for it in json.loads(swm_path.read_text(encoding="utf-8-sig")):
            if it.get("crc") and it.get("fr"):
                story_wm_map[(it["crc"], it["idx"])] = it["fr"]

    built_official = 0
    for h, (sec, sz) in sorted(archive.records.items()):
        crc_name = f"{h:08X}.bin"
        if (by_crc_dir / crc_name).exists():
            continue
        if sz < 16:
            continue
        raw = archive.iso.read(archive.package["extent_lba"] * 2048 + sec * 2048, sz)
        if b"mlng" not in raw:
            continue
        if raw[:4] == b"mlng":
            (by_crc_dir / crc_name).write_bytes(patch_mlng_to_clean_fr(raw, story_mlng_map))
            built_official += 1
        elif raw[:4] == b"ARC\x01":
            cnt = struct.unpack_from("<I", raw, 4)[0]
            replaced = {}
            for i in range(cnt):
                eoff = 16 + i * 16
                if eoff + 16 > len(raw):
                    break
                _, _, soff, ssz = struct.unpack_from("<I4sII", raw, eoff)
                if soff + ssz <= len(raw) and raw[soff:soff+4] == b"mlng":
                    replaced[i] = patch_mlng_to_clean_fr(raw[soff:soff+ssz], story_mlng_map)
            if replaced:
                (by_crc_dir / crc_name).write_bytes(rebuild_arc(raw, replaced))
                built_official += 1
        elif raw[:4] == b"MPK ":
            mpk_cnt = struct.unpack_from("<I", raw, 8)[0]
            replaced = {}
            for i in range(mpk_cnt):
                eoff = 16 + i * 16
                if eoff + 16 > len(raw):
                    break
                _, soff, ssz, _ = struct.unpack_from("<IIII", raw, eoff)
                if soff + ssz <= len(raw) and raw[soff:soff+4] == b"mlng":
                    replaced[i] = patch_mlng_to_clean_fr(raw[soff:soff+ssz], story_mlng_map)
            if replaced:
                (by_crc_dir / crc_name).write_bytes(rebuild_mpk_generic(raw, replaced))
                built_official += 1

    p2_trans = load_mapped_translations("_mapping_phase2.json", ["batch_063.json", "batch_064.json"])
    arc_en_dir = Path("extracted_all/arc_en")
    built_arc_en = 0
    if p2_trans and arc_en_dir.exists():
        for jpath in sorted(arc_en_dir.glob("arc_*.json")):
            meta = json.loads(jpath.read_text(encoding="utf-8"))
            h = int(meta["hash"], 16)
            sec, sz = archive.records[h]
            raw = archive.iso.read(archive.package["extent_lba"] * 2048 + sec * 2048, sz)
            replaced = {}
            for sub in meta["subtables"]:
                sidx = sub["sub_index"]
                _, _, soff, ssz = struct.unpack_from("<I4sII", raw, 16 + sidx * 16)
                mlng_chunk = raw[soff:soff+ssz]
                raw_list = ct.read(mlng_chunk, 0)
                changed = False
                for entry in sub["entries"]:
                    fr = p2_trans.get(entry["en"])
                    if fr:
                        raw_list[entry["id"]] = encode_entry(fr)
                        changed = True
                if changed:
                    new_tbl = ct.write_table(raw_list)
                    replaced[sidx] = patch_mlng_l0(mlng_chunk, new_tbl)
            if replaced:
                (by_crc_dir / f"{h:08X}.bin").write_bytes(rebuild_arc(raw, replaced))
                built_arc_en += 1

    p3_batches = [f"batch_{i:03d}.json" for i in range(65, 79)]
    p3_trans = load_mapped_translations("_mapping_phase3.json", p3_batches)
    mpk_en_dir = Path("extracted_all/mpk_en")
    built_mpk = 0
    if p3_trans and mpk_en_dir.exists():
        for jpath in sorted(mpk_en_dir.glob("mpk_*.json")):
            meta = json.loads(jpath.read_text(encoding="utf-8"))
            res = rebuild_mpk_from_meta(archive, meta, p3_trans)
            if res:
                h, pak_bytes = res
                (by_crc_dir / f"{h:08X}.bin").write_bytes(pak_bytes)
                built_mpk += 1

    utf8_map = load_mapped("_mapping_utf8.json", [f"batch_{i:03d}.json" for i in range(79, 89)])
    utf8_desc_path = Path("extracted_all/utf8_desc.json")
    if utf8_desc_path.exists() and utf8_map:
        xor_key = load_xor_key()
        udata = json.loads(utf8_desc_path.read_text(encoding="utf-8"))
        mpk_path = by_crc_dir / "B1E92C5E.bin"
        if mpk_path.exists():
            mpk_raw = mpk_path.read_bytes()
            mpk_cnt = struct.unpack_from("<I", mpk_raw, 8)[0]
            sub_chunks = []
            first_soff = min(struct.unpack_from("<I", mpk_raw, 16 + idx * 16 + 4)[0] for idx in range(mpk_cnt))
            for idx in range(mpk_cnt):
                _, soff, ssz, _ = struct.unpack_from("<IIII", mpk_raw, 16 + idx * 16)
                ch = mpk_raw[soff:soff+ssz]
                key_name = f"B1E92C5E_sub{idx}"
                if key_name in udata:
                    fr_by_id = {it["id"]: utf8_map[it["en"]] for it in udata[key_name] if it["en"] in utf8_map}
                    ch = build_utf8_table(ch, fr_by_id, xor_key)
                sub_chunks.append(ch)
            new_mpk = bytearray(mpk_raw[:first_soff])
            cur = first_soff
            for idx, ch in enumerate(sub_chunks):
                orig_flag, _, _, orig_unk = struct.unpack_from("<IIII", mpk_raw, 16 + idx * 16)
                struct.pack_into("<IIII", new_mpk, 16 + idx * 16, orig_flag, cur, len(ch), orig_unk)
                new_mpk += ch
                while len(new_mpk) % 16 != 0:
                    new_mpk += b"\x00"
                cur = len(new_mpk)
            mpk_path.write_bytes(bytes(new_mpk))
        arc_path = by_crc_dir / "096748CF.bin"
        if arc_path.exists() and "096748CF" in udata:
            arc_raw = arc_path.read_bytes()
            mpak_cnt = struct.unpack_from("<H", arc_raw, 10)[0]
            first_off = struct.unpack_from("<I", arc_raw, 16)[0]
            new_mpak = bytearray(arc_raw[:first_off])
            cur = first_off
            for idx in range(mpak_cnt):
                soff, ssz = struct.unpack_from("<II", arc_raw, 16 + idx * 8)
                ch = arc_raw[soff:soff+ssz]
                if ch[:4] == b"UTF8":
                    fr_by_id = {it["id"]: utf8_map[it["en"]] for it in udata["096748CF"] if it["en"] in utf8_map}
                    ch = build_utf8_table(ch, fr_by_id, xor_key)
                struct.pack_into("<II", new_mpak, 16 + idx * 8, cur, len(ch))
                new_mpak += ch
                while len(new_mpak) % 16 != 0:
                    new_mpak += b"\x00"
                cur = len(new_mpak)
            arc_path.write_bytes(bytes(new_mpak))
        print(f"  - utf8_desc: {len(utf8_map)} descriptions injectees")


    opt_path = Path('extracted_all/options_review.json')
    if opt_path.exists() and 0x8AA4F1DE in archive.records:
        sec, sz = archive.records[0x8AA4F1DE]
        orig_opt = archive.iso.read(archive.package['extent_lba'] * 2048 + sec * 2048, sz)
        (by_crc_dir / '8AA4F1DE.bin').write_bytes(build_xor_word_table(orig_opt, opt_path))
        print('  - options_table: 8AA4F1DE.bin injecte')
    # Tables nues (World Map dialogues par langue)
    built_raw_tables = 0
    for h, (sec, sz) in sorted(archive.records.items()):
        crc_name = f"{h:08X}.bin"
        if (by_crc_dir / crc_name).exists() or sz < 16 or sz > 300000:
            continue
        raw = archive.iso.read(archive.package["extent_lba"] * 2048 + sec * 2048, sz)
        if raw[:4] in (b"RIFF", b"ARC\x01", b"MIG.", b"OMG.", b"MPK ", b"menu", b"SSCF", b"DES4", b"mlng", b"VOLD", b"mess", b"SEQ ", b"\x89PNG", b"LRWD", b"TIM2"):
            continue
        try:
            items = ct.read_table(raw)
        except Exception:
            continue
        cleaned = []
        changed = False
        crc_hex = f"{h:08X}"
        for idx, it in enumerate(items):
            if isinstance(it, bytes):
                if (crc_hex, idx) in story_wm_map:
                    c = encode_u16_tagged(story_wm_map[(crc_hex, idx)])
                else:
                    c = clean_fr_utf16_bytes(it)
                if c != it:
                    changed = True
                cleaned.append(c)
            else:
                cleaned.append(it)
        if changed:
            tbl = ct.write_table(cleaned)
            while len(tbl) % 16 != 0:
                tbl += b"\x00"
            (by_crc_dir / crc_name).write_bytes(tbl)
            built_raw_tables += 1
    if built_raw_tables:
        print(f"  - world_map_tables: {built_raw_tables}")

    pause_extra_path = Path('extracted_all/pause_extra_fr.json')
    if pause_extra_path.exists():
        pe_map = json.loads(pause_extra_path.read_text(encoding='utf-8'))
        # 1) Patcher B1E92C5E.bin sub=1
        b1_path = by_crc_dir / 'B1E92C5E.bin'
        if b1_path.exists():
            b1_raw = b1_path.read_bytes()
            _, soff, ssz, _ = struct.unpack_from('<IIII', b1_raw, 16 + 1 * 16)
            sub1_items = ct.read_table(b1_raw[soff:soff+ssz])
            new_sub1 = []
            for it in sub1_items:
                if isinstance(it, bytes):
                    en_s = decode_u16_tagged(it)
                    new_sub1.append(encode_u16_tagged(pe_map[en_s]) if en_s in pe_map else it)
                else:
                    new_sub1.append(it)
            _, soff0, ssz0, _ = struct.unpack_from('<IIII', b1_raw, 16 + 0 * 16)
            sub0_items = ct.read_table(b1_raw[soff0:soff0+ssz0])
            new_sub0 = [encode_u16_tagged(pe_map[decode_u16_tagged(x)]) if (isinstance(x, bytes) and decode_u16_tagged(x) in pe_map) else x for x in sub0_items]
            b1_path.write_bytes(rebuild_mpk_generic(b1_raw, {0: write_table_sequential(new_sub0), 1: write_table_sequential(new_sub1)}))
        # Extraire les sous-tables traduites de 80005D29 (sub=1,2,4,6..11) pour ses 4 clones
        m8_subs = {}
        p8_bin = by_crc_dir / '80005D29.bin'
        if p8_bin.exists():
            r8 = p8_bin.read_bytes()
            for si in (0, 1, 2, 4, 6, 7, 8, 9, 10, 11):
                _, o8, s8, _ = struct.unpack_from('<IIII', r8, 16 + si * 16)
                m8_subs[si] = r8[o8:o8+s8]
        # 2) Patcher les tables mlng des menus pause (1A216977, 7C4AB0C6, 80005D29, AB48541C, AFD32F13, B53F4068, B811C3CE)
        for h_pause in (0x1A216977, 0x7C4AB0C6, 0x80005D29, 0xAB48541C, 0xAFD32F13, 0xB53F4068, 0xB6E31C13, 0xB811C3CE):
            if h_pause not in archive.records:
                continue
            cname = f'{h_pause:08X}.bin'
            p_file = by_crc_dir / cname
            if p_file.exists():
                craw = p_file.read_bytes()
            else:
                sec, sz = archive.records[h_pause]
                craw = archive.iso.read(archive.package['extent_lba'] * 2048 + sec * 2048, sz)
            if craw[:4] == b'MPK ':
                mcnt = struct.unpack_from('<I', craw, 8)[0]
                rep = {}
                for si in range(mcnt):
                    _, s_off, s_sz, _ = struct.unpack_from('<IIII', craw, 16 + si * 16)
                    ch = craw[s_off:s_off+s_sz]
                    if ch[:4] == b'mlng':
                        rep[si] = patch_mlng_to_clean_fr(ch, pe_map)
                    elif si in (0, 3, 8):
                        s3_items = ct.read_table(ch)
                        new_s3 = [encode_u16_tagged(pe_map[decode_u16_tagged(x)]) if (isinstance(x, bytes) and decode_u16_tagged(x) in pe_map) else x for x in s3_items]
                        rep[si] = write_table_sequential(new_s3)
                    elif h_pause in (0xAB48541C, 0xAFD32F13, 0xB53F4068, 0xB811C3CE) and si in m8_subs:
                        rep[si] = m8_subs[si]
                if rep:
                    p_file.write_bytes(rebuild_mpk_generic(craw, rep))
            elif craw[:4] == b'ARC\x01':
                acnt = struct.unpack_from('<I', craw, 4)[0]
                first_a = min(struct.unpack_from('<I', craw, 16 + ai * 16 + 8)[0] for ai in range(acnt))
                new_arc = bytearray(craw[:first_a])
                cur_a = first_a
                for ai in range(acnt):
                    k_a, tag_a, off_a, sz_a = struct.unpack_from('<I4sII', craw, 16 + ai * 16)
                    ch = craw[off_a:off_a+sz_a]
                    if ch[:4] == b'mlng':
                        ch = patch_mlng_to_clean_fr(ch, pe_map)
                    struct.pack_into('<I4sII', new_arc, 16 + ai * 16, k_a, tag_a, cur_a, len(ch))
                    new_arc += ch
                    while len(new_arc) % 16 != 0:
                        new_arc += b'\x00'
                    cur_a = len(new_arc)
                p_file.write_bytes(bytes(new_arc))
            else:
                try:
                    t_items = ct.read_table(craw)
                    new_t = [encode_u16_tagged(pe_map[decode_u16_tagged(x)]) if (isinstance(x, bytes) and decode_u16_tagged(x) in pe_map) else x for x in t_items]
                    tbl_out = write_table_sequential(new_t)
                    while len(tbl_out) % 16 != 0:
                        tbl_out += b'\x00'
                    p_file.write_bytes(tbl_out)
                except Exception:
                    pass
        print('  - pause_menus: menus de pause et confirmations FR injectes')
    print("Build complet termine !")
    print("  - mess_pak:", built_mess)
    print("  - official:", built_official)
    print("  - arc_en:", built_arc_en)
    print("  - mpk:", built_mpk)
    print("  - Total:", built_mess + built_official + built_arc_en + built_mpk)

if __name__ == "__main__":
    main()

