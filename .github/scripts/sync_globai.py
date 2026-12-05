"""维护 GLOBAI 和 ChatGPT-Voice 官方规则。默认仅预览，只有 publish 模式会写入规则。

归属清单逐条记录已发布的规则。要改为人工维护，请保留规则行，并在同一次变更中
从归属清单移除对应条目。GLOBAI 的 IP 规则必须归属 Anthropic。
ChatGPT-Voice 的全部条目归 OpenAI 官方来源，文件本身记录上次成功发布的内容。
若上游变化异常，请对照官方来源复核后再更新相应规则及归属。
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from html import escape
from http.client import HTTPException
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.request import Request, urlopen

from globai_rules import CIDR_TYPES, HOST_TYPES, covered_by, parse_rules, render, validate

TARGET = Path("RULE-SET/GLOBAI.list")
VOICE_TARGET = Path("RULE-SET/ChatGPT-Voice.list")
MANIFEST = Path(".github/scripts/globai-ownership.json")
VOICE = "https://openai.com/chatgpt-voice.json"
CLAUDE = "https://platform.claude.com/docs/en/api/ip-addresses.md"
AWS_GENERAL = "https://docs.aws.amazon.com/general/latest/gr/bedrock.html"
AWS_GUIDE = "https://docs.aws.amazon.com/bedrock/latest/userguide/"
UPSTREAMS = {
    "OverseasAI": "https://raw.githubusercontent.com/viewer12/OverseasAI.list/main/rule/Surge/OverseasAI/OverseasAI.list",
    "VPSDance global": "https://raw.githubusercontent.com/VPSDance/ai-proxy-rules/main/rules/surge/global.list",
}
ERRORS = (OSError, HTTPException, ValueError, KeyError, TypeError)


def fetch(url):
    limit = 2 * 1024 * 1024
    with urlopen(Request(url, headers={"User-Agent": "SG-GLOBAI/1"}), timeout=25) as response:
        data = response.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError("响应为空或超过大小上限")
    return data.decode("utf-8-sig")


def ip_rules(entries, minimum_prefix):
    """Collapse addresses separately for each family and prove set equality."""
    networks = set()
    for version, value in entries:
        if not re.fullmatch(r"[0-9a-fA-F:.]+/[0-9]{1,3}", value):
            raise ValueError(f"CIDR 无效：{value!r}")
        net = ipaddress.ip_network(value)
        if (net.version != version or net.prefixlen < minimum_prefix[version]
                or not net.is_global or net.is_multicast):
            raise ValueError(f"网段不符合要求：{net}")
        networks.add(net)
    if not networks:
        raise ValueError("IP 来源没有数据")
    rules = set()
    for version, kind in zip((4, 6), CIDR_TYPES):
        source = {net for net in networks if net.version == version}
        collapsed = list(ipaddress.collapse_addresses(source))
        # Every input is covered and every output can be reconstructed from inputs.
        for merged in collapsed:
            constituents = [net for net in source if net.subnet_of(merged)]
            if list(ipaddress.collapse_addresses(constituents)) != [merged]:
                raise ValueError(f"CIDR 合并扩大了覆盖范围：{merged}")
        if not all(any(net.subnet_of(merged) for merged in collapsed) for net in source):
            raise ValueError("CIDR 合并遗漏了来源地址")
        rules.update((kind, str(net), "no-resolve") for net in collapsed)
    return rules


def voice_rules(data):
    prefixes = json.loads(data)["prefixes"]
    versions = {"ipv4Prefix": 4, "ipv6Prefix": 6}
    entries = []
    for row in prefixes:
        if not isinstance(row, dict) or len(row) != 1:
            raise ValueError("OpenAI 前缀条目格式不符合预期")
        key, value = next(iter(row.items()))
        entries.append((versions[key], value))
    return ip_rules(entries, {4: 24, 6: 64})


def anthropic_rules(data):
    match = re.search(r"(?ms)^## Inbound IP addresses[ \t]*\n(.*?)^## Outbound IP addresses\s*$", data)
    if not match:
        raise ValueError("缺少 Anthropic 入站地址章节")
    sections = re.split(r"(?m)^### IPv([46])[ \t]*$", match[1])
    if sections[1::2] != ["4", "6"]:
        raise ValueError("Anthropic 的 IP 地址族不符合预期")
    entries = []
    for version, body in zip(sections[1::2], sections[2::2]):
        values = re.findall(r"(?m)^`([^`]+)`[ \t]*$", body)
        if not values or re.sub(r"(?m)^`[^`]+`[ \t]*$", "", body).strip():
            raise ValueError("Anthropic CIDR 格式不符合预期")
        entries.extend((int(version), value) for value in values)
    return ip_rules(entries, {4: 16, 6: 32})


def bedrock_rules(general, availability, inference):
    section = re.search(r'(?s)<h2 id="bedrock_region">.*?(?=<h2 id="limits_bedrock">)', general)
    if not section:
        raise ValueError("缺少 AWS Bedrock 端点表")
    hostname = (r"\bbedrock(?:-[a-z0-9-]+)?\.[a-z0-9-]+\."
                r"(?:amazonaws\.com(?:\.cn)?|api\.aws)\b")
    names = set(re.findall(hostname, section[0]))
    for service in ("bedrock", "bedrock-runtime", "bedrock-agent",
                    "bedrock-agent-runtime", "bedrock-data-automation", "bedrock-data-automation-runtime"):
        if not any(name.startswith(service + ".") for name in names):
            raise ValueError(f"AWS 通用参考中缺少 {service} 的端点")

    # AWS publishes the inference hostname templates separately from regional availability.
    templates = ("bedrock-runtime.{region}.amazonaws.com", "bedrock-mantle.{region}.api.aws")
    inference_text = re.sub(r"<[^>]+>", "", inference)
    if any(host not in inference_text for host in templates):
        raise ValueError("AWS 推理端点的主机名模板已变更")
    regions = set()
    mantle = set()
    for table in re.findall(r"(?s)<table\b[^>]*>(.*?)</table>", availability):
        headings = re.findall(r"(?s)<th>(.*?)</th>", table)
        if [re.sub(r"<[^>]+>", "", cell).strip() for cell in headings] != [
            "Region", "bedrock-runtime", "bedrock-mantle",
        ]:
            raise ValueError("AWS 区域表的列已变更")
        rows = re.findall(r"(?s)<tr>(.*?)</tr>", table)
        if len(rows) < 2:
            raise ValueError("AWS 区域表为空")
        for row in rows[1:]:
            cells = re.findall(r"(?s)<td\b[^>]*>(.*?)</td>", row)
            if len(cells) != 3:
                raise ValueError("AWS 可用性表中有无效条目")
            region = re.match(r'<code class="code">([a-z]{2}(?:-[a-z0-9]+)+-\d+)</code>', cells[0])
            flags = [re.search(r'alt="(supported|not-supported)"', cell) for cell in cells[1:]]
            if not region or not all(flags) or region[1] in regions:
                raise ValueError("AWS 区域无效或重复")
            regions.add(region[1])
            for template, flag in zip(templates, flags):
                if flag[1] == "supported":
                    # The documented inference template applies to the listed regions.
                    host = template.format(region=region[1])
                    names.add(host)
                    if template == templates[1]:
                        mantle.add(host)
    if not mantle:
        raise ValueError("缺少 AWS Mantle 端点")
    return {("DOMAIN", name) for name in names}


SOURCES = {
    "anthropic_ingress": (CLAUDE, lambda: anthropic_rules(fetch(CLAUDE))),
    "aws_bedrock": (AWS_GENERAL, lambda: bedrock_rules(
        fetch(AWS_GENERAL), fetch(AWS_GUIDE + "endpoints-region-availability.html"),
        fetch(AWS_GUIDE + "endpoints.html"),
    )),
}

SOURCE_LABELS = {
    "anthropic_ingress": "Anthropic API 入站 IP",
    "aws_bedrock": "AWS Bedrock 官方端点",
}


def manifest_text(owned):
    return json.dumps({name: render(rules).splitlines() for name, rules in owned.items()},
                      indent=2, sort_keys=True) + "\n"


def load():
    current = TARGET.read_bytes().decode("utf-8")
    rules = parse_rules(current, TARGET.name)
    validate(rules)
    if render(rules) != current:
        raise ValueError("GLOBAI 规则格式不规范")
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if set(data) != set(SOURCES):
        raise ValueError("归属清单中的来源不符合预期")
    owned = {name: set(parse_rules("\n".join(lines), name)) for name, lines in data.items()}
    current_rules = set(rules)
    claimed = set()
    for name, source_rules in owned.items():
        kinds = {"DOMAIN"} if name == "aws_bedrock" else set(CIDR_TYPES)
        if (any(rule[0] not in kinds for rule in source_rules)
                or not source_rules <= current_rules or claimed & source_rules
                or len(source_rules) != len(data[name])):
            raise ValueError(f"规则归属无效：{name}")
        claimed.update(source_rules)
    manual = current_rules - claimed
    if any(rule[0] in CIDR_TYPES for rule in manual):
        raise ValueError("GLOBAI 的 IP 规则必须归属 Anthropic")
    return manual, owned


def load_voice(globai):
    current = VOICE_TARGET.read_bytes().decode("utf-8")
    rules = parse_rules(current, VOICE_TARGET.name)
    if any(rule[0] not in CIDR_TYPES for rule in rules) or render(rules) != current:
        raise ValueError("ChatGPT-Voice 必须使用规范排序的 IP 规则")
    validate(list(globai) + rules)
    return set(rules)


def check_change(old, fresh):
    if not fresh:
        raise ValueError("来源没有数据")
    for kind in {rule[0] for rule in old | fresh}:
        previous = {rule for rule in old if rule[0] == kind}
        incoming = {rule for rule in fresh if rule[0] == kind}
        limit = max(2, len(previous) // 4)
        if (previous and not incoming) or max(len(previous - incoming), len(incoming - previous)) > limit:
            raise ValueError(f"{kind} 规则变更异常（新增 {len(incoming - previous)} 条，"
                             f"移除 {len(previous - incoming)} 条，单项上限 {limit} 条）")
        if kind in CIDR_TYPES:
            old_count = sum(ipaddress.ip_network(rule[1]).num_addresses for rule in previous)
            new_count = sum(ipaddress.ip_network(rule[1]).num_addresses for rule in incoming)
            if new_count * 4 > old_count * 5 or new_count * 4 < old_count * 3:
                raise ValueError(f"{kind} 覆盖的地址数量变化异常（{old_count} → {new_count}）")


def report(label, details):
    print(f"{label}\n{details}", flush=True)
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as stream:
            print(f"### {label}\n\n<pre>{escape(details)}</pre>\n", file=stream)


def diff(old, new):
    return "\n".join(
        [f"{len(old)} → {len(new)} 条（新增 {len(new - old)} 条，移除 {len(old - new)} 条）"]
        + [sign + rule for sign, changes in (("+ ", new - old), ("- ", old - new))
           for rule in sorted(changes)]
    )


def sync(manual, owned, voice, publish):
    failed = False
    for name, (url, get_rules) in SOURCES.items():
        try:
            fresh = get_rules()
            old = owned[name]
            old_effective = old | (manual & fresh)
            check_change(old_effective, fresh)
            # An existing identical or suffix-covered manual rule retains ownership.
            suffixes = {value for kind, value, *_ in manual if kind == "DOMAIN-SUFFIX"}
            candidate = {rule for rule in fresh - manual if not covered_by(rule, suffixes)}
            if not candidate:
                raise ValueError("变更后该来源将没有归属规则")
            others = set().union(*(rules for key, rules in owned.items() if key != name))
            validate(list(manual) + list(others) + list(candidate) + list(voice))
            owned[name] = candidate
            report(SOURCE_LABELS[name], diff(set(render(old).splitlines()), set(render(candidate).splitlines())))
        except ERRORS as error:
            failed = True
            report(SOURCE_LABELS[name], f"{url}\n已保留上次成功的规则。错误详情：{error}")
    globai = manual | set().union(*owned.values())
    try:
        fresh = voice_rules(fetch(VOICE))
        check_change(voice, fresh)
        validate(list(globai) + list(fresh))
        report("OpenAI 语音 IP", diff(set(render(voice).splitlines()), set(render(fresh).splitlines())))
    except ERRORS as error:
        failed = True
        report("OpenAI 语音 IP", f"{VOICE}\n已保留上次成功的规则。错误详情：{error}")
    else:
        if publish and fresh != voice:
            VOICE_TARGET.write_text(render(fresh), encoding="utf-8")
    result = render(globai)
    if publish and result != TARGET.read_bytes().decode("utf-8"):
        # The workflow validates and commits all changed rule files and ownership together.
        TARGET.write_text(result, encoding="utf-8")
        MANIFEST.write_text(manifest_text(owned), encoding="utf-8")
    return failed


def upstream_rules(data):
    rules = {line.strip() for line in data.splitlines()
             if line.strip() and not line.lstrip().startswith(("#", ";", "//"))}
    if not rules or any(not re.fullmatch(r"[A-Z][A-Z0-9-]*,.+", line) for line in rules):
        raise ValueError("第三方规则集为空或格式有误")
    return rules


def upstream_report(directory):
    directory.mkdir(parents=True, exist_ok=True)
    failed = False
    for name, url in UPSTREAMS.items():
        snapshot = directory / (name.split()[0] + ".list")
        try:
            new = upstream_rules(fetch(url))
            if snapshot.exists():
                old = upstream_rules(snapshot.read_text(encoding="utf-8"))
                if not len(old) * 3 <= len(new) * 4 <= len(old) * 5:
                    raise ValueError("第三方规则条数变化异常")
                report(name, diff(old, new))
            else:
                report(name, f"首次抓取成功，已记录 {len(new)} 条规则作为比较基准。")
            snapshot.write_text("\n".join(sorted(new)) + "\n", encoding="utf-8")
        except ERRORS as error:
            failed = True
            report(name, f"{url}\n已保留上次成功的快照。错误详情：{error}")
    return failed


def dns_status(host):
    command = ["dig", "+time=2", "+tries=1", "+noall", "+comments", host + ".", "A"]
    statuses = []
    for _ in range(2):
        try:
            response = subprocess.run(command, capture_output=True, text=True, timeout=5)
            match = re.search(r"status: ([A-Z]+)", response.stdout)
            status = match[1] if response.returncode == 0 and match else "LOOKUP_ERROR"
        except subprocess.TimeoutExpired:
            status = "TIMEOUT"
        if status == "NOERROR":
            return host, status
        statuses.append(status)
    return host, "/".join(statuses)


def dns_report(rules):
    hosts = sorted({value for kind, value, *_ in rules if kind in HOST_TYPES})
    with ThreadPoolExecutor(max_workers=24) as pool:
        findings = [f"{host}: {status}" for host, status in pool.map(dns_status, hosts)
                    if status != "NOERROR"]
    report("每周 DNS 检查", "\n".join(
        [f"检查了 {len(hosts)} 个规则域名。NXDOMAIN 表示本次解析未找到域名，仅供复核。"
         "使用通配符的服务可能没有根域名记录。本次检查未改动规则。"] + findings
    ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", default="preview",
                        choices=("check", "preview", "publish", "upstream", "dns"))
    parser.add_argument("--snapshots", type=Path)
    args = parser.parse_args()
    if args.mode == "upstream":
        if args.snapshots is None:
            parser.error("upstream 模式必须指定 --snapshots")
        return upstream_report(args.snapshots)
    manual, owned = load()
    globai = manual | set().union(*owned.values())
    if args.mode == "dns":
        dns_report(globai)
        return False
    voice = load_voice(globai)
    if args.mode == "check":
        print(f"{TARGET.name}: 已通过校验，共 {len(globai)} 条规则")
        print(f"{VOICE_TARGET.name}: 已通过校验，共 {len(voice)} 条规则")
    else:
        return 3 if sync(manual, owned, voice, args.mode == "publish") else 0
    return False


if __name__ == "__main__":
    raise SystemExit(main())
