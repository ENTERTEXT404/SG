# DIRECT 精简候选版

本分支用于独立测试。正式订阅仍指向 MASTER。基线为 [127b646](https://github.com/ENTERTEXT404/SG/commit/127b6462660af04a8fdea50d9dccf050a5859e8e)。

| 类型 | 基线 | 候选 |
| --- | ---: | ---: |
| DOMAIN | 158 | 158 |
| DOMAIN-SUFFIX | 108,011 | 6,353 |
| IP-CIDR | 4,139 | 4,139 |
| PROCESS-NAME | 1 | 1 |
| 总数 | 112,309 | 10,651 |

## 筛选依据

仅从基线选取现有规则。保留全部精确域名、单标签后缀、国内 IPv4 和 trustd，保留指定的大陆云区域和 Apple、Microsoft 等服务条目。

参考 [V2Fly domain-list-community 固定快照](https://github.com/v2fly/domain-list-community/tree/51adeaf86cb21c3a32963d9f4a42e2e3d29f7f9c/data) 中的 cn、category-*-cn 及厂商分类，递归展开包含关系和属性筛选，将域名映射回基线中的原有精确或后缀规则。[许可证](LICENSES/v2fly-domain-list-community-MIT.txt)。补充保留部分原有的支付、出行、证书、游戏及内容分发服务后缀。用 [Sukka 公开列表](https://ruleset.skk.moe/) 中的 domestic、domestic_cdn、apple_cn、microsoft_cdn 做交叉对照。未收录用户请求日志。

## 测试边界

Surge CLI 对同时使用本地候选文件的 Host 和 Rule 测试配置返回 OK。候选版未接管设备流量。原有配置中抽查 49 个目标，候选版对它们的域名匹配范围与基线一致。这个对照不代表所有 DNS 结果和实际网络路径都一致。

域名退出名单后，查询可能改用默认 DNS。解析结果仍命中国内 IPv4 时可继续直连，未命中时按其余规则处理。使用两组 DNS 测试时，www.37.cc 在国内解析器与 Cloudflare 下的地址分属库内和库外。结果会受网络、时间和缓存影响。不要只按规则总数决定是否替换。

测试时请核对 [Host] 与 [Rule] 的 DIRECT 引用是否使用同一版本。恢复时将两处都切回 MASTER。
