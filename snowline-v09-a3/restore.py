import argparse
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = 'A3.blend'
DIGEST = '74bb1924ab457115c574c87dd87a98ba1fff33bde62f9b25114df97cf5f61e8c'
SIZE = 5203564275
CHUNK = 32 * 1024 * 1024
BLOCK = 4 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def digest_file(path, expected_size):
    require(path.is_file(), f'Missing {path.relative_to(ROOT)}')
    require(path.stat().st_size == expected_size, f'Wrong size: {path.relative_to(ROOT)}')
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while block := stream.read(BLOCK):
            digest.update(block)
    return digest.hexdigest()


def verify_support_files(manifest):
    bundle = manifest['restore_bundle']
    archive_entry = bundle['archive']
    archive_path = ROOT / archive_entry['file']
    require(digest_file(archive_path, archive_entry['bytes']) == archive_entry['sha256'], 'Damaged restore archive')
    members = bundle['members']
    require(len(members) == 4, 'Expected four restore members')
    with zipfile.ZipFile(archive_path) as package:
        require(package.testzip() is None, 'Damaged ZIP member')
        names = sorted(package.namelist())
        require(names == sorted(member['archive_name'] for member in members), 'Unexpected ZIP member set')
        for member in members:
            payload = package.read(member['archive_name'])
            require(len(payload) == member['bytes'], f"Wrong archived size: {member['archive_name']}")
            require(hashlib.sha256(payload).hexdigest() == member['sha256'], f"Damaged archived member: {member['archive_name']}")
            target = ROOT / member['file']
            require(target.resolve().is_relative_to(ROOT.resolve()), 'Member path escapes release root')
            require(digest_file(target, member['bytes']) == member['sha256'], f"Extracted member differs: {member['file']}")
    for entry in manifest['evidence']:
        target = ROOT / entry['file']
        require(target.resolve().is_relative_to(ROOT.resolve()), 'Evidence path escapes release root')
        require(digest_file(target, entry['bytes']) == entry['sha256'], f"Damaged evidence file: {entry['file']}")


def run():
    parser = argparse.ArgumentParser(description='Verify or restore the Snowline V09 A3 base Blender project')
    parser.add_argument('--check', action='store_true', help='Verify parts and restore bundle without creating a file')
    parser.add_argument('--output', type=Path, default=ROOT / 'Checkpoints' / 'A3' / NAME,
                        help='New .blend path; keep the default to run A3_Grip/restore_pose37.py afterward')
    args = parser.parse_args()
    manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
    require((manifest['name'], manifest['bytes'], manifest['sha256'], manifest['chunk_bytes'])
            == (NAME, SIZE, DIGEST, CHUNK), 'Unexpected manifest identity')
    parts = manifest['parts']
    require(len(parts) == (SIZE + CHUNK - 1) // CHUNK, 'Incorrect part count')
    verify_support_files(manifest)

    target = args.output.expanduser().resolve()
    temporary = target.with_name(target.name + '.part')
    created_temporary = False
    writer = None
    try:
        if not args.check:
            require(target.suffix.lower() == '.blend', 'Choose a new .blend output path')
            require(not target.exists() and not temporary.exists(), 'Output or temporary file already exists; choose a new path')
            target.parent.mkdir(parents=True, exist_ok=True)
            writer = temporary.open('xb')
            created_temporary = True

        whole = hashlib.sha256()
        for number, entry in enumerate(parts, 1):
            filename = f'parts/a3.{number:03d}.bin'
            require(entry['file'] == filename, 'Incorrect part order')
            path = ROOT / filename
            expected = min(CHUNK, SIZE - (number - 1) * CHUNK)
            require(path.is_file(), f'Missing {filename}; run git lfs pull first')
            require(path.stat().st_size == entry['bytes'] == expected, f'Missing or incomplete {filename}')
            part_digest = hashlib.sha256()
            with path.open('rb') as stream:
                while block := stream.read(BLOCK):
                    part_digest.update(block)
                    whole.update(block)
                    if writer:
                        writer.write(block)
            require(part_digest.hexdigest() == entry['sha256'], f'Damaged {filename}')
        require(whole.hexdigest() == DIGEST, 'Whole-file hash mismatch')

        if writer:
            writer.flush()
            writer.close()
            writer = None
            require(temporary.stat().st_size == SIZE, 'Wrong output size')
            temporary.rename(target)
        print('Verified', len(parts), 'parts,', SIZE, 'bytes, SHA-256', DIGEST)
        if not args.check:
            print('Restored', target)
    finally:
        if writer:
            writer.close()
        if created_temporary and temporary.exists():
            temporary.unlink()


if __name__ == '__main__':
    run()
