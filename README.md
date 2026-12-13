# SG · Surge 规则集

## 规则订阅

复制「订阅地址」列的链接，填入 Surge 的 `RULE-SET`。四个文件均保留原路径。

| 用途 | 订阅地址 | 查看内容 |
| --- | --- | --- |
| 直连 | [DIRECT.list](https://raw.githubusercontent.com/ENTERTEXT404/SG/MASTER/RULE-SET/DIRECT.list) | [查看直连规则](RULE-SET/DIRECT.list) |
| 局域网 | [LAN.list](https://raw.githubusercontent.com/ENTERTEXT404/SG/MASTER/RULE-SET/LAN.list) | [查看局域网规则](RULE-SET/LAN.list) |
| 广告拦截 | [REJECT.list](https://raw.githubusercontent.com/ENTERTEXT404/SG/MASTER/RULE-SET/REJECT.list) | [查看拦截规则](RULE-SET/REJECT.list) |
| 代理 | [GLOBAI.list](https://raw.githubusercontent.com/ENTERTEXT404/SG/MASTER/RULE-SET/GLOBAI.list) | [查看代理规则](RULE-SET/GLOBAI.list) |

## 手动管理拦截规则

点击名单名称直接编辑。每行一条，提交到 `MASTER` 后自动重新生成 `REJECT.list`。直接修改生成文件的内容会在下一次同步时被覆盖。

| 编辑名单 | 什么时候用 | 示例 |
| --- | --- | --- |
| [手动添加](https://github.com/ENTERTEXT404/SG/edit/MASTER/RULE-SET/手动规则/手动添加.list) | 上游没有，自己长期拦截 | `DOMAIN,ads.example.com` |
| [手动排除](https://github.com/ENTERTEXT404/SG/edit/MASTER/RULE-SET/手动规则/手动排除.list) | 从上游移除一条规则 | `DOMAIN-SUFFIX,example.com` |
| [手动修正](https://github.com/ENTERTEXT404/SG/edit/MASTER/RULE-SET/手动规则/手动修正.list) | 仅在原规则存在时替换 | `IP-CIDR,192.0.2.1/32 => IP-CIDR,192.0.2.1/32,no-resolve` |

**优先级**　手动添加 ＞ 手动排除 ＞ 手动修正 ＞ 上游。

排除和修正要从[上游原文](https://raw.githubusercontent.com/TG-Twilight/AWAvenue-Ads-Rule/main/Filters/AWAvenue-Ads-Rule-Surge-RULE-SET.list)复制整行，区分大小写。修正左侧可保留上游错误，右侧须通过校验。替换前后都会检查排除名单。排除一条规则后，其他后缀或关键词规则仍可能拦截同一域名。

## 自动维护

| 任务与运行记录 | 北京时间 | 作用 |
| --- | --- | --- |
| [同步拦截规则](https://github.com/ENTERTEXT404/SG/actions/workflows/同步拦截规则.yml) | 每天 08:00 | 拉取秋风广告规则，应用手动名单并发布有变化的结果 |
| [维护公共后缀表](https://github.com/ENTERTEXT404/SG/actions/workflows/维护公共后缀表.yml) | 每月 2 日 03:20 | 校验并更新本地快照，供每日规则检查使用 |

两项任务均可手动运行，共用发布队列。手动运行保持 `source=manual`。Cloudflare 每天北京时间 08:00 调用工作流（`source=cloudflare`），过渡期保留 GitHub 08:00 原生定时。GitHub 08:30 检查漏跑。三者按北京时间每天 08:00 划分同步周期，已有实际同步成功时跳过，补跑单独记录。查询失败时停止并报错。手动和仓库变更触发不参与去重。后缀表有实际变更并发布后，自动触发一次规则复查。

**遇到暂停时**，先看本次运行摘要的分类增删、手动名单命中和风险原因。正常手动运行请留空全部确认项。只有核实变更合理后才填写超限的数量和摘要显示的内容确认码。确认码绑定旧版、候选规则和上游信息，内容变化后需重新核对。规则格式和危险范围保护不可放行。

**运行记录** 可在规则同步的 Actions 页面下载每次成功同步的 JSON 变更明细，保留 90 天。完整文件历史见 [Git 提交](https://github.com/ENTERTEXT404/SG/commits/MASTER/RULE-SET/REJECT.list)。[自动维护状态检查](https://github.com/ENTERTEXT404/SG/actions/workflows/失败通知.yml) 在任务失败时创建仓库 Issue，若已有同一任务的未关闭提醒则追加评论。通知仅含任务、状态和运行链接，修复后可关闭。

日常同步只更新拦截规则及[上游信息](.github/运行记录/上游信息.json)。

<details>
<summary>查看规则整理顺序与发布保护</summary>

- 上游原始数量与上次成功同步的原始数量比较。最终数量与仓库中上一版 REJECT.list 的行数比较。任一增减超过 30% 就暂停。
- 新增、删除分别除以上一版条数，任一超过 10% 提醒，超过 30% 暂停。即使总量相同也检查。上游版本号或更新时间回退暂停，同版本文件 SHA-256 变化提醒。先比较数字版本，同号时按 dev、alpha、beta、rc、正式版递增，阶段序号按数字比较。无后缀、release、stable、final 和 ga 等同，忽略 + 后的构建信息。未知后缀按低于已知阶段处理，未知后缀之间不判先后。摘要分别显示最多 500 条新增和删除，完整明细见归档。
- 新增无 `no-resolve` 的 IP 规则时提醒。分别对比 IPv4、IPv6 地址范围。旧版带参地址在新版仍被拦截、却只剩无参规则覆盖时，按受影响的旧网段计数。扩大、缩小和拆分均检查，同一旧网段只计一次，完全移除的地址不计。受影响的旧网段至少 3 条，或至少 2 条且达到旧版带参网段总数的 30% 时暂停。不会自动补写参数或合并网段。
- IPv4 和 IPv6 分开计算覆盖总量，重叠部分只计一次，跨参数检查。分别达到 /12、/32 的地址总量时提醒，达到 /7、/15 时禁止。不改变最终网段。
- 禁止公共后缀及危险通配范围，阻止单字符、纯标点、带点的公共后缀关键词及 `com`、`net`、`org`、`www`。其余 2～3 字符关键词仅提醒。
- 手动名单会报告重复行、冲突、未命中与最终保留情况。排除后复查具体域名的后缀、关键词及通配符覆盖，对 IP 检查单条网段完整包含。报告只供核对，不会反向改写名单。
- 两路下载仅允许 HTTPS，规则上限 2 MiB，后缀表 4 MiB。公共后缀表与 GitHub 上同一提交交叉比对，无法核实就保留上次快照。
- DOMAIN-WILDCARD 支持星号和问号，例如 `DOMAIN-WILDCARD,ads*.example.com`。最后一个通配符所在标签之后必须保留完整的非公共域名。通配规则独立排序，只对相同模式去重，不推断覆盖关系。
- 手动排除和修正仍按上游原文精确匹配。随后将 DOMAIN、DOMAIN-SUFFIX 和 DOMAIN-WILDCARD 的域名统一转小写再去重。关键词原样保留。
- 保留相邻网段，不做关键词覆盖精简。输出顺序为 DOMAIN、DOMAIN-SUFFIX、DOMAIN-KEYWORD、DOMAIN-WILDCARD、IP-CIDR、IP-CIDR6。

- 后缀表缺少[关键条目](.github/脚本/更新公共后缀表.py)、变更超过 10% 或未通过测试时保留旧版。其他删除项会在运行摘要中列出。

</details>

## 维护入口

[工作流](.github/workflows) · [脚本](.github/脚本) · [测试](.github/测试) · [数据库](.github/数据库) · [运行记录](.github/运行记录) · [来源与许可](NOTICE.md)

在仓库根目录运行测试。

```sh
python3 -B .github/脚本/运行测试.py
```
