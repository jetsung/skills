# Cloudflare DNS API 记录格式参考

> 加载时机：需要通过 Cloudflare API 写入/查询邮件相关 DNS 记录时读本文。

## 权限要求

token 需要 **Zone/Zone/Read + Zone/DNS/Edit** 权限，Zone 资源限定目标域名。缺权限时 API 返回 10000 错误。

## 各记录类型的 API 格式

| 记录类型 | 格式要点 |
|---|---|
| A | `{"type":"A","name":"mail.x.com","content":"<ip>","proxied":false}` |
| MX | `content` 是主机名（非 `10 mail...`），`priority` 独立字段 |
| TXT | `content` 是字符串值 |
| SRV | 用 `data` 对象：`{"priority":0,"weight":1,"port":993,"target":"mail.x.com"}` |
| CAA | 用 `data` 对象：`{"flags":0,"tag":"issue","value":"letsencrypt.org"}` |

## 写入要点

- A 记录必须 **DNS-only（proxied=false / 灰云）**——邮件协议不走 Cloudflare 代理。
- 逐条创建后可用 `dig +short @1.1.1.1 <type> <name>` 验证生效。
- MX/SPF/DKIM/DMARC/SRV/CAA 完整内容可从 Stalwart `x:Domain/get` 返回的 `dnsZoneFile` 读取（见 SKILL.md 阶段 4），脚本会自动解析写入。
- 除 Cloudflare 外的 DNS 服务商 API 格式不同，需按对应服务商文档调整；记录内容本身（MX 优先级、SPF 值、DKIM 公钥等）不变。