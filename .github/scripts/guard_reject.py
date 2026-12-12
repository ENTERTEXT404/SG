"""仅检查会实际生效的规则，固定公共后缀表，不联网。"""
from functools import lru_cache
from hashlib import sha256
from ipaddress import ip_network
from pathlib import Path

PSL = Path(__file__).resolve().parents[1] / 'data/public_suffix_list.dat'
DIGEST = '722081d75d499e0dda094d86342f7456bef8fac92585ce8c69d34d3ef39ca3fc'


@lru_cache(maxsize=1)
def suffixes():
    data = PSL.read_bytes()
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError('公共后缀表校验失败，请核对快照及摘要')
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


def public_suffix(name):
    exact, wildcard, exceptions = suffixes()
    name = name.lower()
    if name in exceptions:
        return False
    return ('.' not in name or name in exact or name in wildcard
            or name.partition('.')[2] in wildcard)


def guard(rules):
    warnings = []
    for rule in sorted(set(rules)):
        kind, value, *_ = rule.split(',')
        if kind == 'DOMAIN-SUFFIX' and public_suffix(value):
            raise ValueError(f'禁止拦截公共后缀或单标签后缀：{rule}')
        if kind == 'DOMAIN-KEYWORD' and len(value) <= 3:
            warnings.append(f'关键词过短，请核对：`{rule}`')
        if kind in ('IP-CIDR', 'IP-CIDR6'):
            net = ip_network(value)
            if net.prefixlen == 0:
                raise ValueError(f'禁止拦截全部地址：{rule}')
            if net.prefixlen <= (8 if net.version == 4 else 32):
                warnings.append(f'网段较大，请核对：`{rule}`')
    return warnings
