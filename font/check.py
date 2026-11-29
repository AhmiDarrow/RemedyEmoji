"""Checks the built font against the art: run after `build.py`.

    cargo run --release --example export -- target/art.json
    python font/build.py && python font/check.py
"""

import hashlib
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import build
from fontTools.ttLib import TTFont

FONT = os.path.join(build.OUT, "RemedyEmoji.ttf")


def digest(path):
    with open(path, "rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def main():
    art = json.loads(Path(build.ART).read_text(encoding="utf-8"))["glyphs"]
    listing = json.loads((Path(build.OUT) / "RemedyEmoji.json").read_text(encoding="utf-8"))["glyphs"]
    font = TTFont(FONT)
    cmap = font.getBestCmap()
    colr = font["COLR"].table
    painted = {r.BaseGlyph for r in colr.BaseGlyphList.BaseGlyphPaintRecord}

    assert colr.Version == 1, "a COLRv1 font"
    assert font["OS/2"].fsType == 0, "installable and embeddable without restriction"
    assert [g["name"] for g in listing] == [g["name"] for g in art], "the listing follows the art"
    texts = [g["text"] for g in listing]
    assert len(set(texts)) == len(texts), "two glyphs share their text"
    for g in listing:
        if len(g["text"]) == 1:
            glyph = cmap.get(ord(g["text"]))
            assert glyph in painted, f"{g['name']} is not a painted glyph at {g['codepoints']}"
    toned = sum(g["tones"] for g in listing)
    # Each glyph, five more for each that takes tones, and the five tone swatches.
    assert len(painted) == len(listing) + 5 * toned + 5, f"{len(painted)} painted glyphs"
    for code in (0xFE0F, 0x200D, *build.TONE_MODIFIERS):
        assert code in cmap, f"U+{code:X} is not in the font"
    lookups = font["GSUB"].table.LookupList.Lookup
    ligatures = sum(len(v) for lk in lookups for st in lk.SubTable for v in st.ligatures.values())
    unicode = sum(g["unicode"] for g in listing)
    assert ligatures == unicode + 5 * toned, f"{ligatures} sequences"
    private = build.read_codepoints()
    assert len(set(private.values())) == len(private), "a private use code point is given twice"
    names = {g["name"] for g in listing}
    for name, code in private.items():
        assert name not in names or cmap.get(code) in painted, f"{name} lost its private use code point U+{code:X}"
    assert all(build.PUA_START <= c <= 0xFFFFD for c in private.values()), "outside private use plane 15"

    # Compare a fresh build without modifying the checked-in files.
    with TemporaryDirectory() as temp:
        out = Path(temp)
        codepoints = out / "codepoints.txt"
        build.main(out=out, codepoints=codepoints)
        for name in ("RemedyEmoji.ttf", "RemedyEmoji.woff2", "RemedyEmoji.json"):
            assert digest(Path(build.OUT) / name) == digest(out / name), f"fonts/{name} differs from the rebuilt file"
        assert digest(build.CODEPOINTS) == digest(codepoints), "font/codepoints.txt differs from the rebuilt file"
    print(f"ok: {len(listing)} glyphs, {toned} with tones, {ligatures} sequences, {os.path.getsize(FONT)} bytes")


if __name__ == "__main__":
    sys.exit(main())
