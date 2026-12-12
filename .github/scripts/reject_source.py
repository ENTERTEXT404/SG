"""检查上游标识并生成变更摘要。"""
import re
from datetime import datetime

TITLE = 'AWAvenue Ads Rule'
HOME = 'https://github.com/TG-Twilight/AWAvenue-Ads-Rule'
TIME_FORMAT = '%Y-%m-%d %H:%M:%S UTC+8'


def metadata(text):
    def field(key):
        hits = re.findall(r'^#' + re.escape(key) + r':[ \t]*(.*)$', text, re.M)
        if len(hits) != 1:
            raise ValueError(f'上游字段 {key} 缺失或重复')
        return hits[0].strip()

    if field('Title') != TITLE or field('Homepage').rstrip('/') != HOME:
        raise ValueError('上游标题或项目地址不符')
    version = field('Version')
    if not re.fullmatch(r'v?\d+(?:\.\d+){1,3}(?:[-+][a-zA-Z0-9.+-]+)?', version):
        raise ValueError('上游版本格式异常')
    stamp = field('Update time')
    try:
        datetime.strptime(stamp, TIME_FORMAT)
    except ValueError:
        raise ValueError('上游更新时间格式异常') from None
    return {'version': version, 'updated': stamp}


def rollback(old, new):
    def parts(v):
        nums = re.match(r'v?([0-9.]+)', v)[1].split('.')
        return tuple(map(int, nums)) + (0,) * (4-len(nums))
    return (parts(new['version']) < parts(old['version']) or
            datetime.strptime(new['updated'], TIME_FORMAT) < datetime.strptime(old['updated'], TIME_FORMAT))


def changes(before, after):
    previous, current = set(before), set(after)
    added, removed = sorted(current-previous), sorted(previous-current)
    rows = [f'### 最终规则变更\n\n新增 {len(added)} 条，删除 {len(removed)} 条，净变化 {len(after)-len(before):+d} 条。']
    for label, lines in [('新增', added), ('删除', removed)]:
        if lines:
            rows.append(f'\n<details><summary>{label} {len(lines)} 条</summary>\n')
            rows.extend(f'- `{line}`' for line in lines[:500])
            if len(lines) > 500:
                rows.append('仅展示前 500 条，完整变更请查看提交记录。')
            rows.append('\n</details>')
    return '\n'.join(rows)+'\n'
