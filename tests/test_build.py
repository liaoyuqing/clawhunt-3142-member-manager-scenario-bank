# -*- coding: utf-8 -*-
import hashlib

from _proc import run_script, stdout_lines
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ['question-bank.csv', 'question-bank.json']


def digest(paths):
    return {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in paths}


def build():
    proc = run_script('build_bank.py')
    assert proc.returncode == 0, 'build 失败 rc=%r stdout=%r stderr=%r' % (proc.returncode, proc.stdout, proc.stderr)
    lines = stdout_lines(proc)
    assert lines[-1] == 'BUILD OK'
    return lines


def test_build_is_idempotent():
    build()
    first = digest(OUTPUTS)
    build()
    second = digest(OUTPUTS)
    assert first == second


def test_build_reports_counts():
    lines = build()
    assert 'BUILD questions=30 csv_rows=30 json_questions=30 scenarios=6' in lines
    assert any(line.startswith('BUILD rubrics=6 files=') for line in lines)