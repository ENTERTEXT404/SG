# 第三方来源与许可

## 秋风广告规则

[REJECT.list](RULE-SET/REJECT.list) 基于 TG-Twilight 及项目贡献者维护的 [AWAvenue 秋风广告规则](https://github.com/TG-Twilight/AWAvenue-Ads-Rule)。[上游订阅原文](https://raw.githubusercontent.com/TG-Twilight/AWAvenue-Ads-Rule/main/Filters/AWAvenue-Ads-Rule-Surge-RULE-SET.list) 随 main 分支更新。

本仓库自 2026-12-12 起（北京时间）对上游规则进行修改。处理包括去除注释、应用手动名单、检查拦截范围、去重、精简已被覆盖的域名和 IP 网段、分类排序。各次修改日期和内容见[文件提交记录](https://github.com/ENTERTEXT404/SG/commits/MASTER/RULE-SET/REJECT.list)。规则文件保留纯文本格式。

上游规则及本仓库分发的修改版 REJECT.list 按 [GNU GPL 第 3 版](LICENSES/AWAvenue-GPL-3.0.txt) 提供，不附带担保。随修改版再分发时请一并保留来源、修改说明及许可证。上游[许可证原文](https://github.com/TG-Twilight/AWAvenue-Ads-Rule/blob/b70d71b65b83e0c152641bb6bb4dcf5375e286b7/LICENSE)随仓库提供。根目录 [Unlicense](LICENSE) 适用于本仓库自有的同步和整理脚本，不替代第三方授权。

## 公共后缀表

[本地快照](.github/数据库/公共后缀表.dat) 取自 [Public Suffix List 官方下载](https://publicsuffix.org/list/public_suffix_list.dat)，保留原文和声明，按 [MPL 2.0](LICENSES/MPL-2.0.txt) 提供。当前版本和提交号见快照头部。快照仅用于检查规则，未嵌入订阅。

## 国内 IPv4 网段

[DIRECT.list](RULE-SET/DIRECT.list) 的国内 IPv4 网段取自 [Yifan Gao 的 china-operator-ip 数据快照](https://github.com/gaoyifan/china-operator-ip/blob/37cb5af80d33d9b354d317a3c8c2d4bcfd794533/china.txt)，转换为 Surge 的 IP-CIDR 格式。[MIT 许可](LICENSES/china-operator-ip-MIT.txt)随仓库提供。

## DIRECT 域名

[来源与核验记录](DIRECT-audit.md)列出了历史同步来源、上游快照、云服务区域调整和待复核条目。
