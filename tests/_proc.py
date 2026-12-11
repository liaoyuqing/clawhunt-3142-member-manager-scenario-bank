# -*- coding: utf-8 -*-
"""子进程调用 helper：显式固定子进程的 stdio 编码，不依赖调用方环境变量。"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'


def _child_env(clean_env=False):
    env = dict(os.environ)
    if clean_env:
        env.pop('PYTHONIOENCODING', None)
        env.pop('PYTHONUTF8', None)
    else:
        env['PYTHONIOENCODING'] = 'utf-8'
    return env


def run_script(name, args=None, clean_env=False, as_bytes=False):
    """跑 scripts/<name>：默认强制子进程 PYTHONIOENCODING=utf-8 并按 utf-8 解码。

    clean_env=True 时反而把 PYTHONIOENCODING / PYTHONUTF8 从环境里摘掉，
    用于回归「脚本自身必须输出 UTF-8」，杜绝靠调用方环境蒙混过关。
    as_bytes=True 时返回原始字节（调用方自行严格解码），不做 pre-decode。
    """
    cmd = [sys.executable, str(SCRIPTS / name)] + list(args or [])
    kwargs = {'cwd': str(ROOT), 'capture_output': True, 'env': _child_env(clean_env)}
    if not as_bytes:
        kwargs.update(text=True, encoding='utf-8', errors='replace')
    proc = subprocess.run(cmd, **kwargs)
    if proc.stdout is None or proc.stderr is None:
        raise AssertionError('子进程未返回可解码输出：cmd=%r rc=%r stderr=%r' % (cmd, proc.returncode, proc.stderr))
    return proc


def stdout_lines(proc):
    return [line for line in proc.stdout.splitlines() if line.strip()]