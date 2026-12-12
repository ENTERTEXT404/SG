"""上游校验、手动名单处理与中文运行报告。"""
import json
import os
import re
import sys
from ipaddress import ip_network
from pathlib import Path

from hashlib import sha256
from 上游管理 import metadata, changes
from 变更检查 import compare, confirmation, load_record, manual_report
from 安全检查 import guard
from 整理规则 import TYPES, optimize

MANUAL = Path('RULE-SET/手动规则')
SOURCE = Path('.github/运行记录/上游信息.json')
OUTPUT = Path('RULE-SET/REJECT.list')


def report(message):
    print(message)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as log:
            print(message, file=log)


def validate(rule):
    fields = rule.split(',')
    kind = fields[0]
    if kind not in TYPES or len(fields) < 2:
        raise ValueError('规则类型或分隔符错误')
    value = fields[1]
    if not value or not value.isprintable() or re.search(r'[\s=><`]', value):
        raise ValueError('匹配内容为空或含非法字符')
    if kind.startswith('IP-'):
        if fields[2:] not in ([], ['no-resolve']):
            raise ValueError('IP 规则只允许附加 no-resolve')
        try:
            net = ip_network(value, strict=True)
        except ValueError:
            raise ValueError('IP 地址、网段前缀或网络起始地址无效') from None
        if not re.fullmatch(r'[^%/]+/[0-9]+', value) or net.version != (6 if kind == 'IP-CIDR6' else 4):
            raise ValueError('请检查 IP 版本并使用地址/前缀长度格式')
    elif len(fields) != 2:
        raise ValueError('域名规则不接受附加参数')
    elif kind == 'DOMAIN-WILDCARD':
        if not any(c in value for c in '*?') or len(value) > 253 or any(
                not re.fullmatch(r'[A-Za-z0-9_*?](?:[A-Za-z0-9_*?-]{0,61}[A-Za-z0-9_*?])?', label)
                for label in value.split('.')):
            raise ValueError('通配域名须包含 * 或 ?，请检查域名格式')
    elif kind != 'DOMAIN-KEYWORD':
        if len(value) > 253 or any(not re.fullmatch(r'[A-Za-z0-9_](?:[A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?', label)
                                   for label in value.split('.')):
            raise ValueError('域名格式错误，国际化域名请使用 Punycode')


def parse(text, source, replace=False, comments=('#', ';', '//'), notes=None):
    rows = {}
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith(comments):
            continue
        try:
            if replace:
                parts = [s.strip() for s in line.split('=>')]
                if len(parts) != 2:
                    raise ValueError('请使用 原规则 => 新规则')
                old, new = parts
                if not old or not old.isprintable() or any(c in old for c in '`<>'):
                    raise ValueError('修正左侧应为非空的单行规则原文')
                validate(new)
                if old in rows and rows[old] != new:
                    raise ValueError('同一原规则存在多个修正结果')
            else:
                old = new = line
                validate(old)
            if old in rows and notes is not None:
                notes.append(f'{source} 第 {number} 行与前文重复：`{old}`')
            rows[old] = new
        except ValueError as error:
            raise ValueError(f'{source} 第 {number} 行：{error}') from None
    return rows


def check_count(current, previous, confirmed, label='上游'):
    if current <= 0 or previous <= 0:
        raise ValueError(f'{label}数量或基准无效')
    if confirmed and confirmed != str(current):
        raise ValueError(f'手动确认数量与{label}实际数量 {current} 不符')
    if abs(current - previous) * 100 > previous * 30 and not confirmed:
        raise ValueError(f'{label}从 {previous} 条变为 {current} 条，增减超过 30%。请核实上游后手动运行，填写确认条数。')


def apply_rules(upstream, custom, exclude, fixes, numbers=None):
    merged = list(custom)
    excluded, fixed = set(), set()
    for index, old in enumerate(upstream):
        if old in exclude:
            excluded.add(old)
            continue
        new = fixes.get(old, old)
        try:
            validate(new)
        except ValueError as error:
            line = numbers[index] if numbers is not None else index + 1
            raise ValueError(f'上游规则 第 {line} 行：{error}，请检查修正名单') from None
        if old in fixes:
            fixed.add(old)
        if new in exclude:
            excluded.add(new)
        else:
            merged.append(new)
    return merged, excluded, fixed


