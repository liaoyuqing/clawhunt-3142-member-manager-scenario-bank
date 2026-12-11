#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""结构自检：题量、场景分布、字段完整性、答案合法性、CSV 与 JSON 等价、评分表结构。

末行固定为 RESULT 行，供流水线与评审机读。
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

import bank_data as bd  # noqa: E402

EXPECTED_QUESTIONS = 30
EXPECTED_SCENARIOS = 6
EXPECTED_PER_SCENE = 5
EXPECTED_RUBRICS = 6
EXPECTED_DIMS = 4
EXPECTED_LEVELS = 5
REQUIRED_SCENE_NAMES = ['首次到访', '续约犹豫', '敏感需求', '对接引荐', '投诉处理', '背书边界']

CSV_PATH = ROOT / 'question-bank.csv'
JSON_PATH = ROOT / 'question-bank.json'
RUBRIC_DIR = ROOT / 'rubrics'


def force_utf8_stdio():
    """把标准输出固定为 UTF-8：脚本常被父进程以管道调用，
    输出编码不能跟随调用方控制台（Windows 默认 cp936 会让父进程按 utf-8 解码失败）。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            try:
                stream.reconfigure(encoding='utf-8', errors='replace')
            except (ValueError, OSError):
                pass

RUBRIC_NAME_RE = re.compile(r'^### 维度(\d+)：(.+)（权重 (\d+)）$')
LEVEL_ROW_RE = re.compile(r'^\| (\d) \| (.+) \|$')

problems = []


def fail(msg):
    problems.append(msg)
    print('FAIL ' + msg)


def load_json():
    with JSON_PATH.open('r', encoding='utf-8') as fh:
        return json.load(fh)


def load_csv():
    with CSV_PATH.open('r', encoding='utf-8-sig', newline='') as fh:
        return list(csv.DictReader(fh))


def parse_dialogue(cell):
    turns = []
    for chunk in cell.split('||'):
        speaker, _, line = chunk.partition('：')
        turns.append({'speaker': speaker, 'line': line})
    return turns


def parse_options(cell):
    opts = []
    for chunk in cell.split('||'):
        key, _, text = chunk.partition('|')
        opts.append({'key': key, 'text': text})
    return opts


def check_counts(questions, scenarios):
    total = len(questions)
    if total != EXPECTED_QUESTIONS:
        fail('AC1 题数 %d，期望 %d' % (total, EXPECTED_QUESTIONS))
    if len(scenarios) != EXPECTED_SCENARIOS:
        fail('AC1 场景数 %d，期望 %d' % (len(scenarios), EXPECTED_SCENARIOS))
    names = [s['name'] for s in scenarios]
    if sorted(names) != sorted(REQUIRED_SCENE_NAMES):
        fail('AC1 场景名称不匹配：%s' % '、'.join(names))
    by_scene = {}
    for q in questions:
        by_scene[q['scenario_id']] = by_scene.get(q['scenario_id'], 0) + 1
    for sid in sorted(by_scene):
        if by_scene[sid] != EXPECTED_PER_SCENE:
            fail('AC1 场景 %s 题数 %d，期望 %d' % (sid, by_scene[sid], EXPECTED_PER_SCENE))
    if len(by_scene) != EXPECTED_SCENARIOS:
        fail('AC1 实际覆盖场景数 %d' % len(by_scene))
    detail = ' '.join('%s=%d' % (sid, by_scene[sid]) for sid in sorted(by_scene))
    print('AC1 TOTAL questions=%d expected=%d' % (total, EXPECTED_QUESTIONS))
    print('AC1 SCENARIOS %s' % detail)
    return by_scene


def check_fields(questions, scenarios):
    scene_dims = {s['id']: set(s['dimensions']) for s in scenarios}
    required = ['answer', 'explanation', 'dimension', 'rule', 'difficulty', 'stem', 'question', 'question_type']
    ok = 0
    difficulties = set()
    dims_seen = set()
    for q in questions:
        bad = [k for k in required if not str(q.get(k, '')).strip()]
        rounds = len(q.get('dialogue') or [])
        if rounds < 3 or rounds > 6:
            bad.append('dialogue_rounds=%d' % rounds)
        if len(q.get('options') or []) < 2:
            bad.append('options<2')
        for turn in q.get('dialogue') or []:
            if not turn.get('speaker') or not turn.get('line'):
                bad.append('dialogue 空字段')
        if q.get('dimension') not in scene_dims.get(q.get('scenario_id'), set()):
            bad.append('dimension 不属于该场景：%s' % q.get('dimension'))
        if bad:
            fail('AC2 %s 字段问题：%s' % (q.get('qid'), ','.join(bad)))
        else:
            ok += 1
        difficulties.add(q.get('difficulty'))
        dims_seen.add(q.get('dimension'))
    print('AC2 FIELDS ok=%d/%d difficulties=%s dimensions_used=%d' % (
        ok, len(questions), '/'.join(sorted(difficulties)), len(dims_seen)))
    return ok


def check_answers(questions):
    legal_types = {'single', 'multi', 'judge'}
    ok = 0
    type_count = {}
    for q in questions:
        qtype = q.get('question_type')
        keys = [o['key'] for o in q.get('options') or []]
        answer = (q.get('answer') or '').strip()
        tokens = answer.split(',') if answer else []
        type_count[qtype] = type_count.get(qtype, 0) + 1
        bad = []
        if qtype not in legal_types:
            bad.append('未知题型 %s' % qtype)
        if not answer:
            bad.append('答案为空')
        if any(t not in keys for t in tokens):
            bad.append('答案不在选项内')
        if qtype in ('single', 'judge') and len(tokens) != 1:
            bad.append('%s 应恰好一个答案' % qtype)
        if qtype == 'multi' and len(tokens) < 2:
            bad.append('multi 至少两个答案')
        if qtype == 'multi' and tokens != sorted(tokens):
            bad.append('multi 答案未按字母序')
        if bad:
            fail('AC2 %s 答案问题：%s' % (q.get('qid'), ','.join(bad)))
        else:
            ok += 1
    print('AC2 ANSWER legal=%d/%d types=%s' % (
        ok, len(questions), ' '.join('%s=%d' % (k, type_count[k]) for k in sorted(type_count))))
    return ok, type_count


def check_dialogue_rounds(questions):
    """每题对话必须是 3–6 轮，且至少 2 个不同说话人（防止凑行数）。"""
    ok = 0
    lengths = []
    for q in questions:
        turns = q.get('dialogue') or []
        count = len(turns)
        lengths.append(count)
        speakers = {t.get('speaker') for t in turns if t.get('speaker')}
        bad = []
        if count < 3 or count > 6:
            bad.append('对话 %d 轮，越界 3–6' % count)
        if len(speakers) < 2:
            bad.append('说话人不足 2 个：%s' % '/'.join(sorted(speakers)))
        if bad:
            fail('AC2 %s %s' % (q.get('qid'), '；'.join(bad)))
        else:
            ok += 1
    print('AC2 ROUNDS ok=%d/%d min=%d max=%d' % (
        ok, len(questions), min(lengths), max(lengths)))
    return ok, min(lengths), max(lengths)


def check_csv_json(questions, rows):
    if len(rows) != len(questions):
        fail('AC2 CSV 行数 %d 与 JSON 题数 %d 不等' % (len(rows), len(questions)))
        return 0
    equal = 0
    for q, row in zip(questions, rows):
        csv_obj = {
            'qid': row['qid'],
            'scenario_id': row['scenario_id'],
            'scenario_name': row['scenario_name'],
            'stem': row['stem'],
            'dialogue': parse_dialogue(row['dialogue']),
            'question_type': row['question_type'],
            'question': row['question'],
            'options': parse_options(row['options']),
            'answer': row['answer'],
            'explanation': row['explanation'],
            'dimension': row['dimension'],
            'rule': row['rule'],
            'difficulty': row['difficulty'],
            'companies': [x for x in row['companies'].split(';') if x],
            'persons': [x for x in row['persons'].split(';') if x],
        }
        json_obj = {
            'qid': q['qid'],
            'scenario_id': q['scenario_id'],
            'scenario_name': q['scenario_name'],
            'stem': q['stem'],
            'dialogue': q['dialogue'],
            'question_type': q['question_type'],
            'question': q['question'],
            'options': q['options'],
            'answer': q['answer'],
            'explanation': q['explanation'],
            'dimension': q['dimension'],
            'rule': q['rule'],
            'difficulty': q['difficulty'],
            'companies': q['fictional_entities']['companies'],
            'persons': q['fictional_entities']['persons'],
        }
        if row['dialogue_rounds'] != str(len(json_obj['dialogue'])):
            fail('AC2 %s dialogue_rounds 与对话条数不符' % q['qid'])
            continue
        if csv_obj != json_obj:
            diff = [k for k in json_obj if csv_obj.get(k) != json_obj[k]]
            fail('AC2 %s CSV 与 JSON 不等：%s' % (q['qid'], ','.join(diff)))
        else:
            equal += 1
    print('AC2 CSV_JSON_EQUAL %d/%d' % (equal, len(questions)))
    return equal


def check_rubrics():
    files = sorted(RUBRIC_DIR.glob('*.md'))
    if len(files) != EXPECTED_RUBRICS:
        fail('AC3 评分表文件数 %d，期望 %d' % (len(files), EXPECTED_RUBRICS))
        return 0, 0, 0
    seen_scenarios = []
    dims_min = 99
    levels_min = 99
    for path in files:
        text = path.read_text(encoding='utf-8')
        m = re.search(r'^- 场景编号：(S\d+)$', text, re.M)
        if not m:
            fail('AC3 %s 缺场景编号行' % path.name)
        else:
            seen_scenarios.append(m.group(1))
        lines = text.splitlines()
        dims = []
        current = None
        levels = {}
        for line in lines:
            header = RUBRIC_NAME_RE.match(line)
            if header:
                if current is not None:
                    dims.append((current, levels))
                current = (header.group(2), int(header.group(3)))
                levels = {}
                continue
            row = LEVEL_ROW_RE.match(line)
            if row and current is not None:
                levels[row.group(1)] = row.group(2).strip()
        if current is not None:
            dims.append((current, levels))
        if len(dims) != EXPECTED_DIMS:
            fail('AC3 %s 维度数 %d，期望 %d' % (path.name, len(dims), EXPECTED_DIMS))
            continue
        weight_sum = sum(d[0][1] for d in dims)
        if weight_sum != 100:
            fail('AC3 %s 权重合计 %d，期望 100' % (path.name, weight_sum))
        dims_min = min(dims_min, len(dims))
        for (name, _weight), level_map in dims:
            if sorted(level_map) != ['1', '2', '3', '4', '5']:
                fail('AC3 %s 维度 %s 分值不全：%s' % (path.name, name, ','.join(sorted(level_map))))
            if len(set(level_map.values())) != 5:
                fail('AC3 %s 维度 %s 行为描述有重复' % (path.name, name))
            levels_min = min(levels_min, len(level_map))
    if len(set(seen_scenarios)) != EXPECTED_RUBRICS:
        fail('AC3 评分表未覆盖 6 个场景：%s' % ','.join(seen_scenarios))
    print('AC3 RUBRICS files=%d dims=%d levels=%d weights=100' % (
        len(files), dims_min, levels_min))
    return len(files), dims_min, levels_min


def run():
    force_utf8_stdio()
    if not CSV_PATH.exists() or not JSON_PATH.exists():
        print('FAIL 缺少 question-bank.csv 或 question-bank.json，请先运行 scripts/build_bank.py')
        print('RESULT: FAIL reason=missing_bank_files')
        return 1
    payload = load_json()
    questions = payload['questions']
    scenarios = payload['scenarios']
    rows = load_csv()
    check_counts(questions, scenarios)
    fields_ok = check_fields(questions, scenarios)
    answers_ok, type_count = check_answers(questions)
    rounds_ok, rounds_min, rounds_max = check_dialogue_rounds(questions)
    equal = check_csv_json(questions, rows)
    rubrics, dims, levels = check_rubrics()
    csv_json_equal = 1 if equal == len(questions) else 0
    if problems:
        print('RESULT: FAIL problems=%d first=%s' % (len(problems), problems[0]))
        return 1
    print('RESULT: PASS questions=%d scenarios=%d per_scene=%d fields_ok=%d csv_json_equal=%d rubrics=%d rubrics_dims=%d rubrics_levels=%d rounds_ok=%d rounds_min=%d rounds_max=%d types=single=%d multi=%d judge=%d' % (
        len(questions), len(scenarios), EXPECTED_PER_SCENE, min(fields_ok, answers_ok),
        csv_json_equal, rubrics, dims, levels, rounds_ok, rounds_min, rounds_max,
        type_count.get('single', 0), type_count.get('multi', 0), type_count.get('judge', 0)))
    return 0


if __name__ == '__main__':
    sys.exit(run())
