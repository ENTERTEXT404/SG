"""报告四份 Surge 规则集的静态重叠。"""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from html import escape
from ipaddress import ip_network
from itertools import combinations
import os
from pathlib import Path
import re

from globai_rules import LABEL

# RULE-SET 的实际策略来自主配置。这里记录仓库预期用途。
POLICIES = {
    "GLOBAI": "GLOBAI",
    "ChatGPT-Voice": "GLOBAI",
    "DIRECT": "DIRECT",
    "REJECT": "REJECT",
}
HOST = re.compile(rf"{LABEL}(?:\.{LABEL})*")
DOMAIN_TYPES = {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD"}
IP_TYPES = {"IP-CIDR": 4, "IP-CIDR6": 6}
# 这些规则交由各列表原有的校验处理。
OPAQUE_TYPES = {"URL-REGEX", "AND", "OR", "NOT"}
LIMIT = 20


@dataclass(frozen=True)
class Rule:
    source: str
    number: int
    raw: str
    kind: str

    def describe(self):
        return f"RULE-SET/{self.source}.list 第 {self.number} 行 · {self.raw}"


def load_rules(path, source, index, errors, skipped):
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError) as error:
        errors.append(f"{path} 读取失败（{type(error).__name__}）")
        return 0

    count = 0
    for number, raw in enumerate(lines, 1):
        raw = raw.strip()
        if not raw or raw.startswith(("#", "//", ";")):
            continue
        count += 1
        kind, *fields = (field.strip() for field in raw.split(","))
        rule = Rule(source, number, raw, kind)
        try:
            if not fields or not fields[0]:
                raise ValueError("缺少匹配值")
            value, *options = fields
            if kind in OPAQUE_TYPES:
                skipped[kind] += 1
                continue
            if kind in DOMAIN_TYPES:
                if options not in ([], ["extended-matching"]):
                    raise ValueError("域名规则选项无效")
                value = value.lower()
                if kind == "DOMAIN-KEYWORD":
                    if not re.fullmatch(r"[a-z0-9._-]+", value):
                        raise ValueError("域名关键词格式无效")
                elif len(value) > 253 or not HOST.fullmatch(value):
                    raise ValueError("域名格式无效")
            elif kind in IP_TYPES:
                if options not in ([], ["no-resolve"]) or "%" in value or not re.search(r"/[0-9]+$", value):
                    raise ValueError("CIDR 格式或选项无效")
                try:
                    value = ip_network(value)
                except ValueError as error:
                    raise ValueError("CIDR 地址或前缀长度无效") from error
                if value.version != IP_TYPES[kind]:
                    raise ValueError("CIDR 地址族与规则类型不符")
            elif kind == "PROCESS-NAME":
                if options not in ([], ["include-children"]):
                    raise ValueError("进程规则选项无效")
            else:
                raise ValueError("当前规则集存在无法识别的规则类型")
            index[kind][value].append(rule)
        except ValueError as error:
            errors.append(f"{rule.describe()} · {error}")
    if not count:
        errors.append(f"{path} 中没有规则")
    return count


def across(left, right, relation):
    for first in left:
        for second in right:
            if first.source != second.source:
                yield relation, first, second


def equal_rules(index, relation):
    for group in index.values():
        for first, second in combinations(group, 2):
            if first.source != second.source:
                yield relation, first, second


def domain_matches(index):
    exact, suffixes, keywords = (index[kind] for kind in ("DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD"))
    yield from equal_rules(exact, "相同精确域名")
    yield from equal_rules(suffixes, "相同域名后缀")
    yield from equal_rules(keywords, "相同域名关键词")

    # 按标签查询父后缀，避免比较所有域名对。
    for names in (exact, suffixes):
        for host, rules in names.items():
            labels = host.split(".")
            for offset in range(int(names is suffixes), len(labels)):
                parent = ".".join(labels[offset:])
                yield from across(suffixes.get(parent, ()), rules, "域名后缀覆盖")

    # 同长度的关键词在同一位置最多匹配一个。前瞻允许找到相互重叠的样本。
    by_length = defaultdict(list)
    for keyword in keywords:
        by_length[len(keyword)].append(re.escape(keyword))
    patterns = [re.compile("(?=(" + "|".join(group) + "))") for group in by_length.values()]
    for names in (exact, suffixes):
        for host, rules in names.items():
            hits = {match[1] for pattern in patterns for match in pattern.finditer(host)}
            for keyword in sorted(hits):
                yield from across(keywords[keyword], rules, f"关键词命中已知样本 {host}")


