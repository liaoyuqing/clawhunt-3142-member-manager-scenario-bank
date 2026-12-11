# -*- coding: utf-8 -*-
import json
from pathlib import Path

import pytest

import bank_data as bd

ROOT = Path(__file__).resolve().parents[1]

LEGAL_FORMS = ['公司', '集团', '事务所', '银行', '基金', '研究院', '大学']


@pytest.fixture(scope='module')
def questions():
    data = json.loads((ROOT / 'question-bank.json').read_text(encoding='utf-8'))
    return data['questions']


def question_text(q):
    parts = [q['stem'], q['question'], q['explanation']]
    parts.extend(t['speaker'] + t['line'] for t in q['dialogue'])
    parts.extend(o['key'] + o['text'] for o in q['options'])
    return ''.join(parts)


def test_roster_is_sized(questions):
    assert len(bd.COMPANY_NAMES) >= 20
    assert len(bd.PERSON_NAMES) >= 20
    assert len(set(bd.COMPANY_NAMES)) == len(bd.COMPANY_NAMES)
    assert len(set(bd.PERSON_NAMES)) == len(bd.PERSON_NAMES)


def test_declared_entities_inside_whitelist(questions):
    companies = set(bd.COMPANY_NAMES)
    persons = set(bd.PERSON_NAMES)
    for q in questions:
        for name in q['fictional_entities']['companies']:
            assert name in companies, '%s %s' % (q['qid'], name)
        for name in q['fictional_entities']['persons']:
            assert name in persons, '%s %s' % (q['qid'], name)
        assert q['fictional_entities']['companies'], q['qid']
        assert q['fictional_entities']['persons'], q['qid']


def test_declared_entities_appear_in_text(questions):
    for q in questions:
        text = question_text(q)
        for name in q['fictional_entities']['companies'] + q['fictional_entities']['persons']:
            assert name in text, '%s 声明了 %s 但正文没有' % (q['qid'], name)


def test_no_real_brand(questions):
    for q in questions:
        text = question_text(q)
        for name in bd.REAL_NAME_BLACKLIST:
            assert name not in text, '%s 命中真实名称 %s' % (q['qid'], name)


def test_every_roster_mention_is_declared(questions):
    for q in questions:
        text = question_text(q)
        declared = set(q['fictional_entities']['companies']) | set(q['fictional_entities']['persons'])
        for name in list(bd.COMPANY_NAMES) + list(bd.PERSON_NAMES):
            if name in text:
                assert name in declared, '%s 出现 %s 但未申报' % (q['qid'], name)


def test_no_generic_legal_form_words(questions):
    for q in questions:
        text = question_text(q)
        for word in LEGAL_FORMS:
            assert word not in text, '%s 出现通用法人后缀词 %s' % (q['qid'], word)


def test_sample_of_ten_is_inside_whitelist(questions):
    import random
    sample = random.Random(3142).sample(questions, 10)
    companies = set(bd.COMPANY_NAMES)
    persons = set(bd.PERSON_NAMES)
    for q in sample:
        assert set(q['fictional_entities']['companies']) <= companies
        assert set(q['fictional_entities']['persons']) <= persons