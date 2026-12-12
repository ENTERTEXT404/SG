"""下载限时、限流量，并通过另一发布渠道核对后缀表。"""
from pathlib import Path
import subprocess
import re
import sys

UPSTREAM = 'https://raw.githubusercontent.com/TG-Twilight/AWAvenue-Ads-Rule/main/Filters/AWAvenue-Ads-Rule-Surge-RULE-SET.list'
PSL = 'https://publicsuffix.org/list/public_suffix_list.dat'


def fetch(url, limit):
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder)/'download'
        proc = subprocess.run(['curl','-fsSL','--proto','=https','--proto-redir','=https',
            '--retry','3','--retry-max-time','85','--connect-timeout','10','--max-time','40',
            '--max-filesize',str(limit),'-o',str(target),'-w','%{content_type}',url],capture_output=True)
        if proc.returncode:
            reason = {6:'域名解析失败',7:'无法连接',22:'HTTP 状态异常',28:'请求超时',35:'TLS 连接异常',
                      60:'证书异常',63:'文件过大'}.get(proc.returncode,'下载失败')
            raise ValueError(f'{reason}，curl 错误码 {proc.returncode}')
        mime = proc.stdout.decode().partition(';')[0].lower().strip()
        if mime not in ('text/plain','application/octet-stream','application/x-ns-proxy-autoconfig'):
            raise ValueError(f'下载文件类型异常：{mime}')
        if not 0 < target.stat().st_size <= limit:
            raise ValueError('下载为空或超出体积限制')
        return target.read_bytes()


def check_mirror(data):
    ids = re.findall(rb'^// COMMIT: ([a-f0-9]{40})$', data, re.M)
    if len(ids) != 1:
        raise ValueError('官网快照缺少唯一提交编号')
    mirror = fetch('https://raw.githubusercontent.com/publicsuffix/list/'+ids[0].decode()+
                   '/public_suffix_list.dat', 4194304)
    def body(content):
        return [row for row in content.splitlines() if row.strip() and
                not row.startswith((b'// COMMIT:', b'// VERSION:'))]
    if body(data) != body(mirror):
        raise ValueError('官网快照与上游 GitHub 对应提交内容不一致')
    print('官网与 GitHub 同一提交交叉核对通过。')


if __name__ == '__main__':
    try:
        if sys.argv[1] == '规则':
            content = fetch(UPSTREAM, 2097152)
        else:
            content = fetch(PSL, 4194304)
            check_mirror(content)
        Path(sys.argv[2]).write_bytes(content)
    except (OSError, ValueError) as error:
        print(f'::error::{error}，保留旧版。')
        sys.exit(1)
