import hashlib, json, struct, sys, zlib
from pathlib import Path
sys.path.append("tools")
from package_archive import Archive

def read_png_rgba(path):
    data = Path(path).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    w = h = bit_depth = color_type = 0
    idat = bytearray()
    plte = None
    trns = None
    while pos < len(data):
        ln, tag = struct.unpack(">I4s", data[pos:pos+8])
        chunk = data[pos+8:pos+8+ln]
        pos += 12 + ln
        if tag == b"IHDR":
            w, h, bit_depth, color_type, _, _, _ = struct.unpack(">IIBBBBB", chunk)
        elif tag == b"PLTE":
            plte = chunk
        elif tag == b"tRNS":
            trns = chunk
        elif tag == b"IDAT":
            idat += chunk
        elif tag == b"IEND":
            break
    raw = zlib.decompress(bytes(idat))
    bpp = {6: 4, 2: 3, 4: 2, 0: 1, 3: 1}[color_type]
    stride = w * bpp
    recon = bytearray(h * stride)
    in_pos = 0
    for y in range(h):
        ftype = raw[in_pos]
        in_pos += 1
        row = bytearray(raw[in_pos:in_pos+stride])
        in_pos += stride
        prev = recon[(y-1)*stride:y*stride] if y > 0 else bytes(stride)
        if ftype == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                row[i] = (row[i] + pr) & 0xFF
        recon[y*stride:(y+1)*stride] = row

    rgba = bytearray(w * h * 4)
    if color_type == 6:
        rgba[:] = recon
    elif color_type == 2:
        for i in range(w * h):
            rgba[i*4:i*4+3] = recon[i*3:i*3+3]
            rgba[i*4+3] = 255
    elif color_type == 3 and plte:
        for i in range(w * h):
            idx = recon[i]
            rgba[i*4:i*4+3] = plte[idx*3:idx*3+3]
            rgba[i*4+3] = trns[idx] if (trns and idx < len(trns)) else 255
    elif color_type == 4:
        for i in range(w * h):
            g, a = recon[i*2], recon[i*2+1]
            rgba[i*4:i*4+4] = bytes((g, g, g, a))
    elif color_type == 0:
        for i in range(w * h):
            g = recon[i]
            rgba[i*4:i*4+4] = bytes((g, g, g, 255))
    return w, h, bytes(rgba)

