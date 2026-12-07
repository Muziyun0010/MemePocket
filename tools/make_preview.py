"""Create compact chat WebP previews without modifying originals."""
from pathlib import Path
from io import BytesIO
import base64
import hashlib
import json
import sys
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]

def make_preview(raw):
    with Image.open(BytesIO(raw)) as original:
        original.seek(0)
        im = ImageOps.exif_transpose(original).convert('RGBA')
    for limit in (128, 112, 96, 80):
        small = im.copy()
        small.thumbnail((limit, limit), Image.Resampling.LANCZOS)
        if small.getextrema()[3] == (255, 255):
            small = small.convert('RGB')
        for quality in (55, 45, 35, 25):
            out = BytesIO()
            small.save(out, format='WEBP', quality=quality, method=6)
            data = out.getvalue()
            if len(data) <= 2200:
                return data, small.size
    return data, small.size

def preview_path(path):
    src = Path(path)
    if not src.parts or src.parts[0] != 'assets' or '..' in src.parts:
        raise ValueError('Expected a repository asset path')
    return Path('previews', *src.parts[1:-1], src.name + '.webp.b64')

def write_preview(path, raw):
    data, size = make_preview(raw)
    dest = preview_path(path)
    (ROOT / dest).parent.mkdir(parents=True, exist_ok=True)
    encoded = base64.b64encode(data).decode('ascii')
    (ROOT / dest).write_text(encoded, encoding='ascii')
    return {'path':path, 'preview_path':dest.as_posix(), 'preview_bytes':len(data), 'preview_dimensions':size, 'source_sha256':hashlib.sha256(raw).hexdigest(), 'source_git_blob_sha':hashlib.sha1(('blob %d\0' % len(raw)).encode()+raw).hexdigest()}

if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--stdin':
        print(json.dumps(write_preview(sys.argv[2], base64.b64decode(sys.stdin.read()))))
    elif len(sys.argv) == 2 and sys.argv[1] == '--local':
        result = []
        for folder in ('assets', 'local/assets'):
            for path in (ROOT / folder).rglob('*'):
                if path.is_file() and path.suffix.lower() in ('.png','.jpg','.jpeg','.webp','.gif'):
                    relative = path.relative_to(ROOT / folder)
                    result.append(write_preview(Path('assets',relative).as_posix(), path.read_bytes()))
        print(json.dumps(result))
    elif len(sys.argv) == 2 and sys.argv[1] == '--export':
        result = []
        for path in sorted((ROOT / 'previews').rglob('*.webp.b64')):
            encoded = path.read_text(encoding='ascii').strip()
            data = base64.b64decode(encoded, validate=True)
            with Image.open(BytesIO(data)) as im:
                im.load()
                if im.format != 'WEBP':
                    raise ValueError('Expected WebP preview')
                size = im.size
            result.append({'preview_path':path.relative_to(ROOT).as_posix(), 'preview_bytes':len(data), 'preview_dimensions':size, 'base64':encoded})
        print(json.dumps(result))
    else:
        raise SystemExit('usage: make_preview.py --local | --stdin assets/PATH | --export')
