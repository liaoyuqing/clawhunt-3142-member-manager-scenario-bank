# -*- coding: utf-8 -*-
import csv
import json
import re
from pathlib import Path

import pytest

import bank_data as bd

ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / 'question-bank.json'
CSV_PATH = ROOT / 'question-bank.csv'
RUBRIC_DIR = ROOT / 'rubrics'

REQUIRED_FIELDS = ['stem', 'question', 'answer', 'explanation', 'dimension', 'rule', 'difficulty', 'question_type']
EXPECTED_SCENES = {
    'S1': '首次到访',
    'S2': '续约犹豫',
    'S3': '敏感需求',
    'S4': '对接引荐',
    'S5': '投诉处理',
    'S6': '背书边界',
}


@pytest.fixture(scope='module')
def payload():
    return json.loads(JSON_PATH.read_text(encoding='utf-8'))


@pytest.fixture(scope='module')
def questions(payload):
    return payload['questions']


def test_counts(questions, payload):
    assert len(questions) == 30
    assert len(payload['scenarios']) == 6
    by_scene = {}
    for q in questions:
        by_scene[q['scenario_id']] = by_scene.get(q['scenario_id'], 0) + 1
    assert by_scene == {sid: 5 for sid in EXPECTED_SCENES}


def test_scenario_names(payload):
    got = {s['id']: s['name'] for s in payload['scenarios']}
    assert got == EXPECTED_SCENES


def test_required_fields(questions):
    for q in questions:
        for field in REQUIRED_FIELDS:
            assert str(q.get(field, '')).strip(), '%s 缺 %s' % (q['qid'], field)


def test_dialogue_rounds(questions):
    for q in questions:
        rounds = q['dialogue']
        assert 3 <= len(rounds) <= 6, '%s 对话 %d 轮' % (q['qid'], len(rounds))
        for turn in rounds:
            assert turn['speaker'].strip() and turn['line'].strip()


def test_options_and_answer(questions):
    for q in questions:
        keys = [o['key'] for o in q['options']]
        assert len(keys) >= 2, q['qid']
        assert len(set(keys)) == len(keys), q['qid']
        tokens = q['answer'].split(',')
        assert all(t in keys for t in tokens), q['qid']
        if q['question_type'] == 'multi':
            assert len(tokens) >= 2 and tokens == sorted(tokens), q['qid']
        else:
            assert len(tokens) == 1, q['qid']


def test_dimension_belongs_to_scenario(questions, payload):
    dims = {s['id']: set(s['dimensions']) for s in payload['scenarios']}
    for q in questions:
        assert q['dimension'] in dims[q['scenario_id']], q['qid']


def test_explanation_mentions_dimension_and_rule(questions):
    for q in questions:
        assert len(q['explanation']) >= 60, q['qid']
        assert q['rule'].strip(), q['qid']


def _parse_dialogue(cell):
    out = []
    for chunk in cell.split('||'):
        speaker, _, line = chunk.partition('：')
        out.append({'speaker': speaker, 'line': line})
    return out


def _parse_options(cell):
    out = []
    for chunk in cell.split('||'):
        key, _, text = chunk.partition('|')
        out.append({'key': key, 'text': text})
    return out


def test_csv_json_equivalent(questions):
    with CSV_PATH.open('r', encoding='utf-8-sig', newline='') as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == len(questions)
    for q, row in zip(questions, rows):
        assert row['qid'] == q['qid']
        assert row['stem'] == q['stem']
        assert row['question'] == q['question']
        assert row['answer'] == q['answer']
        assert row['explanation'] == q['explanation']
        assert row['dimension'] == q['dimension']
        assert row['rule'] == q['rule']
        assert row['difficulty'] == q['difficulty']
        assert _parse_dialogue(row['dialogue']) == q['dialogue']
        assert _parse_options(row['options']) == q['options']
        assert row['companies'].split(';') == q['fictional_entities']['companies']
        assert row['persons'].split(';') == q['fictional_entities']['persons']


def test_csv_is_fully_quoted():
    raw = CSV_PATH.read_text(encoding='utf-8-sig').splitlines()
    body = [line for line in raw[1:] if line.strip()]
    assert body
    for line in body:
        assert line.startswith('"') and line.endswith('"')


RUBRIC_NAME_RE = re.compile(r'^### 维度(\d+)：(.+)（权重 (\d+)）$')
LEVEL_ROW_RE = re.compile(r'^\| (\d) \| (.+) \|$')


def test_rubrics_complete():
    paths = sorted(RUBRIC_DIR.glob('*.md'))
    assert len(paths) == 6
    for path in paths:
        text = path.read_text(encoding='utf-8')
        dims = []
        current = None
        levels = {}
        for line in text.splitlines():
            header = RUBRIC_NAME_RE.match(line)
            if header:
                if current:
                    dims.append((current, levels))
                current = (header.group(2), int(header.group(3)))
                levels = {}
                continue
            row = LEVEL_ROW_RE.match(line)
            if row and current is not None:
                levels[row.group(1)] = row.group(2).strip()
        if current:
            dims.append((current, levels))
        assert len(dims) == 4, path.name
        assert sum(cur[1] for cur, _ in dims) == 100, path.name
        for (name, _weight), weights in dims:
            assert sorted(weights) == ['1', '2', '3', '4', '5'], '%s %s' % (path.name, name)
            assert len(set(weights.values())) == 5, '%s %s' % (path.name, name)


def test_rubric_dimensions_are_shared_pool():
    pool = set(bd.DIMENSIONS)
    for path in sorted(RUBRIC_DIR.glob('*.md')):
        text = path.read_text(encoding='utf-8')
        found = {
            match.group(2)
            for match in (RUBRIC_NAME_RE.match(line) for line in text.splitlines())
            if match
        }
        assert found <= pool, path.name