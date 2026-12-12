"""Optimize the merged Surge list after exact manual overrides."""
import os
import sys
from collections import defaultdict
from ipaddress import ip_network, collapse_addresses
from pathlib import Path

TYPES = ('DOMAIN', 'DOMAIN-SUFFIX', 'DOMAIN-KEYWORD', 'IP-CIDR', 'IP-CIDR6')


def optimize(lines):
    unique = dict.fromkeys(lines)
    groups = defaultdict(set)
    other = []
    for line in unique:
        kind, _, rest = line.partition(',')
        value, _, option = rest.partition(',')
        if kind not in TYPES or option not in ('', 'no-resolve'):
            other.append(line)  # Keep other custom Surge rules verbatim.
            continue
        if not value or line.endswith(','):
            raise ValueError(f'Invalid rule: {line}')
        if kind.startswith('IP-'):
            value = ip_network(value, strict=True)
            if value.version != (6 if kind == 'IP-CIDR6' else 4):
                raise ValueError(f'Wrong IP family: {line}')
        groups[kind, option].add(value)

    result = []
    domains_removed = contained = merged = 0
    for kind in TYPES:
        rows = []
        for option in ('', 'no-resolve'):
            values = groups[kind, option]
            if kind.startswith('IP-'):
                # Wider networks with the same start sort first.
                roots = []
                for net in sorted(values):
                    if roots and net.subnet_of(roots[-1]):
                        contained += 1
                    else:
                        roots.append(net)
                values = list(collapse_addresses(roots))
                merged += len(roots) - len(values)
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
    stats = f'合并后 {len(lines)} 条 → 最终 {len(result)} 条。完全重复 {len(lines)-len(unique)} 条，域名覆盖减少 {domains_removed} 条，IP 包含减少 {contained} 条，相邻网段合并减少 {merged} 条。'
    return result, stats


if __name__ == '__main__':
    path = Path(sys.argv[1])
    rules, summary = optimize(path.read_text().splitlines())
    path.write_text(''.join(rule + '\n' for rule in rules))
    print(summary)
    if 'GITHUB_STEP_SUMMARY' in os.environ:
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as log:
            print(summary, file=log)
