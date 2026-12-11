#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从单一数据源生成题库 CSV、题库 JSON、6 份对练评分表与虚构名册文档。

用法：python scripts/build_bank.py
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))


def force_utf8_stdio():
    """把标准输出固定为 UTF-8：脚本常被父进程以管道调用，
    输出编码不能跟随调用方控制台（Windows 默认 cp936 会让父进程按 utf-8 解码失败）。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            try:
                stream.reconfigure(encoding='utf-8', errors='replace')
            except (ValueError, OSError):
                pass

import bank_data as bd  # noqa: E402

DIALOGUE_SEP = '||'
OPTION_SEP = '||'
OPTION_INNER = '|'

CSV_HEADER = [
    'qid',
    'scenario_id',
    'scenario_name',
    'stem',
    'dialogue',
    'dialogue_rounds',
    'question_type',
    'question',
    'options',
    'answer',
    'explanation',
    'dimension',
    'rule',
    'difficulty',
    'companies',
    'persons',
]

RUBRIC_FILES = {
    'S1': 'S1-first-visit.md',
    'S2': 'S2-renewal.md',
    'S3': 'S3-sensitive.md',
    'S4': 'S4-referral.md',
    'S5': 'S5-complaint.md',
    'S6': 'S6-endorsement.md',
}


def check_markup(text, where):
    if OPTION_INNER in text:
        raise SystemExit('字段含保留分隔符 %s：%s' % (OPTION_INNER, where))
    if DIALOGUE_SEP in text:
        raise SystemExit('字段含保留分隔符 %s：%s' % (DIALOGUE_SEP, where))


def dialogue_cell(dialogue):
    parts = []
    for turn in dialogue:
        check_markup(turn['speaker'], 'speaker')
        check_markup(turn['line'], 'line')
        parts.append('%s：%s' % (turn['speaker'], turn['line']))
    return DIALOGUE_SEP.join(parts)


def options_cell(options):
    parts = []
    for opt in options:
        check_markup(opt['text'], 'option')
        parts.append('%s%s%s' % (opt['key'], OPTION_INNER, opt['text']))
    return OPTION_SEP.join(parts)


def parse_dialogue(cell):
    turns = []
    for chunk in cell.split(DIALOGUE_SEP):
        speaker, _, line = chunk.partition('：')
        turns.append({'speaker': speaker, 'line': line})
    return turns


def parse_options(cell):
    opts = []
    for chunk in cell.split(OPTION_SEP):
        key, _, text = chunk.partition(OPTION_INNER)
        opts.append({'key': key, 'text': text})
    return opts


def strip_entities(q, with_entities):
    body = {
        'qid': q['qid'],
        'scenario_id': q['scenario_id'],
        'scenario_name': bd.scenario_name(q['scenario_id']),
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
    }
    if with_entities:
        body['fictional_entities'] = {
            'companies': q['companies'],
            'persons': q['persons'],
        }
    return body


def build_csv(path):
    rows = []
    for q in bd.QUESTIONS:
        rows.append({
            'qid': q['qid'],
            'scenario_id': q['scenario_id'],
            'scenario_name': bd.scenario_name(q['scenario_id']),
            'stem': q['stem'],
            'dialogue': dialogue_cell(q['dialogue']),
            'dialogue_rounds': str(len(q['dialogue'])),
            'question_type': q['question_type'],
            'question': q['question'],
            'options': options_cell(q['options']),
            'answer': q['answer'],
            'explanation': q['explanation'],
            'dimension': q['dimension'],
            'rule': q['rule'],
            'difficulty': q['difficulty'],
            'companies': ';'.join(q['companies']),
            'persons': ';'.join(q['persons']),
        })
    with path.open('w', encoding='utf-8-sig', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_HEADER, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def build_json(path):
    payload = {
        'schema': 'member-manager-scenario-bank/1.0',
        'generated_by': 'scripts/build_bank.py',
        'source_of_truth': 'src/data/*.json',
        'counts': {
            'questions': len(bd.QUESTIONS),
            'scenarios': len(bd.SCENARIOS),
            'per_scene': len(bd.QUESTIONS) // len(bd.SCENARIOS),
            'rubrics': len(bd.RUBRICS),
            'rubric_dimensions': len(bd.RUBRICS[0]['dimensions']),
            'rubric_levels': len(bd.RUBRICS[0]['dimensions'][0]['levels']),
        },
        'dimensions': bd.DIMENSIONS,
        'answer_convention': {
            'single': '单个选项字母，如 B',
            'multi': '多个选项字母，按字母升序，逗号分隔，如 A,C',
            'judge': '单个选项字母，选项为是否合规的两种判断',
        },
        'scenarios': bd.SCENARIOS,
        'questions': [strip_entities(q, True) for q in bd.QUESTIONS],
    }
    with path.open('w', encoding='utf-8', newline='\n') as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write('\n')
    return len(payload['questions'])


def build_rubrics(outdir):
    outdir.mkdir(parents=True, exist_ok=True)
    written = []
    for rubric in bd.RUBRICS:
        sid = rubric['scenario_id']
        name = RUBRIC_FILES[sid]
        lines = []
        lines.append('# %s' % rubric['title'])
        lines.append('')
        lines.append('- 场景编号：%s' % sid)
        lines.append('- 会员画像：%s' % rubric['profile'])
        lines.append('- 评分制：每个维度 1–5 分整数打分，1 分最低、5 分最高；权重合计 100')
        lines.append('- 用法：带教在每轮对练后逐维打分，并在备注里抄下触发该分数的原话')
        lines.append('')
        lines.append('## 评分维度总览')
        lines.append('')
        lines.append('| 维度 | 权重 | 1 分锚点 | 5 分锚点 |')
        lines.append('| --- | --- | --- | --- |')
        for dim in rubric['dimensions']:
            lines.append('| %s | %s | %s | %s |' % (
                dim['name'], dim['weight'], dim['levels']['1'], dim['levels']['5']))
        lines.append('')
        lines.append('## 逐维度行为描述')
        lines.append('')
        for idx, dim in enumerate(rubric['dimensions'], start=1):
            lines.append('### 维度%d：%s（权重 %s）' % (idx, dim['name'], dim['weight']))
            lines.append('')
            lines.append('| 分值 | 行为描述 |')
            lines.append('| --- | --- |')
            for level in ['1', '2', '3', '4', '5']:
                lines.append('| %s | %s |' % (level, dim['levels'][level]))
            lines.append('')
        lines.append('## 总分换算')
        lines.append('')
        lines.append('加权总分 = Σ（维度得分 × 权重）÷ 5，满分 100。低于 60 分建议重练同一场景。')
        lines.append('')
        target = outdir / name
        with target.open('w', encoding='utf-8', newline='\n') as fh:
            fh.write('\n'.join(lines))
        written.append(name)
    return written


def build_roster_doc(path):
    lines = []
    lines.append('# 虚构名册')
    lines.append('')
    lines.append('本题库出现的全部企业名与人名均出自下表，均为虚构，与任何真实机构、真实个人无关。')
    lines.append('名册用于抽查核对：题库正文里出现的机构与人名必须在本表内。')
    lines.append('')
    lines.append('## 企业（%d 家）' % len(bd.COMPANIES))
    lines.append('')
    lines.append('| 企业名 | 行业 | 说明 |')
    lines.append('| --- | --- | --- |')
    for item in bd.ROSTER['companies']:
        lines.append('| %s | %s | %s |' % (item['name'], item['industry'], item['note']))
    lines.append('')
    lines.append('## 人物（%d 人）' % len(bd.PERSONS))
    lines.append('')
    lines.append('| 人名 | 身份 | 说明 |')
    lines.append('| --- | --- | --- |')
    for item in bd.ROSTER['persons']:
        lines.append('| %s | %s | %s |' % (item['name'], item['role'], item['note']))
    lines.append('')
    lines.append('## 命名规则')
    lines.append('')
    lines.append('企业名取自地理与自然意象的组合（星、澜、屿、岫、沧等）加行业后缀；人名取自常见字的不常见组合。')
    lines.append('两份清单都不对应任何真实登记主体或自然人；如与真实名称偶然重合，纯属巧合，不代表指向。')
    lines.append('')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n'.join(lines))


def main():
    force_utf8_stdio()
    csv_path = ROOT / 'question-bank.csv'
    json_path = ROOT / 'question-bank.json'
    n_csv = build_csv(csv_path)
    n_json = build_json(json_path)
    rubrics = build_rubrics(ROOT / 'rubrics')
    build_roster_doc(ROOT / 'docs' / 'fictional-roster.md')
    by_scene = bd.questions_by_scenario()
    print('BUILD questions=%d csv_rows=%d json_questions=%d scenarios=%d' % (
        len(bd.QUESTIONS), n_csv, n_json, len(bd.SCENARIOS)))
    for sid in sorted(by_scene):
        print('BUILD scenario=%s name=%s questions=%d' % (
            sid, bd.scenario_name(sid), len(by_scene[sid])))
    print('BUILD rubrics=%d files=%s' % (len(rubrics), ','.join(rubrics)))
    print('BUILD csv_bytes=%d json_bytes=%d' % (csv_path.stat().st_size, json_path.stat().st_size))
    print('BUILD OK')


if __name__ == '__main__':
    main()
