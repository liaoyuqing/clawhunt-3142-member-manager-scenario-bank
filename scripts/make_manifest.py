#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 scripts/verify_manifest.json：全仓文件的 sha256 与字节数清单。

清单只描述本仓库内容，**不含 commit sha**，因此任何一次提交都能用同一份清单
描述「这一版内容应该长什么样」；重新构建后刷新即可（scripts/make_manifest.py）。

用法：python scripts/make_manifest.py
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'scripts' / 'verify_manifest.json'
SELF = Path(__file__).resolve()
SKIP_DIRS = {'.git', '__pycache__', '.pytest_cache', '.mypy_cache', 'node_modules'}
# evidence/ 是每次运行都会变的执行日志（含时间戳），不纳入内容清单；
# 清单只描述「源代码 + 交付产物」，这些才是可复现的部分。
SKIP_PREFIXES = ('evidence/',)


def force_utf8_stdio():
    """把标准输出固定为 UTF-8（脚本常被父进程以管道调用）。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            try:
                stream.reconfigure(encoding='utf-8', errors='replace')
            except (ValueError, OSError):
                pass


def iter_files():
    for path in sorted(ROOT.rglob('*')):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        posix = rel.as_posix()
        if path == MANIFEST or path.suffix == '.pyc' or posix.startswith(SKIP_PREFIXES):
            continue
        yield path, posix


def build():
    files = {}
    for path, rel in iter_files():
        blob = path.read_bytes()
        files[rel] = {'sha256': hashlib.sha256(blob).hexdigest(), 'bytes': len(blob)}
    doc = {
        'schema': 'member-manager-scenario-bank-manifest/1.0',
        'hash': 'sha256',
        'generated_by': 'scripts/make_manifest.py',
        'total_files': len(files),
        'total_bytes': sum(item['bytes'] for item in files.values()),
        'files': files,
    }
    MANIFEST.write_text(json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + '\n',
                        encoding='utf-8')
    return doc


def main():
    force_utf8_stdio()
    doc = build()
    print('MANIFEST files=%d bytes=%d hash=%s' % (doc['total_files'], doc['total_bytes'], doc['hash']))
    print('MANIFEST path=scripts/verify_manifest.json')
    print('MANIFEST OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())