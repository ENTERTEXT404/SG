"""手动名单处理完成后，精简并排序 Surge 规则。"""
from collections import defaultdict
from ipaddress import ip_network

TYPES = ('DOMAIN', 'DOMAIN-SUFFIX', 'DOMAIN-KEYWORD', 'DOMAIN-WILDCARD', 'IP-CIDR', 'IP-CIDR6')


def normalize(line):
    kind, _, value = line.partition(',')
    if kind in ('DOMAIN', 'DOMAIN-SUFFIX', 'DOMAIN-WILDCARD'):
        return kind + ',' + value.lower()
    if kind in ('IP-CIDR', 'IP-CIDR6'):
        address, sep, option = value.partition(',')
        return f'{kind},{ip_network(address)}{sep}{option}'
    return line


def optimize(lines):
    unique = dict.fromkeys(map(normalize, lines))
    ip_equiv = len({r for r in lines if r.startswith('IP-')}) - sum(r.startswith('IP-') for r in unique)
    groups = defaultdict(set)
    other = []
    for line in unique:
        kind, _, rest = line.partition(',')
        value, _, option = rest.partition(',')
        if kind not in TYPES or option not in ('', 'no-resolve'):
            other.append(line)  # 保留其他类型的规则原文。
            continue
        if not value or line.endswith(','):
            raise ValueError(f'无效规则： {line}')
        if kind.startswith('IP-'):
            value = ip_network(value, strict=True)
            if value.version != (6 if kind == 'IP-CIDR6' else 4):
                raise ValueError(f'IP 版本不匹配： {line}')
        groups[kind, option].add(value)

    result = []
    domains_removed = contained = 0
    for kind in TYPES:
        rows = []
        for option in ('', 'no-resolve'):
            values = groups[kind, option]
            if kind.startswith('IP-'):
                # 起始地址相同时，大网段排在前面。
                roots = []
                for net in sorted(values):
                    if roots and net.subnet_of(roots[-1]):
                        contained += 1
                    else:
                        roots.append(net)
                values = roots
            for value in values:
                if kind in ('DOMAIN', 'DOMAIN-SUFFIX'):
                    labels = value.split('.')
                    start = 1 if kind == 'DOMAIN-SUFFIX' else 0
                    if any('.'.join(labels[i:]) in groups['DOMAIN-SUFFIX', option]
                           for i in range(start, len(labels))):
                        domains_removed += 1
                        continue
                rows.append((value, option))
        for value, option in sorted(rows):
            result.append(f'{kind},{value}' + (',' + option if option else ''))
    result.extend(other)
    stats = f'整理前 {len(lines)} 条 → 最终 {len(result)} 条。重复（含域名大小写）{len(lines)-len(unique)-ip_equiv} 条，等价 IP 去重 {ip_equiv} 条，域名覆盖减少 {domains_removed} 条，IP 包含减少 {contained} 条。'
    return result, stats
