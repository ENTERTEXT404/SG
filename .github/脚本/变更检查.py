"""发布前检查、人工确认和手动名单效果审计。"""
from collections import Counter
from fnmatch import fnmatchcase
from hashlib import sha256
from ipaddress import ip_network
import json
import re

from 上游管理 import metadata, rollback, TITLE, HOME
from 整理规则 import TYPES, normalize


def load_record(path):
    try:
        info = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(info, dict) or type(info.get('规则数量')) is not int or info['规则数量'] < 1:
            raise ValueError('规则数量必须是正整数')
        if not all(isinstance(info.get(k), str) and info[k].isprintable() for k in ('版本','更新时间')):
            raise ValueError('版本或更新时间缺失或非法')
        metadata(f"#Title: {TITLE}\n#Homepage: {HOME}\n#Version: {info['版本']}\n#Update time: {info['更新时间']}")
        if not re.fullmatch('[a-f0-9]{64}', str(info.get('SHA256',''))):
            raise ValueError('上游指纹缺失或格式不正确')
        return info
    except (ValueError, OSError) as error:
        raise ValueError(f'请检查上游信息记录 {path}：{error}') from None


def compare(before, after, old, new):
    a, b = set(before), set(after)
    added, removed = b-a, a-b
    reasons, alerts = [], []
    summary = ['### 分类变化', '', '|规则类型|原有|候选|新增|删除|', '|---|---:|---:|---:|---:|']
    counts = [Counter(r.partition(',')[0] for r in rules) for rules in (before, after, added, removed)]
    for kind in TYPES:
        summary.append('|' + kind + '|' + '|'.join(str(c[kind]) for c in counts) + '|')
    size = max(1, len(before))
    for label, rules in [('新增',added), ('删除',removed)]:
        percent = len(rules)*100
        msg = f'{label} {len(rules)} 条，占旧版 {len(rules)/size:.2%}'
        summary.append('\n'+msg)
        if percent > 30*size:
            reasons.append(msg)
        elif percent > 10*size:
            alerts.append(msg)
    if rollback(old,new):
        reasons.append(f"上游版本或时间回退，之前为 {old['版本']}，{old['更新时间']}")
    if old['版本'] == new['版本'] and old['SHA256'] != new['SHA256']:
        alerts.append('上游版本未变，但文件 SHA-256 已变化，请核对内容。')
    old_ip = {r.rsplit(',',1)[0] for r in a if r.startswith('IP-') and r.endswith(',no-resolve')}
    plain = {r for r in added if r.startswith('IP-') and not r.endswith(',no-resolve')}
    lost = {r for r in plain & old_ip if r+',no-resolve' not in b}
    for r in sorted(plain):
        alerts.append(('原有网段丢失 no-resolve' if r in lost else '新增网段未带 no-resolve') + f'：`{r}`')
    if len(lost) >= 3 or (len(lost) >= 2 and len(lost)*10 >= len(old_ip)*3):
        reasons.append(f'{len(lost)} 个原有网段同时丢失 no-resolve')
    return reasons, alerts, '\n'.join(summary)+'\n'


def confirmation(old, new, before, after):
    payload = json.dumps([old,new,before,after], sort_keys=True).encode()
    return sha256(payload).hexdigest()


def covering(rule, results):
    """对具体域名查找仍可命中的规则。对网段和后缀检查完整包含。"""
    kind, value, *_ = normalize(rule).split(',')
    for line in results:
        other, pattern, *_ = line.split(',')
        if line == normalize(rule):
            yield line
        elif kind.startswith('IP-') and kind == other:
            if ip_network(value).subnet_of(ip_network(pattern)):
                yield line
        elif kind in ('DOMAIN','DOMAIN-SUFFIX'):
            if other == 'DOMAIN-SUFFIX' and (value == pattern or value.endswith('.'+pattern)):
                yield line
            elif other == 'DOMAIN-KEYWORD' and pattern.lower() in value.lower():
                yield line
            elif kind == 'DOMAIN' and other == 'DOMAIN-WILDCARD' and fnmatchcase(value,pattern):
                yield line


def manual_report(custom, exclude, fixes, fixed, excluded, result):
    active = set(result)
    notes = []
    for title, overlap in [('添加与排除',custom.keys() & exclude.keys()),
                           ('添加与修正原文',custom.keys() & fixes.keys()),
                           ('排除与修正原文',exclude.keys() & fixes.keys()),
                           ('排除与修正结果',exclude.keys() & set(fixes.values()))]:
        for row in sorted(overlap):
            notes.append(f'{title}重叠：`{row}`')
    for rule in sorted(excluded):
        matches = list(covering(rule,result))
        if matches:
            notes.append(f'排除后仍可能被覆盖：`{rule}`，命中 `{matches[0]}`（共 {len(matches)} 条）')
    kept = sum(normalize(row) in active for row in custom)
    effective = sum(fixes[k] not in exclude and normalize(fixes[k]) in active for k in fixed)
    absent = sum(normalize(row) not in active for row in excluded)
    summary = (f'按最终文件逐条核对：添加保留 {kept}/{len(custom)}，排除后原文消失 {absent}/{len(excluded)}，'
               f'修正结果保留 {effective}/{len(fixed)}。父规则覆盖不计为原文保留。\n')
    return notes, summary
