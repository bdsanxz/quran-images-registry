# quran-images-registry

The 604 pages of the Madinah Mushaf as images, in two editions, with the box of every word and ayah number, for apps that show the Qur'an in mushaf mode and download pages only when they are opened.

| Edition | Fonts | Look |
|---|---|---|
| `qcf-v2` | King Fahd Complex QCF V2 page fonts (1421 AH print) | black ink on a transparent page |
| `qpc-v4-tajweed` | King Fahd Complex QPC V4 tajweed page fonts | black ink and tajweed colours on a transparent page |

The pages are rendered with [quran-image-generator](https://github.com/NedaaDevs/quran-image-generator) by NedaaDevs, from fonts and layouts of the [Quranic Universal Library](https://qul.tarteel.ai) by Tarteel AI. The approach follows [quran.com-images](https://github.com/quran/quran.com-images) by [Quran.com](https://quran.com). Thanks to all of them, and to the [King Fahd Glorious Quran Printing Complex](https://qurancomplex.gov.sa) for the Mushaf.

## What is in it

```
manifest.json                          list of editions
editions/<edition>/manifest.json       pages of one edition: file names, byte sizes, sha256
editions/<edition>/pages/001.webp …    page images, lossless WebP (in the GitHub release, not in git)
editions/<edition>/boxes/001.json …    lines and glyph boxes of each page
scripts/generate.sh                    renders one edition with quran-image-generator
scripts/build.py                       turns the renders into an edition folder
scripts/release.py                     publishes one edition as a GitHub release
```

| Edition | Pages | Image | Per page | All pages (images + boxes) |
|---|---|---|---|---|
| `qcf-v2` | 604, 15 lines | 1352 × 3270 px, lossless WebP | about 265 KB (116–314 KB) | 172.7 MB |
| `qpc-v4-tajweed` | 604, 15 lines | 1352 × 3270 px, lossless WebP | about 300 KB (134–354 KB) | 195.6 MB |

**Same page, two looks.** Both editions use 15 lines per page and the same page size. Their line breaks come from two QUL layouts (`qpc-v2-15-lines` and `qpc-v4-tajweed-15-lines`), which match on most lines; on some lines one word sits on the neighbouring line. Use each edition's own boxes.

**Theming.** `qcf-v2` is black ink whose alpha is the ink coverage, so it can be tinted for light, sepia or dark themes. `qpc-v4-tajweed` has colour: tint only the near-black base ink and keep the tajweed colours (the edition manifest lists them in `tajweed_palette`).

## Boxes

`editions/<edition>/boxes/NNN.json` (pixels of the page image, origin top-left, `box` = `[min_x, min_y, max_x, max_y]`):

```json
{
  "page": 3, "width": 1352, "height": 3270,
  "first": {"sura": 2, "ayah": 6}, "last": {"sura": 2, "ayah": 16},
  "lines": [{"line": 1, "type": "text", "box": [40, 52, 1312, 175]}],
  "glyphs": [{"line": 1, "position": 1, "sura": 2, "ayah": 6, "type": "word", "word": 1,
              "box": [1238, 75, 1312, 170], "tajweed": [6]}]
}
```

- `lines[].type`: `text`, `surah-header` (with `sura`), `basmala`. Header and basmala lines have no box.
- `glyphs[].type`: `word` (with `word`, its number in the ayah) or `end` (the ayah-number ornament).
- `tajweed` (only in `qpc-v4-tajweed`): the tajweed colour slots used by the word, as listed in `tajweed_palette`.

To highlight an ayah, draw every glyph box with its `sura` and `ayah`. To find what was tapped, scale the tap point to image pixels and find the box that contains it.

## Lazy download

Each edition is a GitHub release, tagged `<edition>-<version>` (for example `qcf-v2-1.0.0`). The release holds the 604 page images (`001.webp` …), `boxes.zip` with every `boxes/NNN.json`, and the edition's `manifest.json`. GitHub allows at most 1000 files per release, hence one release per edition.

1. Fetch `manifest.json` (root) and the manifest of the edition in use.
2. Download `boxes.zip` once (about 1.5 MB), check its sha256 (`download.boxes_archive`) and unpack it.
3. When a page is opened, download `download.base_url` + `001.webp`, check its sha256 against `pages[].image_sha256`, and keep it in the app's cache.
4. Prefetch the next and previous pages; show a placeholder while a page is missing; retry when the network returns.

The boxes are also in this repository, under `editions/<edition>/boxes/`.

## Rebuild

```bash
scripts/generate.sh v2 work 1352
python3 -I scripts/build.py qcf-v2 work/quran-image-generator/output/v2/1352/png
scripts/generate.sh v4 work 1352
python3 -I scripts/build.py qpc-v4-tajweed work/quran-image-generator/output/v4/1352/png
python3 -I scripts/release.py qcf-v2 --publish            # needs gh, signed in, repository pushed
python3 -I scripts/release.py qpc-v4-tajweed --publish
```

Needs git, curl, unzip, [Bun](https://bun.sh), Python with Pillow and numpy, and `cwebp`. `generate.sh` checks the sha256 of the generator's font and layout assets before use; `build.py` decodes every WebP and stops if any pixel differs from the render.

## License

[Apache License 2.0](LICENSE) covers this repository's own work: the scripts, the manifest format and the documentation.

**The page images and the boxes are not under the Apache License.** They are rendered from the King Fahd Complex page fonts, which state "All rights reserved" and carry no licence; the Mushaf and its calligraphy belong to the King Fahd Glorious Quran Printing Complex. The Quranic Universal Library lists the licence of these fonts as not yet confirmed. See [NOTICE](NOTICE). Get permission from the King Fahd Complex before redistributing the images.
