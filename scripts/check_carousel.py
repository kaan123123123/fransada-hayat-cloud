#!/usr/bin/env python3
"""Validate a generated carousel and its actual placed illustration layers."""
import argparse
import hashlib
import json
import sys
from itertools import combinations
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from PIL import Image

SIZE = (1080, 1350)


def read_png(path, size=None):
    with Image.open(path) as image:
        if image.format != "PNG" or (size and image.size != size):
            raise ValueError(f"{path.name}: PNG {size or ''} bekleniyor.")
        image.verify()
    with Image.open(path) as image:
        return image.copy()


def check_illustration(folder, page, seen):
    filename = page["illustration"]
    if Path(filename).name != filename:
        raise ValueError("İllüstrasyon adı dosya adı olmalı.")
    image = read_png(folder / filename)
    if image.mode != "RGBA":
        raise ValueError(f"{filename}: gerçek RGBA alfa kanalı yok.")
    alpha = image.getchannel("A")
    bounds = alpha.getbbox()
    if not bounds or alpha.getextrema() != (0, 255):
        raise ValueError(f"{filename}: transparan arka plan ve opak çizim gerekli.")
    colored = image.crop(bounds)
    digest = hashlib.sha256(
        str(colored.size).encode() + colored.tobytes()
    ).digest()
    if digest in seen:
        raise ValueError(f"{filename}: başka bir sayfanın çizimi tekrar kullanılmış.")
    seen.add(digest)

    x, y = page["illustration_xy"]
    target = (x + bounds[0], y + bounds[1], x + bounds[2], y + bounds[3])
    if not (0 <= target[0] < target[2] <= SIZE[0] and 0 <= target[1] < target[3] <= SIZE[1]):
        raise ValueError(f"{filename}: çizim sayfanın dışına taşıyor.")
    for left, top, right, bottom in page["text_boxes"]:
        overlap = (left - x, top - y, right - x, bottom - y)
        if alpha.crop(overlap).getbbox():
            raise ValueError(f"{filename}: çizim metin alanıyla çakışıyor.")


def check_text(name, boxes):
    # Boxes come from the compositor's actual rendered text bounds.
    for left, top, right, bottom in boxes:
        if not (0 <= left < right <= SIZE[0] and 0 <= top < bottom <= SIZE[1]):
            raise ValueError(f"{name}: metin kutusu sayfa dışında ya da geçersiz.")
    for first, second in combinations(boxes, 2):
        if (max(first[0], second[0]) < min(first[2], second[2])
                and max(first[1], second[1]) < min(first[3], second[3])):
            raise ValueError(f"{name}: metin kutuları çakışıyor.")


def check(folder, manifest_path):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pages = manifest["pages"]
    if not 5 <= len(pages) <= 8:
        raise ValueError("Carousel 5–8 sayfa olmalı.")
    expected = [f"{i:02}.png" for i in range(1, len(pages) + 1)]
    illustrations = set()
    for name, page in zip(expected, pages):
        if page["file"] != name or not page["text_boxes"]:
            raise ValueError(f"{name}: sırada ya da yerleşim kaydında eksik var.")
        read_png(folder / name, SIZE)
        check_text(name, page["text_boxes"])
        if name != "01.png":
            check_illustration(folder, page, illustrations)
    zip_name = manifest["zip"]
    if Path(zip_name).name != zip_name or not zip_name.endswith(".zip"):
        raise ValueError("ZIP için geçerli bir dosya adı gerekiyor.")
    with ZipFile(folder / zip_name) as archive:
        if sorted(archive.namelist()) != expected:
            raise ValueError("ZIP yalnızca sıralı sayfa PNG’lerini içermeli.")
        for name in expected:
            if archive.read(name) != (folder / name).read_bytes():
                raise ValueError(f"{name}: ZIP ve ayrı PNG farklı.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    try:
        check(args.folder, args.manifest)
    except (ValueError, KeyError, TypeError, OSError, BadZipFile) as error:
        print(f"Kalite kontrolü başarısız: {error}", file=sys.stderr)
        return 2
    print("PNG boyutu, alfa, illüstrasyon tekrarı, metin çakışması ve ZIP kontrolü geçti.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
