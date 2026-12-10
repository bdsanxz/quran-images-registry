"""Turn the pages rendered by scripts/generate.sh into one registry edition: images, boxes, manifest.

Usage: python3 -I scripts/build.py <edition> <render dir> [out dir]
  edition     qcf-v2 or qpc-v4-tajweed
  render dir  the generator output for that edition, e.g. work/quran-image-generator/output/v2/1352/png
              (light/pages/001.png ... 604.png and bounds.db)
  out dir     the repository root (default); the edition goes to editions/<edition>/

Each page becomes editions/<edition>/pages/NNN.webp, lossless WebP with the render's pixels unchanged
(the check below decodes every file and compares it with the render), and boxes/NNN.json with the
line and glyph boxes from bounds.db. editions/<edition>/manifest.json lists every file with its size
and sha256; manifest.json at the root lists the editions.
Needs Pillow, numpy and the cwebp command.
"""
import hashlib
import json
import sqlite3
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

PAGES = 604
VERSION = "1.0.0"
GENERATOR = "https://github.com/NedaaDevs/quran-image-generator @ 6053730208877d96e03ec5b564278e53e34d1ff0"
EDITIONS = {
    "qcf-v2": {
        "title": "QCF V2",
        "mushaf": "Madinah Mushaf, Hafs 'an 'Asim, 1421 AH print (King Fahd Complex QCF V2 page fonts), "
                  "604 pages, 15 lines",
        "layout": "Quranic Universal Library (QUL) qpc-v2-15-lines",
        "ink": "black on a transparent page; alpha is ink coverage, so the app can tint it for any theme",
    },
    "qpc-v4-tajweed": {
        "title": "QPC V4 Tajweed",
        "mushaf": "Madinah Mushaf, Hafs 'an 'Asim, King Fahd Complex QPC V4 tajweed page fonts, "
                  "604 pages, 15 lines, tajweed rules in colour",
        "layout": "Quranic Universal Library (QUL) qpc-v4-tajweed-15-lines",
        "ink": "black and tajweed colours on a transparent page; tint only the near-black base ink "
               "(see tajweed_palette)",
    },
}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def to_webp(src, dst):
    subprocess.run(["cwebp", "-quiet", "-lossless", "-z", "9", "-exact", str(src), "-o", str(dst)], check=True)
    a = np.array(Image.open(src).convert("RGBA"))
    b = np.array(Image.open(dst).convert("RGBA"))
    if a.shape != b.shape or not np.array_equal(a, b):
        raise SystemExit(f"{dst}: decoded pixels differ from {src}")
    return a.shape[1], a.shape[0]


def union(a, b):
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]


def main():
    edition, src = sys.argv[1], Path(sys.argv[2])
    meta = EDITIONS[edition]
    root = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(__file__).resolve().parent.parent
    out = root / "editions" / edition
    (out / "pages").mkdir(parents=True, exist_ok=True)
    (out / "boxes").mkdir(parents=True, exist_ok=True)

    db = sqlite3.connect(src / "bounds.db")
    line_meta = defaultdict(dict)
    for page, line, typ, sura, name in db.execute(
            "select page, line, type, surah_number, surah_name from line_metadata"):
        line_meta[page][line] = {"line": line, "type": typ, **({"sura": sura} if sura else {})}
    glyph_rows = defaultdict(list)
    for r in db.execute("select page, line, position, surah_number, ayah_number, word_index, x, y, width, height, "
                        "is_marker, tajweed_index from glyph_bounds order by page, line, position"):
        glyph_rows[r[0]].append(r)
    palette = [{"index": i, "color": c} for i, c in db.execute("select idx, hex from tajweed_palette order by idx")]

    # Encoding is slow (lossless, -z 9), so pages are encoded and checked in parallel first.
    names = [f"{page:03d}" for page in range(1, PAGES + 1)]
    with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) - 2)) as pool:
        dims = list(pool.map(to_webp, [src / "light" / "pages" / f"{n}.png" for n in names],
                             [out / "pages" / f"{n}.webp" for n in names]))

    entries, size = [], None
    for page in range(1, PAGES + 1):
        name = f"{page:03d}"
        img = out / "pages" / f"{name}.webp"
        w, h = dims[page - 1]
        size = size or (w, h)
        if (w, h) != size:
            raise SystemExit(f"page {page} is {w}x{h}, expected {size[0]}x{size[1]}")

        lines = {k: dict(v) for k, v in line_meta[page].items()}
        glyphs = []
        for _, line, pos, sura, ayah, word, x, y, gw, gh, marker, tj in glyph_rows[page]:
            box = [x, y, x + gw, y + gh]
            g = {"line": line, "position": pos, "sura": sura, "ayah": ayah,
                 "type": "end" if marker else "word", "box": box}
            if not marker:
                g["word"] = word
            if tj:
                g["tajweed"] = [int(t) for t in str(tj).split(",")]
            glyphs.append(g)
            ln = lines.setdefault(line, {"line": line, "type": "text"})
            ln["box"] = union(ln["box"], box) if "box" in ln else list(box)
        if not glyphs:
            raise SystemExit(f"page {page} has no boxes")
        ayahs = sorted({(g["sura"], g["ayah"]) for g in glyphs})
        data = {
            "page": page, "width": w, "height": h,
            "first": {"sura": ayahs[0][0], "ayah": ayahs[0][1]},
            "last": {"sura": ayahs[-1][0], "ayah": ayahs[-1][1]},
            "lines": [lines[k] for k in sorted(lines)],
            "glyphs": glyphs,
        }
        box_file = out / "boxes" / f"{name}.json"
        box_file.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
        entries.append({
            "page": page,
            "image": f"pages/{name}.webp", "image_bytes": img.stat().st_size, "image_sha256": sha256(img),
            "boxes": f"boxes/{name}.json", "boxes_bytes": box_file.stat().st_size, "boxes_sha256": sha256(box_file),
        })
        print(f"\r{edition} {page}/{PAGES}", end="", flush=True)
    print()

    manifest = {
        "edition": edition,
        "title": meta["title"],
        "version": VERSION,
        "mushaf": meta["mushaf"],
        "layout": meta["layout"],
        "renderer": GENERATOR,
        "image": {"format": "webp-lossless", "width": size[0], "height": size[1], "ink": meta["ink"]},
        "boxes": {"units": "pixels of the page image, origin top-left, box = [min_x, min_y, max_x, max_y]",
                  "glyph_types": "word (has word = word number in its ayah), end (ayah number marker)",
                  "line_types": "text, surah-header, basmala"},
        **({"tajweed_palette": palette} if palette else {}),
        "license": "Apache-2.0 covers this repository's own scripts, manifest format and docs only. "
                   "The page images and boxes are not covered: see NOTICE.",
        "total_bytes": sum(e["image_bytes"] + e["boxes_bytes"] for e in entries),
        "pages": entries,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")

    index_file = root / "manifest.json"
    index = json.loads(index_file.read_text()) if index_file.exists() else {"name": "quran-images-registry", "editions": []}
    index["version"] = VERSION
    index["editions"] = [e for e in index["editions"] if e["id"] != edition] + [{
        "id": edition, "title": meta["title"], "manifest": f"editions/{edition}/manifest.json",
        "manifest_sha256": sha256(out / "manifest.json"), "pages": len(entries),
        "width": size[0], "height": size[1], "total_bytes": manifest["total_bytes"]}]
    index["editions"].sort(key=lambda e: e["id"])
    index_file.write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n")
    print(f"{edition}: {len(entries)} pages, {manifest['total_bytes'] / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
