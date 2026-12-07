#!/usr/bin/env python3
"""Shrink site images in place so pages stay light on slow connections.

Run locally after adding images (not in CI; needs Pillow):

    python3 scripts/resize_images.py

For every image under file/photo, file/pet, and file/headshot that is larger
than MAX_DIM on its long side or carries GPS tags, this rewrites the file at
most MAX_DIM px wide/tall with all metadata removed. Files that are already
small and GPS-free are left untouched, so re-running does not recompress them.
"""
import os
import sys

from PIL import Image, ImageOps

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIRS = ['file/photo', 'file/pet', 'file/headshot']
MAX_DIM = 1600
JPEG_QUALITY = 82
SAVE = {
    '.jpg': ('JPEG', dict(quality=JPEG_QUALITY, optimize=True, progressive=True)),
    '.jpeg': ('JPEG', dict(quality=JPEG_QUALITY, optimize=True, progressive=True)),
    '.png': ('PNG', dict(optimize=True)),
    '.webp': ('WEBP', dict(quality=JPEG_QUALITY)),
}
GPS_IFD = 0x8825


def resize(path):
    """Rewrite `path` if needed. Returns 'resized', 'kept', or None (nothing to do)."""
    fmt, opts = SAVE[os.path.splitext(path)[1].lower()]
    with Image.open(path) as im:
        has_gps = bool(im.getexif().get_ifd(GPS_IFD))
        if max(im.size) <= MAX_DIM and not has_gps:
            return None
        out = ImageOps.exif_transpose(im)  # bake in rotation: EXIF is dropped on save
        out.thumbnail((MAX_DIM, MAX_DIM), Image.LANCZOS)  # only ever shrinks
        if fmt == 'JPEG':
            out = out.convert('RGB')
        tmp = path + '.tmp'
        out.save(tmp, fmt, **opts)
    with Image.open(tmp) as chk:
        assert max(chk.size) <= MAX_DIM and not chk.getexif().get_ifd(GPS_IFD), path
    # A resized file can come out larger (e.g. a palette PNG); keep the original then,
    # unless it has GPS tags, which must not be published.
    if not has_gps and os.path.getsize(tmp) >= os.path.getsize(path):
        os.remove(tmp)
        return 'kept'
    os.replace(tmp, path)
    return 'resized'


def main():
    counts = {'resized': 0, 'kept': 0}
    for d in DIRS:
        for folder, _, files in os.walk(os.path.join(ROOT, d)):
            for name in sorted(files):
                path = os.path.join(folder, name)
                ext = os.path.splitext(name)[1].lower()
                if name.startswith('.'):
                    continue
                if ext == '.heic':
                    print(f'convert to JPG by hand (most browsers cannot show HEIC): {os.path.relpath(path, ROOT)}')
                    continue
                if ext not in SAVE:
                    continue
                before = os.path.getsize(path)
                result = resize(path)
                if result:
                    counts[result] += 1
                    print(f'{result}: {os.path.relpath(path, ROOT)} '
                          f'({before / 1048576:.2f} -> {os.path.getsize(path) / 1048576:.2f} MB)')
    print(f"resized {counts['resized']}, kept {counts['kept']} oversized originals that would not shrink")


if __name__ == '__main__':
    main()
