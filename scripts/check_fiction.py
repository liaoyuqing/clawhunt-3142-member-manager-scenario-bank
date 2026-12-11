#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""虚构性与名册一致性自检：默认**全量扫描全部题目**，不抽样（30 题全扫是毫秒级）。

四类判定：
1. 每题申报的企业与人物必须全部落在虚构名册（白名单）内；
2. 申报的实体必须真的出现在题干、对话、选项或解析文本中；
3. 正文里出现的名册名称必须被该题申报（防止漏报）；
4. 全库不得命中真实品牌黑名单，也不得出现通用法人后缀词。

用法：
    python scripts/check_fiction.py             # 验收口径：全量扫描 30 题
    python scripts/check_fiction.py --sample 5  # 调试：固定种子随机抽 5 题
末行固定为 RESULT 行。
"""
import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

import bank_data as bd  # noqa: E402

SAMPLE_SEED = 3142

BLACKLIST = bd.REAL_NAME_BLACKLIST
ROSTER_COMPANIES = set(bd.COMPANY_NAMES)
ROSTER_PERSONS = set(bd.PERSON_NAMES)

# 名册企业一律用行业词命名（科技/智能/数据…），不使用通用法人后缀；
# 因此题库正文里出现这些词，就意味着混进了名册外的机构表述。
LEGAL_FORMS = ['公司', '集团', '事务所', '银行', '基金', '研究院', '大学']

problems = []


def force_utf8_stdio():
    """把标准输出固定为 UTF-8：脚本常被父进程以管道调用，
    输出编码不能跟随调用方控制台（Windows 默认 cp936 会让父进程按 utf-8 解码失败）。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            try:
                stream.reconfigure(encoding='utf-8', errors='replace')
            except (ValueError, OSError):
                pass


def fail(msg):
    problems.append(msg)
    print('FAIL ' + msg)


def question_text(q):
    parts = [q['stem'], q['question'], q['explanation']]
    parts.extend(t['speaker'] + t['line'] for t in q['dialogue'])
    parts.extend(o['key'] + o['text'] for o in q['options'])
    return ''.join(parts)


def load_questions():
    path = ROOT / 'question-bank.json'
    if not path.exists():
        print('FAIL 缺少 question-bank.json，请先运行 scripts/build_bank.py')
        print('RESULT: FAIL reason=missing_bank_json')
        sys.exit(1)
    with path.open('r', encoding='utf-8') as fh:
        return json.load(fh)['questions']


def check_questions(questions):
    outside = 0
    for q in questions:
        text = question_text(q)
        entities = q['fictional_entities']
        companies = entities['companies']
        persons = entities['persons']
        if not companies or not persons:
            fail('%s 未声明虚构企业与人物' % q['qid'])
            outside += 1
        for name in companies:
            if name not in ROSTER_COMPANIES:
                fail('%s 企业不在白名单：%s' % (q['qid'], name))
                outside += 1
            if name not in text:
                fail('%s 声明的企业未出现在正文：%s' % (q['qid'], name))
        for name in persons:
            if name not in ROSTER_PERSONS:
                fail('%s 人物不在白名单：%s' % (q['qid'], name))
                outside += 1
            if name not in text:
                fail('%s 声明的人物未出现在正文：%s' % (q['qid'], name))
        print('SCAN %s scenario=%s companies=%s persons=%s ok' % (
            q['qid'], q['scenario_id'], '/'.join(companies), '/'.join(persons)))
    print('SCANNED questions=%d' % len(questions))
    return outside


def check_blacklist(questions):
    hits = 0
    for q in questions:
        text = question_text(q)
        for name in BLACKLIST:
            if name in text:
                fail('真实名称命中：%s 出现在 %s' % (name, q['qid']))
                hits += 1
    print('BLACKLIST checked=%d hits=%d' % (len(BLACKLIST), hits))
    return hits


def check_coverage(questions):
    """名册里出现过的企业/人物，必须在该题的 fictional_entities 里申报。"""
    undeclared = 0
    for q in questions:
        text = question_text(q)
        declared_c = set(q['fictional_entities']['companies'])
        declared_p = set(q['fictional_entities']['persons'])
        for name in ROSTER_COMPANIES:
            if name in text and name not in declared_c:
                fail('%s 出现名册企业但未申报：%s' % (q['qid'], name))
                undeclared += 1
        for name in ROSTER_PERSONS:
            if name in text and name not in declared_p:
                fail('%s 出现名册人物但未申报：%s' % (q['qid'], name))
                undeclared += 1
    print('COVERAGE undeclared=%d' % undeclared)
    return undeclared


def check_legal_forms(questions):
    """正文不得出现通用法人后缀词（公司/集团/事务所/银行/基金/研究院/大学）。

    名册企业一律用行业词命名，出现这些词即说明正文引入了名册外的机构表述，
    或用了「你们公司」这类可替换的泛称。
    """
    undeclared = 0
    for q in questions:
        text = question_text(q)
        for word in LEGAL_FORMS:
            start = text.find(word)
            while start != -1:
                ctx = text[max(0, start - 8):start + len(word) + 4]
                fail('%s 出现通用法人后缀词「%s」（上下文：%s）' % (q['qid'], word, ctx))
                undeclared += 1
                start = text.find(word, start + len(word))
    print('LEGAL_FORMS undeclared=%d' % undeclared)
    return undeclared


def parse_args(argv=None):
    parser = argparse.ArgumentParser(add_help=True, description='虚构性与名册一致性自检（默认全量）')
    parser.add_argument('--sample', type=int, default=0,
                        help='调试用：随机抽 N 题（默认 0 = 全量扫描，验收口径）')
    parser.add_argument('--seed', type=int, default=SAMPLE_SEED, help='抽样随机种子，仅 --sample 生效')
    return parser.parse_args(argv)


def run(argv=None):
    force_utf8_stdio()
    args = parse_args(argv)
    questions = load_questions()
    if args.sample and args.sample < len(questions):
        questions = random.Random(args.seed).sample(questions, args.sample)
        print('MODE sampled n=%d seed=%d' % (args.sample, args.seed))
    else:
        print('MODE full n=%d' % len(questions))
    outside = check_questions(questions)
    hits = check_blacklist(questions)
    undeclared = check_coverage(questions) + check_legal_forms(questions)
    if problems:
        print('RESULT: FAIL scanned=%d outside_whitelist=%d hits=%d undeclared=%d' % (
            len(questions), outside, hits, undeclared))
        return 1
    print('RESULT: PASS scanned=%d outside_whitelist=0 hits=0' % len(questions))
    return 0


if __name__ == '__main__':
    sys.exit(run())