# -*- coding: utf-8 -*-
"""回归：脚本的 stdout 必须是 UTF-8，且与父进程是否设置 PYTHONIOENCODING 无关。

背景：脚本此前按调用方控制台编码（Windows 默认 cp936）写 stdout，父进程按 utf-8 解码
就会拿到 UnicodeDecodeError -> stdout 为 None -> 测试全红。这三条用例把「干净环境」
（显式移除 PYTHONIOENCODING / PYTHONUTF8）作为前提，脚本侧的 force_utf8_stdio() 才有效。
"""
from _proc import run_script, stdout_lines


def test_check_bank_stdout_is_utf8_without_env():
    proc = run_script('check_bank.py', clean_env=True, as_bytes=True)
    assert proc.returncode == 0, 'rc=%r stderr=%r' % (proc.returncode, proc.stderr)
    text = proc.stdout.decode('utf-8')  # 严格解码：非 UTF-8 立即抛错
    assert 'RESULT: PASS questions=30' in text


def test_build_keeps_chinese_without_env():
    proc = run_script('build_bank.py', clean_env=True, as_bytes=True)
    assert proc.returncode == 0, 'rc=%r stderr=%r' % (proc.returncode, proc.stderr)
    text = proc.stdout.decode('utf-8')
    assert '首次到访' in text
    assert '续约犹豫' in text


def test_fiction_summary_without_env():
    proc = run_script('check_fiction.py', clean_env=True)
    assert proc.returncode == 0, 'rc=%r stderr=%r' % (proc.returncode, proc.stderr)
    assert stdout_lines(proc)[-1].startswith('RESULT: PASS scanned=30')