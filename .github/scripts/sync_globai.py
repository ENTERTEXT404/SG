"""Maintain official GLOBAI rules. Preview by default; only publish writes rules.

The manifest owns exact published lines, never a prefix or an entire rule type.
To take a managed rule over manually, keep its list line and remove its manifest
entry in the same change. Review unusually large upstream changes against the
official source before updating the list and manifest together.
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
        raise ValueError("empty or oversized response")
    return data.decode("utf-8-sig")


def ip_rules(entries, minimum_prefix):
    """Collapse addresses separately for each family and prove set equality."""
    networks = set()
    for version, value in entries:
        if not re.fullmatch(r"[0-9a-fA-F:.]+/[0-9]{1,3}", value):
            raise ValueError(f"invalid CIDR: {value!r}")
        net = ipaddress.ip_network(value)
        if (net.version != version or net.prefixlen < minimum_prefix[version]
                or not net.is_global or net.is_multicast):
            raise ValueError(f"unexpected network: {net}")
        networks.add(net)
    if not networks:
        raise ValueError("empty IP source")
    rules = set()
    for version, kind in zip((4, 6), CIDR_TYPES):
        source = {net for net in networks if net.version == version}
        collapsed = list(ipaddress.collapse_addresses(source))
        # Every input is covered and every output can be reconstructed from inputs.
        for merged in collapsed:
            constituents = [net for net in source if net.subnet_of(merged)]
            if list(ipaddress.collapse_addresses(constituents)) != [merged]:
                raise ValueError(f"lossy CIDR merge: {merged}")
        if not all(any(net.subnet_of(merged) for merged in collapsed) for net in source):
            raise ValueError("CIDR merge omitted source addresses")
        rules.update((kind, str(net), "no-resolve") for net in collapsed)
    return rules


def voice_rules(data):
    prefixes = json.loads(data)["prefixes"]
    versions = {"ipv4Prefix": 4, "ipv6Prefix": 6}
    entries = []
    for row in prefixes:
        if not isinstance(row, dict) or len(row) != 1:
            raise ValueError("unexpected OpenAI prefix record")
        key, value = next(iter(row.items()))
        entries.append((versions[key], value))
    return ip_rules(entries, {4: 24, 6: 64})


def anthropic_rules(data):
    match = re.search(r"(?ms)^## Inbound IP addresses[ \t]*\n(.*?)^## Outbound IP addresses\s*$", data)
    if not match:
        raise ValueError("missing Anthropic inbound section")
    sections = re.split(r"(?m)^### IPv([46])[ \t]*$", match[1])
    if sections[1::2] != ["4", "6"]:
        raise ValueError("unexpected Anthropic address families")
    entries = []
    for version, body in zip(sections[1::2], sections[2::2]):
        values = re.findall(r"(?m)^`([^`]+)`[ \t]*$", body)
        if not values or re.sub(r"(?m)^`[^`]+`[ \t]*$", "", body).strip():
            raise ValueError("unexpected Anthropic CIDR format")
        entries.extend((int(version), value) for value in values)
    return ip_rules(entries, {4: 16, 6: 32})


def bedrock_rules(general, availability, inference):
    section = re.search(r'(?s)<h2 id="bedrock_region">.*?(?=<h2 id="limits_bedrock">)', general)
    if not section:
        raise ValueError("missing AWS Bedrock endpoint tables")
    hostname = (r"\bbedrock(?:-[a-z0-9-]+)?\.[a-z0-9-]+\."
                r"(?:amazonaws\.com(?:\.cn)?|api\.aws)\b")
    names = set(re.findall(hostname, section[0]))
    for service in ("bedrock", "bedrock-runtime", "bedrock-agent",
                    "bedrock-agent-runtime", "bedrock-data-automation", "bedrock-data-automation-runtime"):
        if not any(name.startswith(service + ".") for name in names):
            raise ValueError(f"missing AWS General Reference endpoints for {service}")

    # AWS publishes the inference hostname templates separately from regional availability.
    templates = ("bedrock-runtime.{region}.amazonaws.com", "bedrock-mantle.{region}.api.aws")
    inference_text = re.sub(r"<[^>]+>", "", inference)
    if any(host not in inference_text for host in templates):
        raise ValueError("AWS inference hostname templates changed")
    regions = set()
    mantle = set()
    for table in re.findall(r"(?s)<table\b[^>]*>(.*?)</table>", availability):
        headings = re.findall(r"(?s)<th>(.*?)</th>", table)
        if [re.sub(r"<[^>]+>", "", cell).strip() for cell in headings] != [
            "Region", "bedrock-runtime", "bedrock-mantle",
        ]:
            raise ValueError("AWS regional table columns changed")
        rows = re.findall(r"(?s)<tr>(.*?)</tr>", table)
        if len(rows) < 2:
            raise ValueError("empty AWS regional table")
        for row in rows[1:]:
            cells = re.findall(r"(?s)<td\b[^>]*>(.*?)</td>", row)
            if len(cells) != 3:
                raise ValueError("invalid AWS availability row")
            region = re.match(r'<code class="code">([a-z]{2}(?:-[a-z0-9]+)+-\d+)</code>', cells[0])
            flags = [re.search(r'alt="(supported|not-supported)"', cell) for cell in cells[1:]]
            if not region or not all(flags) or region[1] in regions:
                raise ValueError("invalid or duplicate AWS region")
            regions.add(region[1])
            for template, flag in zip(templates, flags):
                if flag[1] == "supported":
                    # The documented inference template applies to the listed regions.
                    host = template.format(region=region[1])
                    names.add(host)
                    if template == templates[1]:
                        mantle.add(host)
    if not mantle:
        raise ValueError("missing AWS Mantle endpoints")
    return {("DOMAIN", name) for name in names}


SOURCES = {
    "openai_voice": (VOICE, lambda: voice_rules(fetch(VOICE))),
    "anthropic_ingress": (CLAUDE, lambda: anthropic_rules(fetch(CLAUDE))),
    "aws_bedrock": (AWS_GENERAL, lambda: bedrock_rules(
        fetch(AWS_GENERAL), fetch(AWS_GUIDE + "endpoints-region-availability.html"),
        fetch(AWS_GUIDE + "endpoints.html"),
    )),
}

SOURCE_LABELS = {
    "openai_voice": "OpenAI 语音 IP",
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
        raise ValueError("GLOBAI is not canonical")
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if set(data) != set(SOURCES):
        raise ValueError("unexpected ownership sources")
    owned = {name: set(parse_rules("\n".join(lines), name)) for name, lines in data.items()}
    current_rules = set(rules)
    claimed = set()
    for name, source_rules in owned.items():
        kinds = {"DOMAIN"} if name == "aws_bedrock" else set(CIDR_TYPES)
        if (any(rule[0] not in kinds for rule in source_rules)
                or not source_rules <= current_rules or claimed & source_rules
                or len(source_rules) != len(data[name])):
            raise ValueError(f"invalid ownership: {name}")
        claimed.update(source_rules)
    return current_rules - claimed, owned


def check_change(old, fresh):
    if not fresh:
        raise ValueError("empty source")
    for kind in {rule[0] for rule in old | fresh}:
        previous = {rule for rule in old if rule[0] == kind}
        incoming = {rule for rule in fresh if rule[0] == kind}
        limit = max(2, len(previous) // 4)
        if (previous and not incoming) or max(len(previous - incoming), len(incoming - previous)) > limit:
            raise ValueError(f"unexpected {kind} change (+{len(incoming - previous)} / "
                             f"-{len(previous - incoming)}; limit {limit})")
        if kind in CIDR_TYPES:
            old_count = sum(ipaddress.ip_network(rule[1]).num_addresses for rule in previous)
            new_count = sum(ipaddress.ip_network(rule[1]).num_addresses for rule in incoming)
            if new_count * 4 > old_count * 5 or new_count * 4 < old_count * 3:
                raise ValueError(f"unexpected {kind} address coverage ({old_count} → {new_count})")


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


def sync(manual, owned, publish):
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
                raise ValueError("no owned rules would remain")
            others = set().union(*(rules for key, rules in owned.items() if key != name))
            validate(list(manual) + list(others) + list(candidate))
            owned[name] = candidate
            report(SOURCE_LABELS[name], diff(set(render(old).splitlines()), set(render(candidate).splitlines())))
        except ERRORS as error:
            failed = True
            report(SOURCE_LABELS[name], f"{url}\n已保留上次成功的规则。错误详情：{error}")
    result = render(manual | set().union(*owned.values()))
    if publish and result != TARGET.read_bytes().decode("utf-8"):
        # The workflow stages these two files in one Git commit after revalidating.
        TARGET.write_text(result, encoding="utf-8")
        MANIFEST.write_text(manifest_text(owned), encoding="utf-8")
    return failed


def upstream_rules(data):
    rules = {line.strip() for line in data.splitlines()
             if line.strip() and not line.lstrip().startswith(("#", ";", "//"))}
    if not rules or any(not re.fullmatch(r"[A-Z][A-Z0-9-]*,.+", line) for line in rules):
        raise ValueError("empty or malformed third-party rule set")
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
                    raise ValueError("unexpected third-party rule count")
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
            parser.error("upstream requires --snapshots")
        return upstream_report(args.snapshots)
    manual, owned = load()
    if args.mode == "check":
        print(f"{TARGET.name}: 已通过校验，共 {len(manual) + sum(map(len, owned.values()))} 条规则")
    elif args.mode == "dns":
        dns_report(manual | set().union(*owned.values()))
    else:
        return 3 if sync(manual, owned, args.mode == "publish") else 0
    return False


if __name__ == "__main__":
    raise SystemExit(main())
