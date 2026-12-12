"""在临时目录中验证发布保护，绝不覆盖正式列表。"""
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import 同步规则 as sync
from 安全检查 import guard, public_suffix


class GuardTests(unittest.TestCase):
    def test_suffix(self):
        for name in ('COM', 'cn', 'co.uk', 'com.cn', 'github.io', 'a.ck', 'ck', 'xn--fiqs8s'):
            self.assertTrue(public_suffix(name), name)
        for name in ('www.ck', 'example.com', 'test.github.io', 'a.example.co.uk'):
            self.assertFalse(public_suffix(name), name)

    def test_global_routes(self):
        for rule in ('IP-CIDR,0.0.0.0/0,no-resolve', 'IP-CIDR6,::/0'):
            with self.assertRaisesRegex(ValueError, '全部地址'):
                guard([rule])

    def test_warnings(self):
        self.assertEqual(len(guard(['DOMAIN-KEYWORD,api', 'DOMAIN-KEYWORD,ad',
                                    'IP-CIDR,1.0.0.0/8', 'IP-CIDR6,2001:db8::/32'])), 4)
        self.assertFalse(guard(['DOMAIN-KEYWORD,abcd', 'IP-CIDR,192.0.2.0/24']))

    def test_single_character(self):
        for value in ('a', '1', '.', '广'):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, '单字符'):
                guard(['DOMAIN-KEYWORD,' + value])

    def test_punctuation(self):
        for value in ('...', '-_.*', '。！？', '**'):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, '纯标点'):
                guard(['DOMAIN-KEYWORD,' + value])
        self.assertEqual(len(guard(['DOMAIN-KEYWORD,a.', 'DOMAIN-KEYWORD,ads'])), 2)
        self.assertFalse(guard(['DOMAIN-KEYWORD,-ad.']))

    def test_full_ipv4_with_overlap(self):
        with self.assertRaisesRegex(ValueError, 'IPv4 全部地址'):
            guard(['IP-CIDR,192.0.0.0/2', 'IP-CIDR,0.0.0.0/1,no-resolve',
                   'IP-CIDR,0.0.0.0/2', 'IP-CIDR,128.0.0.0/2'])

    def test_full_ipv6(self):
        with self.assertRaisesRegex(ValueError, 'IPv6 全部地址'):
            guard(['IP-CIDR6,8000::/1,no-resolve', 'IP-CIDR6,::/1'])

    def test_separate_families_and_overlap(self):
        guard(['IP-CIDR,0.0.0.0/8', 'IP-CIDR6,8000::/32',
               'IP-CIDR,0.0.0.0/9', 'IP-CIDR,0.128.0.0/9'])

    def test_single_address_gap(self):
        from ipaddress import ip_network
        for kind, network, gap in [('IP-CIDR', '0.0.0.0/0', '192.0.2.1/32'),
                                   ('IP-CIDR6', '::/0', '2001:db8::1/128')]:
            rules = [f'{kind},{n}' for n in ip_network(network).address_exclude(ip_network(gap))]
            with self.assertRaisesRegex(ValueError, "覆盖过大"):
                guard(rules)
            with self.assertRaisesRegex(ValueError, '全部地址'):
                guard(rules + [f'{kind},{gap}'])

    def test_sort_repeat(self):
        rows = ['IP-CIDR,12.0.0.1/32', 'DOMAIN,z.test', 'DOMAIN,a.test', 'IP-CIDR,2.0.0.1/32']
        result = sync.optimize(rows)[0]
        self.assertEqual(result, [rows[i] for i in (2, 1, 3, 0)])
        self.assertEqual(sync.optimize(result)[0], result)


