"""Decoder for Klei KTEX (.tex) textures -> Pillow images. Read-only."""
import struct
from PIL import Image

# pixel formats
DXT1, DXT3, DXT5, RGBA, RGB = 0, 1, 2, 4, 5


def read_ktex(data: bytes) -> Image.Image:
    if data[:4] != b"KTEX":
        raise ValueError("not a KTEX file")
    (hdr,) = struct.unpack_from("<I", data, 4)
    # Newer header layout (DST): platform 4b, pixelformat 5b, texturetype 4b, mips 5b, flags 2b
    pf = (hdr >> 4) & 0x1F
    nmips = (hdr >> 13) & 0x1F
    if nmips == 0 or pf not in (DXT1, DXT3, DXT5, RGBA, RGB):
        # Old header layout: platform 3b, pf 3b, type 3b, mips 4b, flags 1b
        pf = (hdr >> 3) & 0x7
        nmips = (hdr >> 9) & 0xF
    off = 8
    mips = []
    for _ in range(nmips):
        w, h, pitch, size = struct.unpack_from("<HHHI", data, off)
        off += 10
        mips.append((w, h, size))
    w, h, size = mips[0]
    raw = data[off:off + size]
    if pf in (DXT1, DXT3, DXT5):
        n = {DXT1: 1, DXT3: 2, DXT5: 3}[pf]
        img = Image.frombuffer("RGBA", (w, h), raw, "bcn", n, "")
    elif pf == RGBA:
        img = Image.frombuffer("RGBA", (w, h), raw, "raw", "RGBA", 0, 1)
    elif pf == RGB:
        img = Image.frombuffer("RGB", (w, h), raw, "raw", "RGB", 0, 1).convert("RGBA")
    else:
        raise ValueError(f"unsupported pixel format {pf}")
    return img.transpose(Image.FLIP_TOP_BOTTOM).copy()


def load_tex(path) -> Image.Image:
    with open(path, "rb") as f:
        return read_ktex(f.read())


def parse_atlas_xml(xml_text: str):
    """Return (texture filename, {element name: (u1,u2,v1,v2)})."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml_text)
    tex = root.find("Texture").get("filename")
    els = {}
    for e in root.iter("Element"):
        els[e.get("name")] = tuple(float(e.get(k)) for k in ("u1", "u2", "v1", "v2"))
    return tex, els


def crop_element(img: Image.Image, uv):
    u1, u2, v1, v2 = uv
    W, H = img.size
    # atlas v is bottom-up; image already flipped to top-down
    x0, x1 = round(u1 * W), round(u2 * W)
    y0, y1 = round((1 - v2) * H), round((1 - v1) * H)
    return img.crop((x0, y0, x1, y1))
