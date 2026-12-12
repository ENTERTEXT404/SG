"""校验公共后缀候选快照，只有工作流全部检查通过才发布。"""
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import re
import sys

from guard_reject import PSL, DIGEST, guard, suffixes, parse_suffixes

# 关键条目被删除时，需要人工核实后显式调整保护清单。
PROTECTED = frozenset("""
com net org edu gov cn jp uk hk tw au us io de fr ca sg
com.cn org.cn net.cn gov.cn com.au net.au org.au co.uk org.uk co.jp ne.jp
com.hk com.tw com.sg co.nz co.in co.kr github.io pages.dev blogspot.com appspot.com
""".split())

MARKERS = [f'// ==={boundary} {area} DOMAINS===' for area in ('ICANN', 'PRIVATE')
           for boundary in ('BEGIN', 'END')]


def inspect(data):
    text = data.decode('utf-8')
    lines = text.splitlines()
    if not text.strip().endswith(MARKERS[-1]) or 'Mozilla Public' not in text[:300]:
        raise ValueError('快照缺少许可声明或结束标识')
    if any(lines.count(m) != 1 for m in MARKERS):
        raise ValueError('快照分区不完整')
    indexes = [lines.index(m) for m in MARKERS]
    if indexes != sorted(indexes):
        raise ValueError('快照分区顺序错误')
    versions = re.findall(r'^// VERSION: (.+)$', text, re.M)
    if len(versions) != 1 or len(re.findall(r'^// COMMIT: [0-9a-f]{40}$', text, re.M)) != 1:
        raise ValueError('快照版本或提交标识异常')
    stamp = datetime.strptime(versions[0], '%Y-%m-%d_%H-%M-%S_UTC')
    entries = set()
    for line in lines:
        if not line or line.startswith('//'):
            continue
        domain = line.removeprefix('!').removeprefix('*.').encode('idna').decode('ascii')
        if not re.fullmatch(r'[a-zA-Z0-9.-]+', domain) or line in entries:
            raise ValueError('后缀格式错误或重复')
        entries.add(line)
    missing = PROTECTED - entries
    if missing:
        raise ValueError('缺少关键公共后缀：' + '、'.join(sorted(missing)))
    if len(entries) < 8000:
        raise ValueError('公共后缀数量或关键条目异常')
    return stamp, entries


def update(data):
    suffixes()
    old = PSL.read_bytes()
    previous, before = inspect(old)
    version, after = inspect(data)
    if data == old:
        return f'公共后缀表已是官网版本 {version} UTC，无需更新。'
    if version <= previous or len(before ^ after) > len(before) * 0.1:
        raise ValueError('版本未前进或变更条目超过 10%，保留原版，请人工核对')
    # 先检查候选表与现有订阅的兼容性，验证失败不改写本地文件。
    guard(Path('RULE-SET/REJECT.list').read_text().splitlines(), parse_suffixes(data))
    removed = sorted(before - after)
    details = ''
    if removed:
        print(f'::warning::候选快照移除 {len(removed)} 个后缀条目，详见运行摘要。', file=sys.stderr)
        details = '\n\n### 移除的后缀条目（含例外及通配规则）\n\n' + '\n'.join(
            f'- `{entry}`' for entry in removed)
    PSL.write_bytes(data)
    DIGEST.write_text(sha256(data).hexdigest()+'\n')
    suffixes.cache_clear()
    suffixes()
    return f'公共后缀表 {previous} → {version} UTC，新增 {len(after-before)} 条，删除 {len(removed)} 条。' + details


if __name__ == '__main__':
    try:
        print(update(Path(sys.argv[1]).read_bytes()))
    except (OSError, ValueError) as exc:
        print(f'公共后缀表检查失败，未发布：{exc}')
        print(f'::error::公共后缀表检查失败，未发布：{exc}', file=sys.stderr)
        sys.exit(1)
