#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线复现：只用标准库，按 scripts/verify_manifest.json 逐文件校验一次提交。

不依赖 git、不依赖任何 token：从 codeload 下载 tarball（或直接用已下载的本地包），
解包后对每个文件算 sha256，与清单比对；不一致或出现清单外文件即 FAIL。

用法：
    python scripts/fetch_and_verify.py --repo <owner>/<repo> --commit <40 位 sha>
    python scripts/fetch_and_verify.py --from-file <本地 tar.gz> --commit <40 位 sha>

发行仓库的 slug 不写进仓库内容（交付物不得出现平台/客户名），所以由 --repo 传入；
也可以设置环境变量 VERIFY_REPO 免去重复输入。

末行固定为 RESULT 行：RESULT: PASS commit=<sha8> files=<n> bytes=<n> sha_mismatch=0
"""
import argparse
import hashlib
import io
import json
import os
import sys
import tarfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_REL = 'scripts/verify_manifest.json'
CODELOAD = 'https://codeload.github.com/%s/tar.gz/%s'
UA = 'scenario-bank-verify/1.0'


def force_utf8_stdio():
    """把标准输出固定为 UTF-8（脚本常被父进程以管道调用）。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            try:
                stream.reconfigure(encoding='utf-8', errors='replace')
            except (ValueError, OSError):
                pass


def download(url, retries=4, timeout=60):
    last = ''
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except (urllib.error.URLError, OSError) as exc:
            last = str(exc)
            print('RETRY %d/%d %s' % (attempt, retries, last[:80]))
            time.sleep(min(2 * attempt, 6))
    raise RuntimeError('下载失败：%s' % last)


def strip_prefix(name):
    parts = name.split('/', 1)
    return parts[1] if len(parts) == 2 else ''


def load_members(blob):
    members = {}
    with tarfile.open(fileobj=io.BytesIO(blob), mode='r:gz') as tar:
        for member in tar.getmembers():
            if not member.isfile():
                continue
            rel = strip_prefix(member.name)
            if not rel:
                continue
            members[rel] = tar.extractfile(member).read()
    return members


def verify(members, commit):
    short = commit[:8]
    if MANIFEST_REL not in members:
        print('FAIL 缺少清单文件 %s' % MANIFEST_REL)
        print('RESULT: FAIL commit=%s files=0 bytes=0 sha_mismatch=1' % short)
        return 1
    manifest = json.loads(members[MANIFEST_REL].decode('utf-8'))
    expected = manifest['files']
    print('MANIFEST files=%d bytes=%d hash=%s' % (
        manifest['total_files'], manifest['total_bytes'], manifest.get('hash', 'sha256')))
    mismatched = []
    bytes_total = 0
    for rel, item in sorted(expected.items()):
        if rel not in members:
            mismatched.append((rel, 'missing'))
            continue
        blob = members[rel]
        bytes_total += len(blob)
        if len(blob) != item['bytes']:
            mismatched.append((rel, 'size %d != %d' % (len(blob), item['bytes'])))
            continue
        if hashlib.sha256(blob).hexdigest() != item['sha256']:
            mismatched.append((rel, 'sha256 mismatch'))
    # evidence/ 下的执行日志不在清单里（每次运行都会变），只计数不判失败；
    # 其它位置的清单外文件一律算差异，用于抓 __pycache__ / .pytest_cache 之类的污染。
    extras = set(members) - set(expected) - {MANIFEST_REL}
    ignored = sorted(rel for rel in extras if rel.startswith('evidence/'))
    for rel in sorted(extras - set(ignored)):
        mismatched.append((rel, 'unexpected file'))
    print('IGNORED evidence_logs=%d' % len(ignored))
    for rel, why in mismatched:
        print('MISMATCH %s %s' % (rel, why))
    if mismatched:
        print('RESULT: FAIL commit=%s files=%d bytes=%d sha_mismatch=%d' % (
            short, len(expected), bytes_total, len(mismatched)))
        return 1
    if bytes_total != manifest['total_bytes']:
        print('FAIL 总字节不符：%d != %d' % (bytes_total, manifest['total_bytes']))
        print('RESULT: FAIL commit=%s files=%d bytes=%d sha_mismatch=1' % (
            short, len(expected), bytes_total))
        return 1
    print('VERIFIED files=%d bytes=%d' % (len(expected), bytes_total))
    print('RESULT: PASS commit=%s files=%d bytes=%d sha_mismatch=0' % (
        short, len(expected), bytes_total))
    return 0


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='按 verify_manifest.json 校验一次提交（标准库实现）')
    parser.add_argument('--repo', default=os.environ.get('VERIFY_REPO', ''),
                        help='owner/repo，例如 <owner>/<repo>；不写进仓库内容，故需外部传入')
    parser.add_argument('--commit', required=True, help='40 位 commit sha（也接受 7 位以上短 sha？不，需完整 sha）')
    parser.add_argument('--from-file', default='', help='已下载的 tar.gz 路径（离线模式，不联网）')
    parser.add_argument('--timeout', type=int, default=60)
    return parser.parse_args(argv)


def main(argv=None):
    force_utf8_stdio()
    args = parse_args(argv)
    if args.from_file:
        blob = Path(args.from_file).read_bytes()
        print('SOURCE file=%s bytes=%d' % (Path(args.from_file).name, len(blob)))
    else:
        if not args.repo:
            print('FAIL 需要 --repo <owner>/<repo>（或环境变量 VERIFY_REPO），或改用 --from-file')
            print('RESULT: FAIL commit=%s files=0 bytes=0 sha_mismatch=1' % args.commit[:8])
            return 2
        url = CODELOAD % (args.repo, args.commit)
        print('SOURCE url=%s' % url)
        blob = download(url, timeout=args.timeout)
        print('DOWNLOADED bytes=%d' % len(blob))
    return verify(load_members(blob), args.commit)


if __name__ == '__main__':
    sys.exit(main())