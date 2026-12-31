import argparse
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = '09B_R3_v08b_Snowfield_EX23D_10A_R5_Tripo07_CloudR2_Canopy.blend'
DIGEST = '8146f791da42a63ac6df3aeb29726c240975ef8356189b5eed8f4457199965c4'
SIZE = 5189193827
CHUNK = 32 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def run():
    parser = argparse.ArgumentParser(description='Verify or restore the v08b Blender project')
    parser.add_argument('--check', action='store_true', help='Verify without creating a file')
    parser.add_argument('--output', type=Path, default=ROOT / NAME)
    args = parser.parse_args()
    target = args.output.resolve()
    manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
    require((manifest['name'], manifest['bytes'], manifest['sha256']) == (NAME, SIZE, DIGEST), 'Unexpected manifest')
    require(len(manifest['parts']) == (SIZE + CHUNK - 1) // CHUNK, 'Incorrect part count')
    if not args.check:
        require(target.suffix.lower() == '.blend' and not target.exists(), 'Choose a new .blend output path')
        require(os.name != 'nt' or target.drive.upper() == 'D:', 'Use a physical D: output path')
        target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + '.part')
    writer = None
    digest = hashlib.sha256()
    try:
        if not args.check:
            writer = temporary.open('xb')
        for number, entry in enumerate(manifest['parts'], 1):
            filename = f'parts/v08b.{number:03d}.bin'
            require(entry['file'] == filename, 'Incorrect part order')
            path = ROOT / filename
            expected = min(CHUNK, SIZE - (number - 1) * CHUNK)
            require(path.is_file() and path.stat().st_size == entry['bytes'] == expected, f'Missing or incomplete {filename}. Run git lfs pull first.')
            payload = path.read_bytes()
            require(hashlib.sha256(payload).hexdigest() == entry['sha256'], f'Damaged {filename}')
            digest.update(payload)
            if writer:
                writer.write(payload)
        require(digest.hexdigest() == DIGEST, 'Whole-file hash mismatch')
        if writer:
            writer.close()
            require(temporary.stat().st_size == SIZE, 'Wrong output size')
            if os.name == 'nt':
                temporary.rename(target)
            else:
                os.link(temporary, target)
                temporary.unlink()
        print('Verified', len(manifest['parts']), 'parts,', SIZE, 'bytes, SHA-256', DIGEST)
    finally:
        if writer:
            writer.close()
            if temporary.exists():
                temporary.unlink()


if __name__ == '__main__':
    run()