def decode_palette(pfmt, pdata, count):
    cols = []
    if pfmt == 3:
        for i in range(count):
            cols.append(tuple(pdata[i*4:(i+1)*4]))
    elif pfmt == 2:
        for i in range(count):
            v = struct.unpack_from("<H", pdata, i*2)[0]
            cols.append(((v & 0xF)*17, ((v>>4)&0xF)*17, ((v>>8)&0xF)*17, ((v>>12)&0xF)*17))
    elif pfmt == 1:
        for i in range(count):
            v = struct.unpack_from("<H", pdata, i*2)[0]
            cols.append((((v&0x1F)*255)//31, (((v>>5)&0x1F)*255)//31, (((v>>10)&0x1F)*255)//31, 255 if (v>>15) else 0))
    elif pfmt == 0:
        for i in range(count):
            v = struct.unpack_from("<H", pdata, i*2)[0]
            cols.append((((v&0x1F)*255)//31, (((v>>5)&0x3F)*255)//63, (((v>>11)&0x1F)*255)//31, 255))
    return cols

def encode_palette(pfmt, cols):
    out = bytearray()
    for r, g, b, a in cols:
        if pfmt == 3:
            out += bytes((r, g, b, a))
        elif pfmt == 2:
            v = ((r//17)&0xF) | (((g//17)&0xF)<<4) | (((b//17)&0xF)<<8) | (((a//17)&0xF)<<12)
            out += struct.pack("<H", v)
        elif pfmt == 1:
            v = ((r*31//255)&0x1F) | (((g*31//255)&0x1F)<<5) | (((b*31//255)&0x1F)<<10) | ((1 if a >= 128 else 0)<<15)
            out += struct.pack("<H", v)
        elif pfmt == 0:
            v = ((r*31//255)&0x1F) | (((g*63//255)&0x3F)<<5) | (((b*31//255)&0x1F)<<11)
            out += struct.pack("<H", v)
    return bytes(out)

def patch_gim_at(blob, pos, new_rgba, w, h):
    btype, _, root_sz, _ = struct.unpack_from("<HHII", blob, pos + 16)
    gim = bytearray(blob[pos:pos + 16 + root_sz])
    img_blocks, pal_blocks = [], []
    def walk(p, end):
        while p + 16 <= end:
            bt, _, bn, _ = struct.unpack_from("<HHII", gim, p)
            if bn < 16 or p + bn > end:
                break
            if bt in (0x0002, 0x0003):
                walk(p + 16, p + bn)
            elif bt == 0x0004 and p + 64 <= end:
                hdr_off, _, fmt, order, iw, ih, bpp = struct.unpack_from("<HHHHHHH", gim, p + 16)
                img_blocks.append((p + 16 + hdr_off, p + bn, fmt, iw, ih, bpp))
            elif bt == 0x0005 and p + 64 <= end:
                hdr_off, _, pfmt, _, pw, ph, pbpp = struct.unpack_from("<HHHHHHH", gim, p + 16)
                pal_blocks.append((p + 16 + hdr_off, p + bn, pfmt, pw * ph))
            p += bn
    walk(16, len(gim))
    if not img_blocks or not pal_blocks:
        return
    pix_off, pix_end, fmt, iw, ih, bpp = img_blocks[0]
    pal_off, pal_end, pfmt, pcnt = pal_blocks[0]
    assert iw == w and ih == h, f"Dimensions invalides: {w}x{h} != {iw}x{ih}"

    orig_cols = decode_palette(pfmt, gim[pal_off:pal_end], pcnt)
    # Build adaptive palette keeping transparent color at index 0 if present, plus exact colors from edited PNG
    unique_px = []
    seen = set()
    for i in range(w * h):
        c = tuple(new_rgba[i*4:(i+1)*4])
        if c[3] == 0:
            c = (0, 0, 0, 0)
        if c not in seen:
            seen.add(c)
            unique_px.append(c)

    if len(unique_px) <= pcnt:
        palette = list(unique_px)
        for c in orig_cols:
            if len(palette) >= pcnt:
                break
            if c not in seen:
                seen.add(c)
                palette.append(c)
        while len(palette) < pcnt:
            palette.append((0, 0, 0, 0))
    else:
        # Keep original palette + replace least-used colors if needed, or nearest match
        palette = list(orig_cols)

    cache = {}
    def nearest(c):
        if c[3] == 0:
            c = (0, 0, 0, 0)
        if c in cache:
            return cache[c]
        best_i = 0
        best_d = 10**18
        r1, g1, b1, a1 = c
        for idx, (r2, g2, b2, a2) in enumerate(palette):
            if a1 == 0 and a2 == 0:
                best_i = idx
                break
            da = (a1 - a2) * 2
            d = (r1 - r2)**2 + (g1 - g2)**2 + (b1 - b2)**2 + da*da
            if d < best_d:
                best_d = d
                best_i = idx
        cache[c] = best_i
        return best_i

    gim[pal_off:pal_off + len(encode_palette(pfmt, palette))] = encode_palette(pfmt, palette)
    if fmt == 5:  # 8bpp
        for i in range(w * h):
            c = tuple(new_rgba[i*4:(i+1)*4])
            gim[pix_off + i] = nearest(c)
    elif fmt == 4:  # 4bpp
        for i in range(0, w * h, 2):
            c0 = tuple(new_rgba[i*4:(i+1)*4])
            c1 = tuple(new_rgba[(i+1)*4:(i+2)*4]) if i + 1 < w * h else (0, 0, 0, 0)
            gim[pix_off + i // 2] = (nearest(c0) & 0x0F) | ((nearest(c1) & 0x0F) << 4)

    blob[pos:pos + 16 + root_sz] = gim

def main():
    manifest = json.loads(Path("preview_gfx/textures_manifest.json").read_text(encoding="utf-8"))
    uniq_dir = Path("preview_gfx/UNIQUE_TEXTURES")
    by_crc_dir = Path("build/port/data/mods/traduction-fr/package/by_crc")
    arch = Archive("dissidia012.iso")

    modified_items = []
    for item in manifest:
        p = uniq_dir / item["file"]
        if not p.exists():
            continue
        orig_digest = item["file"].split("_")[-1].split(".")[0]
        w, h, rgba = read_png_rgba(p)
        cur_digest = hashlib.md5(rgba).hexdigest()[:10]
        if cur_digest != orig_digest:
            modified_items.append((item, w, h, rgba))

    if not modified_items:
        print("Aucune texture modifiee detectee dans preview_gfx/UNIQUE_TEXTURES/.")
        return

    by_file = {}
    for item, w, h, rgba in modified_items:
        for t in item["targets"]:
            by_file.setdefault(t["crc"], []).append((t["offset"], rgba, w, h))

    for crc_hex, patches in sorted(by_file.items()):
        bin_path = by_crc_dir / f"{crc_hex}.bin"
        if bin_path.exists():
            blob = bytearray(bin_path.read_bytes())
        else:
            h_key = int(crc_hex, 16)
            sec, sz = arch.records[h_key]
            blob = bytearray(arch.iso.read(arch.package["extent_lba"] * 2048 + sec * 2048, sz))
        for off, rgba, w, h in patches:
            patch_gim_at(blob, off, rgba, w, h)
        bin_path.write_bytes(bytes(blob))

    print(f"Injection terminee : {len(modified_items)} texture(s) modifiee(s) appliquee(s) sur {len(by_file)} fichier(s) du mod !")

if __name__ == "__main__":
    main()
