"""仅检查会实际生效的规则，固定公共后缀表，不联网。"""
from functools import lru_cache
from hashlib import sha256
from ipaddress import ip_network
from pathlib import Path
from string import punctuation
from unicodedata import category

PSL = Path(__file__).resolve().parents[1] / '数据库/公共后缀表.dat'
DIGEST = PSL.with_suffix('.sha256')


@lru_cache(maxsize=1)
def suffixes():
    data = PSL.read_bytes()
    if sha256(data).hexdigest() != DIGEST.read_text().strip():
        raise ValueError('公共后缀表校验失败，请核对快照及摘要')
    return parse_suffixes(data)


def parse_suffixes(data):
    exact, wildcard, exceptions = set(), set(), set()
    for raw in data.decode('utf-8').splitlines():
        entry = raw.strip()
        if not entry or entry.startswith('//'):
            continue
        target = exact
        if entry.startswith('!'):
            target, entry = exceptions, entry[1:]
        elif entry.startswith('*.'):
            target, entry = wildcard, entry[2:]
        target.add(entry.encode('idna').decode('ascii').lower())
    return exact, wildcard, exceptions


def public_suffix(name, table=None):
    exact, wildcard, exceptions = table or suffixes()
    name = name.lower()
    if name in exceptions:
        return False
    return ('.' not in name or name in exact or name in wildcard
            or name.partition('.')[2] in wildcard)


def suffix_keyword(value, table):
    # 无点的 ad、ads 等保留普通关键词语义。只比对完整后缀，不匹配子串。
    if '.' not in value:
        return False
    name = value.strip('.').lower()
    try:
        name = name.encode('idna').decode('ascii')
    except UnicodeError:
        return False
    return public_suffix(name, table) if '.' in name else name in table[0] or name in table[1]


def guard(rules, table=None):
    table = table or suffixes()
    warnings = []
    ranges = {4: [], 6: []}
    for rule in sorted(set(rules)):
        kind, value, *_ = rule.split(',')
        if kind == 'DOMAIN-SUFFIX' and public_suffix(value, table):
            raise ValueError(f'禁止拦截公共后缀或单标签后缀：{rule}')
        if kind == 'DOMAIN-WILDCARD':
            # 最右侧通配符之后必须保留完整、固定的非公共域名。
            tail = value[max(value.rfind('*'), value.rfind('?'))+1:].partition('.')[2]
            if not tail or public_suffix(tail, table):
                raise ValueError(f'通配范围过宽，须固定可注册域名：{rule}')
        if kind == 'DOMAIN-KEYWORD':
            if len(value) == 1 or all(c in punctuation or category(c).startswith('P') for c in value):
                raise ValueError(f'禁止使用单字符或纯标点关键词：{rule}')
            if suffix_keyword(value, table) or value.lower() in {'com','net','org','www'}:
                raise ValueError(f'禁止将公共后缀作为关键词：{rule}')
            if len(value) <= 3:
                warnings.append(f'关键词过短，请核对：`{rule}`')
        if kind in ('IP-CIDR', 'IP-CIDR6'):
            net = ip_network(value)
            if net.prefixlen == 0:
                raise ValueError(f'禁止拦截全部地址：{rule}')
            ranges[net.version].append((int(net.network_address), int(net.broadcast_address)))
            if net.prefixlen <= (12 if net.version == 4 else 32):
                warnings.append(f'网段较大，请核对：`{rule}`')
    # 仅扫描地址区间，跨 no-resolve 检查，不改动任何输出网段。
    for version, bits in ((4, 32), (6, 128)):
        first_missing = covered = 0
        for start, end in sorted(ranges[version]):
            covered += max(0, end + 1 - max(start, first_missing))
            first_missing = max(first_missing, end + 1)
        if covered == 1 << bits:
            raise ValueError(f'多个网段合计覆盖 IPv{version} 全部地址，禁止发布')
        # 合并重叠仅用于计算覆盖范围，不改变输出。阈值分别等同于 /7、/15。
        if covered >= 1 << (bits - (7 if version == 4 else 15)):
            raise ValueError(f'IPv{version} 网段累计覆盖过大（{covered} 个地址），禁止发布')
        if covered >= 1 << (bits - (12 if version == 4 else 32)):
            if not any(end-start+1 >= 1 << (bits - (12 if version == 4 else 32)) for start,end in ranges[version]):
                warnings.append(f'IPv{version} 累计覆盖较大，请核对')
    return warnings
