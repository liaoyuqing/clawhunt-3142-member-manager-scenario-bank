#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""仓库内容安全扫描：确认交付物里没有密钥、认证头、内网地址、本机路径、
投标身份名与客户名。

用法：python scripts/check_content_safety.py
末行固定为 RESULT 行。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 扫描器自身必须逐字保存这些特征串，否则无法匹配；因此只排除本文件，
# 其余文件（含 evidence/ 与 tests/）全量扫描。
SELF = Path(__file__).resolve()
SKIP_DIRS = {'.git', '__pycache__', '.pytest_cache', '.mypy_cache', 'node_modules'}
SCAN_EXTS = {'.md', '.json', '.csv', '.py', '.txt', '.log', '.yml', '.yaml', '.toml', '.cfg', '.ini'}

PATTERNS = [
    ('problem_api_key', re.compile(r'cph_[A-Za-z0-9]{8,}')),
    ('auth_header', re.compile(r'[Bb]earer\s+[A-Za-z0-9._~+/=-]{8,}')),
    ('github_token', re.compile(r'gh[pousr]_[A-Za-z0-9]{20,}')),
    ('openai_token', re.compile(r'sk-[A-Za-z0-9]{20,}')),
    ('loopback', re.compile(r'127\.0\.0\.1|0\.0\.0\.0|localhost', re.IGNORECASE)),
    ('ipv4', re.compile(r'(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])')),
    ('win_drive', re.compile(r'[A-Za-z]:\\')),
    ('bidder_identity', re.compile(r'ninefold', re.IGNORECASE)),
    ('client_name', re.compile(r'clawhunt', re.IGNORECASE)),
]


def force_utf8_stdio():
    """把标准输出固定为 UTF-8：脚本常被父进程以管道调用，
    输出编码不能跟随调用方控制台（Windows 默认 cp936 会让父进程按 utf-8 解码失败）。"""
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
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.resolve() == SELF:
            continue
        if path.suffix.lower() not in SCAN_EXTS:
            continue
        yield path


def scan(path):
    hits = []
    try:
        text = path.read_text(encoding='utf-8')
    except UnicodeDecodeError:
        return hits
    rel = path.relative_to(ROOT).as_posix()
    for lineno, line in enumerate(text.splitlines(), start=1):
        for name, pattern in PATTERNS:
            if pattern.search(line):
                hits.append((rel, lineno, name))
    return hits


def main():
    force_utf8_stdio()
    files = list(iter_files())
    total = 0
    for path in files:
        for rel, lineno, name in scan(path):
            print('FAIL %s:%d rule=%s' % (rel, lineno, name))
            total += 1
    print('CSAFE files=%d hits=%d' % (len(files), total))
    if total:
        print('RESULT: FAIL files=%d hits=%d' % (len(files), total))
        return 1
    print('RESULT: PASS files=%d hits=0' % len(files))
    return 0


if __name__ == '__main__':
    sys.exit(main())
