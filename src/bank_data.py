# -*- coding: utf-8 -*-
"""题库数据访问层：单一数据源为 src/data/*.json。"""
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / 'data'


def _load(name):
    with (DATA_DIR / name).open('r', encoding='utf-8') as fh:
        return json.load(fh)


ROSTER = _load('roster.json')
SCENARIO_DOC = _load('scenarios.json')
QUESTION_DOC = _load('questions.json')
RUBRIC_DOC = _load('rubrics.json')

SCENARIOS = SCENARIO_DOC['scenarios']
DIMENSIONS = SCENARIO_DOC['dimensions']
QUESTIONS = QUESTION_DOC['questions']
RUBRICS = RUBRIC_DOC['rubrics']

COMPANIES = ROSTER['companies']
PERSONS = ROSTER['persons']
COMPANY_NAMES = [c['name'] for c in COMPANIES]
PERSON_NAMES = [p['name'] for p in PERSONS]
REAL_NAME_BLACKLIST = ROSTER['real_name_blacklist']

SCENARIO_BY_ID = {s['id']: s for s in SCENARIOS}


def scenario_name(sid):
    return SCENARIO_BY_ID[sid]['name']


def questions_by_scenario():
    out = {}
    for q in QUESTIONS:
        out.setdefault(q['scenario_id'], []).append(q)
    return out
