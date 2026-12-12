"""使用模拟数据检查发布保护和报告，禁止向外部写入。"""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import 变更检查 as audit
import 安全下载 as download
from 安全检查 import guard
from 整理规则 import optimize
from 运行测试 import verify, MINIMUM
from 同步规则 import parse

OLD = {'版本':'1.0.0','更新时间':'2026-01-01 00:00:00 UTC+8','规则数量':10,'SHA256':'a'*64}
RULES = [f'DOMAIN,a{i}.test' for i in range(10)]


class Publish(TestCase):
    def test_churn(self):
        for n in (1,2,3,4,10):
            after = RULES[n:]+[f'DOMAIN,b{i}.test' for i in range(n)]
            block, alerts, summary = audit.compare(RULES,after,OLD,OLD)
            self.assertEqual(bool(block),n>3)
            self.assertEqual(bool(alerts),1<n<=3)
            self.assertIn(f'|DOMAIN|10|10|{n}|{n}|',summary)

    def test_confirm(self):
        key = audit.confirmation(OLD,OLD,RULES,RULES)
        self.assertNotEqual(key,audit.confirmation(OLD,OLD,RULES,RULES[1:]))

    def test_dns_loss(self):
        plain = [f'IP-CIDR,192.0.2.{n}/32' for n in range(10)]
        before = [x+',no-resolve' for x in plain]
        for n in (1,2,3,10):
            block, warnings, _ = audit.compare(before,plain[:n]+before[n:],OLD,OLD)
            self.assertEqual(any('丢失' in r for r in block),n>=3)
            self.assertEqual(sum('丢失' in r for r in warnings),n)

    def test_large_ranges(self):
        for ip in ('IP-CIDR,0.0.0.0/7','IP-CIDR6,::/15'):
            with self.assertRaises(ValueError):
                guard([ip])
        with self.assertRaises(ValueError):
            guard(['IP-CIDR,0.0.0.0/8','IP-CIDR,128.0.0.0/8'])
        self.assertTrue(guard(['IP-CIDR,0.0.0.0/12']))

    def test_keywords(self):
        for word in ['COM','net','org','www']:
            with self.assertRaises(ValueError):
                guard(['DOMAIN-KEYWORD,'+word])
        self.assertEqual(2,len(guard(['DOMAIN-KEYWORD,ad','DOMAIN-KEYWORD,ads'])))

    def test_exclusion(self):
        rules = ['DOMAIN-SUFFIX,x.test','DOMAIN-KEYWORD,ads','DOMAIN-WILDCARD,a*.x.test']
        self.assertEqual(list(audit.covering('DOMAIN,ads.x.test',rules)),rules)
        self.assertFalse(list(audit.covering('DOMAIN,ax.test',rules)))
        self.assertTrue(list(audit.covering('IP-CIDR,192.0.2.8/32',['IP-CIDR,192.0.2.0/24'])))

    def test_fingerprint(self):
        newer = dict(OLD,SHA256='b'*64)
        self.assertTrue(audit.compare(RULES,RULES,OLD,newer)[1])

    def test_record(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/'info'
            for content in ('{','{}','[]',json.dumps(dict(OLD,规则数量=True)),json.dumps(dict(OLD,版本='!'))):
                path.write_text(content)
                with self.assertRaisesRegex(ValueError,'上游信息'):
                    audit.load_record(path)

    def test_conflicts(self):
        row = RULES[0]
        notes, effect = audit.manual_report({row:row},{row:row},{row:RULES[1]},set(),{row},[row])
        self.assertEqual(len(notes),4)
        self.assertIn('添加保留 1/1',effect)

    def test_duplicates(self):
        notes = []
        parse('DOMAIN,x.test\nDOMAIN,x.test','添加',notes=notes)
        self.assertIn('第 2 行',notes[0])

    def test_ipv6(self):
        rows, stats = optimize(['IP-CIDR6,2001:0db8::/32','IP-CIDR6,2001:db8::/32'])
        self.assertEqual(len(rows),1)
        self.assertIn('等价 IP 去重 1',stats)

    def test_missing_tests(self):
        for name in MINIMUM:
            with self.assertRaises(ValueError):
                verify(Counter({**MINIMUM,name:0}))

    def test_mirror(self):
        with patch.object(download,'fetch',return_value=b'com\n'):
            data = b'// COMMIT: '+b'1'*40+b'\ncom\n'
            download.check_mirror(data)
            with self.assertRaises(ValueError):
                download.check_mirror(data+b'cn\n')

    def test_download_rejected(self):
        with patch.object(download.subprocess,'run') as run:
            run.return_value.returncode=0
            run.return_value.stdout=b'text/html'
            with self.assertRaisesRegex(ValueError,'类型异常'):
                download.fetch('https://example.org',100)
            run.return_value.returncode=63
            with self.assertRaisesRegex(ValueError,'过大'):
                download.fetch('https://example.org',100)


class NetworkChanges(TestCase):
    def test_widen_many_to_one(self):
        old = [f'IP-CIDR,192.0.2.{n}/32,no-resolve' for n in (1, 7, 100)]
        new = ['IP-CIDR,192.0.2.0/24']
        reasons, notices, _ = audit.compare(RULES+old, RULES+new, OLD, OLD)
        self.assertTrue(any('3 个原有网段' in reason for reason in reasons))
        self.assertEqual(sum('丢失' in note for note in notices), 3)

    def test_split_counts_once(self):
        old = ['IP-CIDR,192.0.2.0/24,no-resolve']
        new = [f'IP-CIDR,192.0.2.{n}/26' for n in (0, 64, 128, 192)]
        self.assertEqual(set(audit.dns_losses(old, new)), set(old))
        self.assertFalse(audit.dns_losses(old, [r+',no-resolve' for r in new]))

    def test_partial_retention(self):
        old = ['IP-CIDR,192.0.2.0/24,no-resolve']
        new = ['IP-CIDR,192.0.2.0/24', 'IP-CIDR,192.0.2.0/25,no-resolve']
        self.assertEqual(set(audit.dns_losses(old, new)), set(old))
        self.assertFalse(audit.dns_losses(old, new+['IP-CIDR,192.0.2.128/25,no-resolve']))

    def test_removed_and_adjacent(self):
        old = ['IP-CIDR,192.0.2.0/25,no-resolve']
        self.assertFalse(audit.dns_losses(old, []))
        self.assertFalse(audit.dns_losses(old, ['IP-CIDR,192.0.2.128/25']))
        self.assertFalse(audit.dns_losses(old, ['IP-CIDR,192.0.2.0/24,no-resolve']))

    def test_previous_plain_survives(self):
        plain = 'IP-CIDR,192.0.2.0/24'
        protected = 'IP-CIDR,192.0.2.10/32,no-resolve'
        self.assertEqual(audit.dns_losses([plain, protected], [plain]), {protected:plain})

    def test_ipv6_last_address_and_families(self):
        old = ['IP-CIDR6,ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff/128,no-resolve']
        self.assertTrue(audit.dns_losses(old, ['IP-CIDR6,ffff:ffff:ffff:ffff::/64']))
        self.assertFalse(audit.dns_losses(['IP-CIDR,0.0.0.0/32,no-resolve'], ['IP-CIDR6,::/128']))

    def test_percentage_counts_original_networks(self):
        old = [f'IP-CIDR,192.0.2.{n}/32,no-resolve' for n in range(7)]
        for count in (6, 7):
            new = old[2:count]+['IP-CIDR,192.0.2.0/31']
            reasons, _, _ = audit.compare(RULES+old[:count], RULES+new, OLD, OLD)
            self.assertEqual(any('丢失' in r for r in reasons), count == 6)


class VersionChanges(TestCase):
    def reverted(self, a, b):
        return audit.rollback(dict(OLD, 版本=a), dict(OLD, 版本=b))

    def test_stages(self):
        stages = ['dev', 'alpha', 'beta', 'RC', 'release']
        for a, b in zip(stages, stages[1:]):
            self.assertTrue(self.reverted('1.7.9-'+b, '1.7.9-'+a))
            self.assertFalse(self.reverted('1.7.9-'+a, '1.7.9-'+b))

    def test_serial_order(self):
        self.assertTrue(self.reverted('1.7.9-rc.10', '1.7.9-rc2'))
        self.assertFalse(self.reverted('1.7.9-BETA-2', '1.7.9-beta.10'))

    def test_stable_and_build(self):
        for name in ('v1.7.9', '1.7.9-stable', '1.7.9-final+build.2', '1.7.9+build.11'):
            self.assertFalse(self.reverted('1.7.9-release', name))
            self.assertFalse(self.reverted(name, '1.7.9-release'))

    def test_base_first(self):
        self.assertFalse(self.reverted('1.7.9-release', '1.7.10-beta'))
        self.assertTrue(self.reverted('1.7.10-dev', '1.7.9-release'))

    def test_unknown_suffix(self):
        self.assertTrue(self.reverted('1.7.9', '1.7.9-preview'))
        self.assertFalse(self.reverted('1.7.9-preview', '1.7.9-test'))
