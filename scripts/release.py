"""Prepare (and optionally publish) one edition as a GitHub release.

Usage: python3 -I scripts/release.py <edition> [--publish]

GitHub allows at most 1000 assets per release, so each edition gets its own release, tagged
<edition>-<version>, holding the 604 page images (001.webp ...), boxes.zip (all boxes/NNN.json) and
the edition's manifest.json. The boxes also stay in git. This script writes boxes.zip into
work/release/<edition>/ and adds a "download" block to the edition manifest:
  base_url        release download URL; an image's URL is base_url + its file name (e.g. 001.webp)
  boxes_archive   boxes.zip with its size and sha256
Without --publish nothing leaves this machine. --publish needs the gh command, signed in, and the
repository already pushed.
"""
import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

REPO = "bdsanxz/quran-images-registry"
ROOT = Path(__file__).resolve().parent.parent


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    edition, publish = sys.argv[1], "--publish" in sys.argv[2:]
    ed = ROOT / "editions" / edition
    man_file = ed / "manifest.json"
    man = json.loads(man_file.read_text())
    tag = f"{edition}-{man['version']}"
    out = ROOT / "work" / "release" / edition
    out.mkdir(parents=True, exist_ok=True)

    archive = out / "boxes.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for e in man["pages"]:
            z.write(ed / e["boxes"], e["boxes"])
    man["download"] = {
        "base_url": f"https://github.com/{REPO}/releases/download/{tag}/",
        "image": "file name of pages[].image (e.g. 001.webp), appended to base_url",
        "boxes_archive": {"file": "boxes.zip", "bytes": archive.stat().st_size, "sha256": sha256(archive)},
    }
    man_file.write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n")

    index_file = ROOT / "manifest.json"
    index = json.loads(index_file.read_text())
    for e in index["editions"]:
        if e["id"] == edition:
            e["manifest_sha256"] = sha256(man_file)
            e["release"] = tag
    index_file.write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n")

    assets = [str(ed / e["image"]) for e in man["pages"]] + [str(archive), str(man_file)]
    print(f"{tag}: {len(assets)} assets, boxes.zip {archive.stat().st_size / 1e6:.1f} MB")
    if not publish:
        return
    title = f"{man['title']} {man['version']}"
    notes = f"{man['mushaf']}. Page images: see README and NOTICE; they are not under the Apache License."
    view = subprocess.run(["gh", "release", "view", tag, "--repo", REPO, "--json", "assets",
                           "-q", '.assets[] | select(.state == "uploaded") | "\\(.name) \\(.size)"'],
                          capture_output=True, text=True)
    if view.returncode != 0:
        subprocess.run(["gh", "release", "create", tag, "--repo", REPO, "--title", title, "--notes", notes], check=True)
    else:
        # Resume: skip assets already uploaded with the same size (the manifest is always re-sent).
        have = {line.rsplit(" ", 1)[0]: int(line.rsplit(" ", 1)[1]) for line in view.stdout.split("\n") if line}
        assets = [a for a in assets if a == str(man_file) or have.get(Path(a).name) != Path(a).stat().st_size]
    for i in range(0, len(assets), 50):
        subprocess.run(["gh", "release", "upload", tag, "--repo", REPO, "--clobber", *assets[i:i + 50]], check=True)
        print(f"uploaded {min(i + 50, len(assets))}/{len(assets)}", flush=True)


if __name__ == "__main__":
    main()
