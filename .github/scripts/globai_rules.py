import ipaddress
import re


HOST_TYPES = ("DOMAIN", "DOMAIN-SUFFIX")
CIDR_TYPES = ("IP-CIDR", "IP-CIDR6")
IP_TYPES = CIDR_TYPES
RULE_TYPES = (*HOST_TYPES, "URL-REGEX", *IP_TYPES, "PROCESS-NAME")
LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
HOSTNAME = re.compile(rf"{LABEL}(?:\.{LABEL})+")
APPLICATIONS = {
    ("PROCESS-NAME", f"/Applications/{app}.app/")
    for app in ("Antigravity", "ChatGPT", "Claude", "Codex", "Cursor", "Windsurf")
}
REVIEWED_URL_REGEX = r"https://www\.google\.com/.*continue=https://gemini\.google\.com.+"


def parse_rules(text, source):
    rules = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip(" \t")
        if not line or line.startswith(("#", "//", ";")):
            continue
        try:
            fields = [field.strip(" \t") for field in line.split(",")]
            rules.append(parse_rule(fields))
        except ValueError as error:
            raise ValueError(f"{source} line {number}: {error}") from error
    if not rules:
        raise ValueError(f"{source} has no rules")
    return rules


def parse_rule(fields):
    kind = fields[0]
    if kind not in RULE_TYPES:
        raise ValueError("unsupported rule type")
    if kind in IP_TYPES:
        if len(fields) != 3 or fields[2] != "no-resolve":
            raise ValueError("expected an IP matcher with no-resolve and no policy")
    elif len(fields) != 2:
        raise ValueError("expected a matcher with no extra fields or policy")

    value = fields[1]
    if kind in HOST_TYPES:
        value = value.lower()
        if not fields[1].isascii() or len(value) > 253 or not HOSTNAME.fullmatch(value):
            raise ValueError("invalid hostname; expected a multi-label ASCII hostname")
    elif kind == "URL-REGEX":
        if value != REVIEWED_URL_REGEX:
            raise ValueError("URL-REGEX changed; validate the new expression in Surge first")
    elif kind == "PROCESS-NAME":
        if not re.fullmatch(r"(?:[A-Za-z0-9][A-Za-z0-9._ -]*|/Applications/[^/,]+\.app/)", value):
            raise ValueError("unsupported process name")
    else:
        network = ipaddress.ip_network(value)
        expected = 6 if kind == "IP-CIDR6" else 4
        if network.version != expected or "/" not in value or "%" in value or not network.prefixlen:
            raise ValueError("unexpected IP address family or scope")
        value = str(network)
    return (kind, value, *fields[2:])


def covered_by(rule, suffixes):
    kind, value, *_ = rule
    if kind not in HOST_TYPES:
        return False
    labels = value.split(".")
    start = 1 if kind == "DOMAIN-SUFFIX" else 0
    return any(".".join(labels[i:]) in suffixes for i in range(start, len(labels)))


def sort_key(rule):
    kind, value, *_ = rule
    groups = (*HOST_TYPES, "URL-REGEX", "PROCESS-NAME", *IP_TYPES)
    return (0 if kind in HOST_TYPES else groups.index(kind), value)


def validate(rules):
    unique = set(rules)
    if len(unique) != len(rules):
        raise ValueError("duplicate GLOBAI rule")
    suffixes = {value for kind, value, *_ in rules if kind == "DOMAIN-SUFFIX"}
    for rule in rules:
        if covered_by(rule, suffixes):
            raise ValueError(f"covered domain rule: {rule[1]}")
    for kind in CIDR_TYPES:
        ranges = sorted(ipaddress.ip_network(value) for rule_kind, value, *_ in rules
                        if rule_kind == kind)
        for left, right in zip(ranges, ranges[1:]):
            if left.overlaps(right):
                raise ValueError(f"overlapping CIDRs: {left}, {right}")
    if not APPLICATIONS <= unique:
        raise ValueError("missing macOS application paths")


def render(rules):
    return "".join(",".join(rule) + "\n" for rule in sorted(rules, key=sort_key))
