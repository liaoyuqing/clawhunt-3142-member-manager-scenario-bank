# -*- coding: utf-8 -*-
"""回归：verify_manifest.json 必须与工作树一致；离线校验器能识别篡改。"""
import hashlib
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'scripts' / 'verify_manifest.json'
SKIP_DIRS = {'.git', '__pycache__', '.pytest_cache', '.mypy_cache', 'node_modules'}
COMMIT = '0123456789abcdef0123456789abcdef01234567'


def worktree_files():
    out = {}
    for path in sorted(ROOT.rglob('*')):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if path.suffix == '.pyc' or path == MANIFEST:
            continue
        if rel.as_posix().startswith('evidence/'):
            continue
        out[rel.as_posix()] = path.read_bytes()
    return out


def test_manifest_matches_worktree():
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    files = manifest['files']
    total = 0
    for rel, item in files.items():
        blob = (ROOT / rel).read_bytes()
        assert hashlib.sha256(blob).hexdigest() == item['sha256'], rel
        assert len(blob) == item['bytes'], rel
        total += len(blob)
    assert manifest['total_files'] == len(files)
    assert manifest['total_bytes'] == total
    assert set(worktree_files()) == set(files)


def build_tar(tmp_path, tamper=None):
    files = worktree_files()
    files['scripts/verify_manifest.json'] = MANIFEST.read_bytes()
    if tamper:
        tamper(files)
    tar_path = tmp_path / 'src.tar.gz'
    with tarfile.open(tar_path, 'w:gz') as tar:
        for rel, blob in sorted(files.items()):
            import io
            info = tarfile.TarInfo('repo-%s/%s' % (COMMIT, rel))
            info.size = len(blob)
            tar.addfile(info, io.BytesIO(blob))
    return tar_path


def run_verify(tar_path):
    env = dict(os.environ)
    env['PYTHONIOENCODING'] = 'utf-8'
    return subprocess.run(
        [sys.executable, 'scripts/fetch_and_verify.py', '--from-file', str(tar_path), '--commit', COMMIT],
        cwd=str(ROOT), capture_output=True, text=True,
        encoding='utf-8', errors='replace', env=env,
    )


def test_offline_verify_passes(tmp_path):
    proc = run_verify(build_tar(tmp_path))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.strip().splitlines()[-1] == (
        'RESULT: PASS commit=01234567 files=%d bytes=%d sha_mismatch=0' % (
            json.loads(MANIFEST.read_text(encoding='utf-8'))['total_files'],
            json.loads(MANIFEST.read_text(encoding='utf-8'))['total_bytes'],
        ))


def test_offline_verify_detects_tamper(tmp_path):
    def tamper(files):
        files['README.md'] = files['README.md'] + b'\n<!-- tampered -->\n'

    proc = run_verify(build_tar(tmp_path, tamper))
    assert proc.returncode == 1
    assert 'MISMATCH README.md' in proc.stdout
    assert 'sha_mismatch=1' in proc.stdout