def ip_matches(index):
    for kind, version in IP_TYPES.items():
        networks = index[kind]
        active = {source: [] for source in POLICIES}
        # 对齐的 CIDR 相交时必有包含关系。地址相同的网段先处理较宽前缀。
        for network in sorted(networks):
            start = int(network.network_address)
            for stack in active.values():
                while stack and stack[-1][0] < start:
                    stack.pop()
            for rule in networks[network]:
                for source, stack in active.items():
                    if source == rule.source:
                        continue
                    for _, parent, previous in stack:
                        relation = "相同网段" if parent == network else "网段包含"
                        yield f"IPv{version} {relation}", previous, rule
                active[rule.source].append((int(network.broadcast_address), network, rule))


def process_matches(index):
    processes = index["PROCESS-NAME"]
    yield from equal_rules(processes, "相同进程表达式")
    for path, rules in processes.items():
        if not path.startswith("/") or "*" in path or "?" in path:
            continue
        parts = path.split("/")
        for offset in range(1, len(parts)):
            prefix = "/".join(parts[:offset]) + "/"
            if prefix != path:
                yield from across(processes.get(prefix, ()), rules, "进程路径前缀覆盖")
        if not path.endswith("/"):
            yield from across(processes.get(parts[-1], ()), rules, "进程文件名匹配完整路径")


def category(first, second):
    if "ChatGPT-Voice" in (first.source, second.source):
        if POLICIES[first.source] == POLICIES[second.source]:
            return "可选语音重叠（预期同策略）"
        return "可选语音重叠（预期不同策略）"
    if POLICIES[first.source] == POLICIES[second.source]:
        return "预期同策略重叠"
    return "预期不同策略的潜在冲突"


def report(rule_dir, output, revision):
    index = defaultdict(lambda: defaultdict(list))
    errors = []
    skipped = Counter()
    totals = {
        source: load_rules(rule_dir / f"{source}.list", source, index, errors, skipped)
        for source in POLICIES
    }
    overview = [
        "## 跨规则集冲突检测",
        f"快照：{revision}",
        "规则条数：" + "、".join(f"{source} {count:,}" for source, count in totals.items()),
        "分类依据为仓库预期用途。实际分流由主配置中的策略、规则顺序、"
        "no-resolve、extended-matching 和逻辑条件决定。",
        "关键词仅检查列表中写出的域名样本，无法穷尽。进程检查限相同表达式和字面路径关系，"
        "未推断通配符或 include-children 的覆盖。",
        "跳过的规则：" + ("、".join(f"{kind} {count}" for kind, count in sorted(skipped.items())) or "无"),
    ]

    counts = Counter()
    samples = []
    with output.open("w", encoding="utf-8") as stream:
        print("\n\n".join(overview), file=stream)
        print(f"\n### 读取或格式异常（{len(errors)}）\n", file=stream)
        for error in errors:
            print(f"- {error}", file=stream)
        print("\n### 检测明细\n", file=stream)
        for matcher in (domain_matches, ip_matches, process_matches):
            for relation, first, second in matcher(index):
                group = category(first, second)
                counts[group] += 1
                detail = f"{group} · {relation} · {first.describe()} → {second.describe()}"
                print(f"- {detail}", file=stream)
                if len(samples) < LIMIT:
                    samples.append(detail)

        tally = f"共 {sum(counts.values()):,} 组，读取或格式异常 {len(errors)} 处。"
        if errors:
            tally += " 报告只覆盖成功读取并解析的规则。"
        breakdown = [f"- {group}：{count:,} 组" for group, count in sorted(counts.items())]
        print(f"\n### 统计\n\n{tally}\n", file=stream)
        print("\n".join(breakdown), file=stream)

    print(tally)
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(summary).open("a", encoding="utf-8") as stream:
            sections = [
                *overview, tally, "\n".join(breakdown),
                f"以下最多展示 {LIMIT} 组重叠和 {LIMIT} 处异常。完整明细见运行产物。",
            ]
            print("\n\n".join(escape(section) for section in sections), file=stream)
            for detail in (*errors[:LIMIT], *samples):
                print(f"\n- <code>{escape(detail[:600])}</code>", file=stream)
    return int(bool(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="完整报告路径")
    parser.add_argument("--revision", default="本地工作区", help="用于报告的快照说明")
    args = parser.parse_args()
    return report(Path("RULE-SET"), args.output, args.revision)


if __name__ == "__main__":
    raise SystemExit(main())
