# -*- coding: utf-8 -*-
"""回归：check_bank.py 必须逐题断言对话 3–6 轮，且至少 2 个不同说话人。"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IGNORE = shutil.ignore_patterns('.git', '__pycache__', '.pytest_cache')


def copy_repo(tmp_path):
    dst = tmp_path / 'bank'
    shutil.copytree(ROOT, dst, ignore=IGNORE)
    return dst


def mutate_questions(repo, mutate):
    path = repo / 'question-bank.json'
    doc = json.loads(path.read_text(encoding='utf-8'))
    mutate(doc['questions'])
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def run_check_bank(repo):
    env = dict(os.environ)
    env['PYTHONIOENCODING'] = 'utf-8'
    return subprocess.run(
        [sys.executable, 'scripts/check_bank.py'],
        cwd=str(repo), capture_output=True, text=True,
        encoding='utf-8', errors='replace', env=env,
    )


def test_normal_bank_passes():
    proc = run_check_bank(ROOT)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert 'rounds_ok=30 rounds_min=3 rounds_max=5' in proc.stdout
    assert 'AC2 ROUNDS ok=30/30' in proc.stdout


def test_two_round_dialogue_fails(tmp_path):
    repo = copy_repo(tmp_path)
    mutate_questions(repo, lambda qs: qs[0].__setitem__('dialogue', qs[0]['dialogue'][:2]))
    proc = run_check_bank(repo)
    assert proc.returncode == 1
    assert '对话 2 轮，越界 3–6' in proc.stdout


def test_seven_round_dialogue_fails(tmp_path):
    repo = copy_repo(tmp_path)

    def pad(qs):
        q = qs[0]
        while len(q['dialogue']) < 7:
            q['dialogue'].append({'speaker': '高维', 'line': '再补充一句（人为凑轮数）'})

    mutate_questions(repo, pad)
    proc = run_check_bank(repo)
    assert proc.returncode == 1
    assert '对话 7 轮，越界 3–6' in proc.stdout


def test_single_speaker_fails(tmp_path):
    repo = copy_repo(tmp_path)

    def flatten(qs):
        for turn in qs[0]['dialogue']:
            turn['speaker'] = '会员经理 陈砚'

    mutate_questions(repo, flatten)
    proc = run_check_bank(repo)
    assert proc.returncode == 1
    assert '说话人不足 2 个' in proc.stdout