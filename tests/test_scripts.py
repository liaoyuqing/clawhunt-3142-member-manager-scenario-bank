# -*- coding: utf-8 -*-
from _proc import run_script, stdout_lines

EXPECTED = {
    'check_bank.py': 'RESULT: PASS questions=30 scenarios=6 per_scene=5 fields_ok=30 csv_json_equal=1 rubrics=6 rubrics_dims=4 rubrics_levels=5 rounds_ok=30 rounds_min=3 rounds_max=5 types=single=18 multi=6 judge=6',
    'check_fiction.py': 'RESULT: PASS scanned=30 outside_whitelist=0 hits=0',
}


def run_script_lines(name):
    proc = run_script(name)
    assert proc.returncode == 0, '%s 失败 rc=%r stdout=%r stderr=%r' % (name, proc.returncode, proc.stdout, proc.stderr)
    return stdout_lines(proc)


def test_check_bank_last_line():
    lines = run_script_lines('check_bank.py')
    assert lines[-1] == EXPECTED['check_bank.py']


def test_check_fiction_last_line():
    lines = run_script_lines('check_fiction.py')
    assert lines[-1] == EXPECTED['check_fiction.py']


def test_check_content_safety_last_line():
    lines = run_script_lines('check_content_safety.py')
    assert lines[-1].startswith('RESULT: PASS files=')
    assert lines[-1].endswith('hits=0')