"""测试新增规则类型、来源识别及快照维护。"""
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path

import guard_reject as g
import update_psl as psl
from reject_source import metadata, rollback
from sync_reject import validate, optimize

HEADER = """#Title: AWAvenue Ads Rule
#Homepage: https://github.com/TG-Twilight/AWAvenue-Ads-Rule
#Version: 1.7.9-release
#Update time: 2026-12-02 11:21:54 UTC+8
"""


class Extensions(TestCase):
    def test_identifiers(self):
        for text in (HEADER*2, HEADER.replace('Ads Rule','Other'), HEADER.replace('TG-', 'XX-'),
                     HEADER.replace('12-02','12-32'), HEADER.replace('1.7.9-release','?')):
            with self.assertRaises(ValueError):
                metadata(text)

    def test_numeric_version(self):
        current = metadata(HEADER)
        self.assertFalse(rollback(current, metadata(HEADER.replace('1.7.9', '1.7.10'))))
        self.assertTrue(rollback(current, metadata(HEADER.replace('1.7.9', '1.7.8'))))
        self.assertTrue(rollback(current, metadata(HEADER.replace('12-02', '12-01'))))

    def test_wildcard_structure(self):
        for name in ('ad*.example.com','*.ads.example.com','img?.example.net'):
            rule = 'DOMAIN-WILDCARD,'+name
            validate(rule)
            self.assertFalse(g.guard([rule]))
        for name in ('plain.test','*.example..org','a[0-9].*.test','*.example.com,no-resolve'):
            with self.assertRaises(ValueError):
                validate('DOMAIN-WILDCARD,'+name)

    def test_broad_wildcards(self):
        for name in ('*', '*.com','*.CN','*.*','api*.co.uk','*.github.io','example.*','*.a.ck'):
            with self.assertRaisesRegex(ValueError, '通配范围'):
                g.guard(['DOMAIN-WILDCARD,'+name])

    def test_domain_case_and_order(self):
        rows = ['DOMAIN-WILDCARD,*.Example.COM','DOMAIN-SUFFIX,EXAMPLE.COM',
                'DOMAIN,Ad.Example.com','DOMAIN-KEYWORD,AdsTest','DOMAIN,Other.TEST',
                'DOMAIN-WILDCARD,*.example.com','IP-CIDR,192.0.2.0/32']
        self.assertEqual(optimize(rows)[0], ['DOMAIN,other.test','DOMAIN-SUFFIX,example.com',
                         'DOMAIN-KEYWORD,AdsTest','DOMAIN-WILDCARD,*.example.com',rows[-1]])

    def test_snapshot_integrity(self):
        data = g.PSL.read_bytes()
        self.assertIn('co.uk', psl.inspect(data)[1])
        for invalid in (data[:500], data.replace(b'// COMMIT:', b'// Other:')):
            with self.assertRaises(ValueError):
                psl.inspect(invalid)

    def test_monthly_update(self):
        data = g.PSL.read_bytes()
        version, _ = psl.inspect(data)
        from datetime import timedelta
        fmt = '%Y-%m-%d_%H-%M-%S_UTC'
        new = data.replace(version.strftime(fmt).encode(), (version+timedelta(days=1)).strftime(fmt).encode())
        with TemporaryDirectory() as tmp:
            file, digest = Path(tmp)/'snapshot', Path(tmp)/'hash'
            file.write_bytes(data)
            digest.write_bytes(g.DIGEST.read_bytes())
            with patch.multiple(psl, PSL=file, DIGEST=digest), patch.multiple(g, PSL=file, DIGEST=digest):
                g.suffixes.cache_clear()
                try:
                    self.assertIn('无需更新', psl.update(data))
                    psl.update(new)
                    self.assertEqual(file.read_bytes(), new)
                    with self.assertRaisesRegex(ValueError,'版本未前进'):
                        psl.update(data)
                    self.assertEqual(file.read_bytes(), new)
                finally:
                    g.suffixes.cache_clear()