class Publication(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.source = root / 'input'
        self.final = root / 'out'
        self.info = root / 'info'
        self.info.write_text('{"SHA256":"0000000000000000000000000000000000000000000000000000000000000000","规则数量":2,"版本":"1.0.0","更新时间":"2026-01-01 00:00:00 UTC+8"}')
        self.final.write_text('DOMAIN,a.test\nDOMAIN,b.test\n')
        for p in (patch.multiple(sync, SOURCE=self.info, OUTPUT=self.final, MANUAL=root),
                  patch.dict(os.environ, {}, clear=True)):
            p.start()
            self.addCleanup(p.stop)
        self.rules = ['DOMAIN,a.test', 'DOMAIN,b.test']

    def generate(self, custom='', exclude='', replace='', total=None, raw='', final='', risk=True):
        for name, value in [('手动添加', custom), ('手动排除', exclude), ('手动修正', replace)]:
            (self.source.parent / f'{name}.list').write_text(value)
        n = len(self.rules) if total is None else total
        self.source.write_text('#Title: AWAvenue Ads Rule\n#Homepage: https://github.com/TG-Twilight/AWAvenue-Ads-Rule\n#Version: 1.1.0\n#Update time: 2026-01-02 00:00:00 UTC+8\n'+f'#Total lines: {n}\n' + '\n'.join(self.rules))
        os.environ.update(CONFIRMED_COUNT=raw, CONFIRMED_FINAL_COUNT=final)
        # 两行样本只改一行就超过 30%，按用例明确模拟确认，数量和硬性保护仍独立检查。
        os.environ['CONFIRMED_CHANGE'] = ''
        with redirect_stdout(io.StringIO()) as log:
            if risk:
                try:
                    sync.sync(self.source)
                except ValueError:
                    import re
                    token = re.search(r'确认码 `([a-f0-9]{64})`', log.getvalue())
                    if not token:
                        raise
                    os.environ['CONFIRMED_CHANGE'] = token[1]
                else:
                    return log.getvalue()
            sync.sync(self.source)
        return log.getvalue()

    def reject(self, reason, **kwargs):
        before = self.final.read_bytes(), self.info.read_bytes()
        with self.assertRaisesRegex(ValueError, reason):
            self.generate(**kwargs)
        self.assertEqual(before, (self.final.read_bytes(), self.info.read_bytes()))

    def test_incomplete(self):
        self.reject('声明数量', total=3, raw='2', final='2')

    def test_empty(self):
        self.reject('结果为空', exclude='\n'.join(self.rules), final='0')
        self.rules.clear()
        self.reject('上游规则为空')

    def test_duplicate_collapse(self):
        self.rules = ['DOMAIN,a.test'] * 997
        self.info.write_text(json.dumps({**json.loads(self.info.read_text()), '规则数量': 997}))
        self.final.write_text(''.join(f'DOMAIN,x{i}.test\n' for i in range(975)))
        self.reject('最终规则从 975 条变为 1 条', raw='997')
        self.reject('实际数量 1', final='2')
        self.generate(final='1')
        self.assertEqual(self.final.read_text(), 'DOMAIN,a.test\n')

    def test_independent_confirmations(self):
        self.rules.append('DOMAIN,c.test')
        self.reject('最终规则', raw='3')
        self.reject('上游从', final='3')
        self.generate(raw='3', final='3')
        self.assertEqual(json.loads(self.info.read_text())['规则数量'], 3)
        self.assertEqual(self.final.read_text().splitlines(), self.rules)

    def test_final_limit(self):
        for n in (70, 130):
            sync.check_count(n, 100, '', '最终规则')
        for n in (69, 131):
            with self.assertRaisesRegex(ValueError, '最终规则'):
                sync.check_count(n, 100, '', '最终规则')

    def test_public_suffix_all_sources(self):
        danger = 'DOMAIN-SUFFIX,com'
        self.reject('公共后缀', custom=danger, final='3')
        self.reject('公共后缀', replace=self.rules[0]+' => '+danger)
        self.rules[0] = danger
        self.reject('公共后缀', raw='2', final='2')
        self.generate(exclude=danger, custom='DOMAIN,safe.test')
        self.assertNotIn(danger, self.final.read_text())

    def test_repair(self):
        bad = 'IP-CIDR,192.0.2.1/32,no-reslove'
        good = bad.replace('reslove', 'resolve')
        self.rules[0] = bad
        self.reject('上游规则 第 6 行')
        self.reject('手动修正.list 第 1 行', replace=bad+' => '+bad)
        self.generate(replace=bad+' => '+good)
        self.assertIn(good, self.final.read_text())
        self.rules[0] = good
        self.assertIn('已包含修正结果', self.generate(replace=bad+' => '+good))

    def test_custom_validation(self):
        self.reject('手动添加.list 第 2 行', custom='# 注释\nDOMIAN,a.test')
        self.reject('手动排除.list 第 1 行', exclude='IP-CIDR,1.2.3.4/35')

    def test_warning_publishes(self):
        self.rules[0] = 'DOMAIN-KEYWORD,api'
        self.assertIn('关键词过短', self.generate())
        self.assertIn('DOMAIN-KEYWORD,api', self.final.read_text())

    def test_bad_rule_cannot_be_hidden_by_suffix(self):
        self.rules = ['DOMAIN-SUFFIX,example.org', 'DOMAIN,ad.example.org,wrong']
        self.reject('上游规则 第 7 行', final='1')

    def test_replacement_exclusion(self):
        self.generate(replace='DOMAIN,a.test => DOMAIN,c.test', exclude='DOMAIN,c.test',
                      custom='DOMAIN,d.test')
        self.assertEqual(self.final.read_text(), 'DOMAIN,b.test\nDOMAIN,d.test\n')

    def test_manual_reminders(self):
        log = self.generate(exclude='DOMAIN,x.test', replace='DOMAIN,y.test => DOMAIN,z.test')
        self.assertIn('排除未命中', log)
        self.assertIn('修正未命中', log)

    def test_no_change(self):
        self.generate()
        before = self.final.read_bytes()
        self.generate()
        self.assertEqual(before, self.final.read_bytes())

    def test_confirmations_do_not_override_keyword_guard(self):
        self.reject('单字符', custom='DOMAIN-KEYWORD,.', raw='2', final='3')
        self.reject('纯标点', replace='DOMAIN,a.test => DOMAIN-KEYWORD,---')

    def test_coverage_after_manual_changes(self):
        self.rules = ['IP-CIDR,0.0.0.0/1', 'DOMAIN,a.test']
        other = 'IP-CIDR,128.0.0.0/1,no-resolve'
        self.reject('IPv4 全部地址', custom=other, raw='2', final='3')
        self.reject('覆盖过大', exclude=self.rules[0], custom=other)
        other = 'IP-CIDR,128.0.0.0/8,no-resolve'
        self.generate(exclude=self.rules[0], custom=other)
        self.assertIn(other, self.final.read_text())

    def test_wildcard_sources(self):
        self.rules[0] = 'DOMAIN-WILDCARD,a?.example.com'
        self.generate(replace=self.rules[0]+' => DOMAIN-WILDCARD,b*.example.com')
        self.assertIn('DOMAIN-WILDCARD,b*.example.com', self.final.read_text())
        self.generate(exclude=self.rules[0], custom='DOMAIN-WILDCARD,*.Ads.Example.org')
        self.assertIn('DOMAIN-WILDCARD,*.ads.example.org', self.final.read_text())
        self.assertNotIn(self.rules[0], self.final.read_text())

    def test_case_after_exact_match(self):
        self.rules[0] = 'DOMAIN,AdS.Test'
        self.generate(replace='DOMAIN,AdS.Test => DOMAIN,New.Test', custom='DOMAIN,new.test')
        self.assertEqual(self.final.read_text(), 'DOMAIN,b.test\nDOMAIN,new.test\n')

    def test_rollback_notice(self):
        self.info.write_text('{"SHA256":"0000000000000000000000000000000000000000000000000000000000000000","规则数量":2,"版本":"2.0.0","更新时间":"2026-02-01 00:00:00 UTC+8"}')
        self.reject('回退', risk=False)
        self.assertIn('回退', self.generate())

    def test_diff_report(self):
        self.rules[0] = 'DOMAIN,new.test'
        log = self.generate()
        for value in ('新增 1 条，删除 1 条，净变化 +0 条', 'DOMAIN,a.test', 'DOMAIN,new.test'):
            self.assertIn(value, log)

    def test_public_keyword_all_sources(self):
        bad = 'DOMAIN-KEYWORD,.com'
        self.reject('公共后缀作为关键词', custom=bad, final='3')
        self.reject('公共后缀作为关键词', replace=self.rules[0]+' => '+bad)
        self.rules[0] = bad
        self.reject('公共后缀作为关键词', raw='2', final='2')
        self.generate(exclude=bad, custom='DOMAIN,example.com')
        self.assertNotIn(bad, self.final.read_text())

    def test_release_to_beta_needs_confirmation(self):
        self.info.write_text(json.dumps({'规则数量': 2, 'SHA256': '0'*64,
                                         '版本': '1.1.0-release', '更新时间': '2026-01-01 00:00:00 UTC+8'}))
        with patch.object(sync, 'metadata', return_value={
                '版本': '1.1.0-beta', '更新时间': '2026-01-02 00:00:00 UTC+8'}):
            self.reject('回退', risk=False)
            self.assertIn('已按本次内容确认', self.generate())
