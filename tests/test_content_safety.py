# -*- coding: utf-8 -*-
from _proc import run_script, stdout_lines


def test_content_safety_script_passes():
    proc = run_script('check_content_safety.py')
    assert proc.returncode == 0, 'rc=%r stdout=%r stderr=%r' % (proc.returncode, proc.stdout, proc.stderr)
    lines = stdout_lines(proc)
    assert lines[-1].startswith('RESULT: PASS files=')
    assert lines[-1].endswith('hits=0')