def sync(path):
    text = path.read_text(encoding='utf-8-sig')
    totals = re.findall(r'^#Total lines:[ \t]*(\d+)[ \t]*$', text, re.M)
    rows = [(i, s.strip()) for i, s in enumerate(text.splitlines(), 1)
            if s.strip() and not s.lstrip().startswith('#')]
    upstream = [rule for _, rule in rows]
    if len(totals) != 1 or int(totals[0]) != len(upstream):
        raise ValueError(f'上游声明数量缺失或与实际 {len(upstream)} 条不符')
    info = metadata(text)
    info['SHA256'] = sha256(path.read_bytes()).hexdigest()
    old_info = load_record(SOURCE)
    previous = int(old_info['规则数量'])
    count = len(upstream)
    confirmed = os.getenv('CONFIRMED_COUNT', '').strip()
    if not count:
        raise ValueError('上游规则为空')
    old_rules = OUTPUT.read_text(encoding='utf-8').splitlines()
    previous_final = len(old_rules)
    confirmed_final = os.getenv('CONFIRMED_FINAL_COUNT', '').strip()

    notes = []
    def read(name):
        file = MANUAL / f'{name}.list'
        return parse(file.read_text(encoding='utf-8-sig'), file, name == '手动修正', notes=notes)

    custom, exclude, fixes = map(read, ('手动添加', '手动排除', '手动修正'))
    merged, excluded, fixed = apply_rules(upstream, custom, exclude, fixes, [i for i, _ in rows])
    warnings = guard(merged)
    result, stats = optimize(merged)
    if not result:
        raise ValueError('整理结果为空，已停止更新')
    failures = []
    for current, baseline, approval, label in (
        (count, previous, confirmed, '上游'),
        (len(result), previous_final, confirmed_final, '最终规则'),
    ):
        try:
            check_count(current, baseline, approval, label)
        except ValueError as error:
            failures.append(str(error))
    report(f"上游版本 {info['版本']}，更新时间 {info['更新时间']}。\n")
    reasons, alerts, table = compare(old_rules, result, old_info, info)
    report(table)
    report(changes(old_rules, result))
    warnings.extend(alerts)
    if warnings:
        print(f'::warning::有 {len(warnings)} 条变更或范围提醒，详见摘要。')
        report('### 变更与范围提醒\n\n' + '\n'.join('- '+n for n in warnings[:500]) + '\n')
    key = confirmation(old_info, info, old_rules, result)
    approved = os.getenv('CONFIRMED_CHANGE', '').strip()
    if reasons:
        report('### 高风险变更\n\n'+'\n'.join('- '+n for n in reasons)+f'\n\n核实后手动填入本次确认码 `{key}`。\n')
        if approved != key:
            failures.extend(reasons)
        else:
            report('高风险变更已按本次内容确认。')
    elif approved:
        failures.append('当前内容无需风险确认，请清空旧确认码。')
    if failures:
        raise ValueError(' '.join(failures))
    source = set(upstream)
    conflicts, effect = manual_report(custom, exclude, fixes, fixed, excluded, result)
    notes.extend(conflicts)
    report(effect)
    for rule in exclude.keys() - excluded:
        notes.append(f'排除未命中：`{rule}`')
    for rule in fixes.keys() - fixed:
        reason = ('原规则已被排除' if rule in source else
                  '上游已包含修正结果' if fixes[rule] in source else '上游未找到原规则')
        notes.append(f'修正未命中：`{rule}` → `{fixes[rule]}`（{reason}）')
    for rule in custom.keys() & source:
        notes.append(f'手动添加与上游重复：`{rule}`（仍保留手动配置）')
    report(f'## REJECT 同步统计\n\n上游原始数量 {previous} → {count} 条（{(count-previous)/previous:+.2%}）'
           + ('，已手动确认' if confirmed else '') +
           f'。\n\n最终数量 {previous_final} → {len(result)} 条（{(len(result)-previous_final)/previous_final:+.2%}）'
           + ('，已手动确认' if confirmed_final else '') +
           f'。\n\n按不同规则计数，手动添加 {len(custom)} 条，排除命中 {len(excluded)}/{len(exclude)}，'
           f'修正命中 {len(fixed)}/{len(fixes)}（含替换后被排除的规则）。\n\n{stats}\n')
    if notes:
        print(f'::warning::有 {len(notes)} 项手动规则需要留意，详见运行摘要。')
        report('### 手动名单提醒（仅提示，不自动删除）\n\n' + '\n'.join('- '+n for n in sorted(notes)) + '\n')
    if os.getenv('REJECT_ARCHIVE'):
        archive = Path(os.environ['REJECT_ARCHIVE'])
        archive.mkdir(parents=True, exist_ok=True)
        history = dict(上游=info, 旧版数量=previous_final, 最终数量=len(result),
                       新增=sorted(set(result)-set(old_rules)), 删除=sorted(set(old_rules)-set(result)),
                       提醒=warnings+notes, 已确认风险=reasons)
        (archive/'变更明细.json').write_text(json.dumps(history, ensure_ascii=False, indent=2),encoding='utf-8')
    OUTPUT.write_text(''.join(rule+'\n' for rule in result), encoding='utf-8')
    record = {'规则数量': count, **info}
    SOURCE.write_text(json.dumps(record, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    try:
        sync(Path(sys.argv[1]))
    except (ValueError, OSError) as error:
        message = f'同步停止，保留旧版。{error}'
        print(f'::error::{message}')
        report('## ' + message)
        sys.exit(1)
