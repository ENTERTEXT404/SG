"""上游校验、手动名单处理与中文运行报告。"""
import os
import re
import sys
from ipaddress import ip_network
from pathlib import Path

from optimize_reject import TYPES, optimize

MANUAL = Path('RULE-SET/手动规则')
BASE = Path('.github/reject-count.txt')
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
    elif kind != 'DOMAIN-KEYWORD':
        if len(value) > 253 or any(not re.fullmatch(r'[A-Za-z0-9_](?:[A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?', label)
                                   for label in value.split('.')):
            raise ValueError('域名格式错误，国际化域名请使用 Punycode')


def parse(text, source, replace=False, comments=('#', ';', '//')):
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
                validate(new)
                if old in rows and rows[old] != new:
                    raise ValueError('同一原规则存在多个修正结果')
            else:
                old = new = line
            validate(old)
            rows[old] = new
        except ValueError as error:
            raise ValueError(f'{source} 第 {number} 行：{error}') from None
    return rows


def check_count(current, previous, confirmed):
    if current <= 0 or previous <= 0:
        raise ValueError('上游或基准数量无效')
    if confirmed and confirmed != str(current):
        raise ValueError(f'手动确认数量与上游实际数量 {current} 不符')
    if abs(current - previous) * 100 > previous * 30 and not confirmed:
        raise ValueError(f'上游从 {previous} 条变为 {current} 条，增减超过 30%。请核实上游后手动运行，填写确认条数。')


def apply_rules(upstream, custom, exclude, fixes):
    merged = list(custom)
    excluded, fixed = set(), set()
    for old in upstream:
        if old in exclude:
            excluded.add(old)
            continue
        new = fixes.get(old, old)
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
    upstream = [s.strip() for s in text.splitlines() if s.strip() and not s.lstrip().startswith('#')]
    if len(totals) != 1 or int(totals[0]) != len(upstream):
        raise ValueError(f'上游声明数量缺失或与实际 {len(upstream)} 条不符')
    previous = int(BASE.read_text().strip())
    count = len(upstream)
    confirmed = os.getenv('CONFIRMED_COUNT', '').strip()
    check_count(count, previous, confirmed)
    parse(text, '上游规则', comments=('#',))

    def read(name):
        file = MANUAL / f'REJECT-{name}.list'
        return parse(file.read_text(encoding='utf-8-sig'), file, name == 'REPLACE')

    custom, exclude, fixes = map(read, ('CUSTOM', 'EXCLUDE', 'REPLACE'))
    merged, excluded, fixed = apply_rules(upstream, custom, exclude, fixes)
    result, stats = optimize(merged)
    if not result:
        raise ValueError('整理结果为空，已停止更新')
    source = set(upstream)
    notes = []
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
           f'。\n\n按不同规则计数，手动添加 {len(custom)} 条，排除命中 {len(excluded)}/{len(exclude)}，'
           f'修正命中 {len(fixed)}/{len(fixes)}（含替换后被排除的规则）。\n\n{stats}\n')
    if notes:
        print(f'::warning::有 {len(notes)} 项手动规则需要留意，详见运行摘要。')
        report('### 手动名单提醒（仅提示，不自动删除）\n\n' + '\n'.join('- '+n for n in sorted(notes)) + '\n')
    OUTPUT.write_text(''.join(rule+'\n' for rule in result), encoding='utf-8')
    BASE.write_text(f'{count}\n')


if __name__ == '__main__':
    try:
        sync(Path(sys.argv[1]))
    except (ValueError, OSError) as error:
        message = f'同步停止，保留旧版。{error}'
        print(f'::error::{message}')
        report('## ' + message)
        sys.exit(1)
