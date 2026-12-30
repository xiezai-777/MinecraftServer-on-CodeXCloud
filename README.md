# MinecraftServer-on-CodeXCloud

在 Codex Cloud 上跑 Minecraft Java 服务端，用 VPS 的 SSH 本地端口转发和朋友异地联机

第一次开的是原版 26.3（Java 25），后来换了 Fabric 1.21.1（Java 21），另开了个新世界。仓库里的开服步骤和启动示例还是按原版 26.3 写的

第一次让朋友试服，他发来一张「身份验证服务器目前处于宕机状态」的截图。我正准备去查隧道，低头一看，服务端日志里连他游戏名都有了（

最后给 Java 配了代理和证书，他就进去了。遇到同款报错可以先看[正版验证与代理](docs/正版验证与代理.md)，能正常进服的直接跳过

<details>
<summary>后来 Fabric 服装了哪些模组？</summary>

Lithium、FerriteCore、Krypton、ModernFix、Noisium、ServerCore，另外装了 spark 看性能，还有 Fabric API。这个组合只在我这套 1.21.1 环境用过，仓库没打包模组和存档

</details>

## 目前我所用的架构

```mermaid
flowchart LR
    P["玩家客户端"] -->|"域名 · TCP 25565"| V["VPS (systemd)"]
    V -->|"SSH LocalForward"| C["Codex Cloud · Fabric 1.21.1"]
    W["watchdog.sh"] -->|"进程守护 / 巡检"| C
    C -.->|"每 6h 拉取"| V
    V -.->|"开机补传"| D["Windows · Q 盘"]
    D -.->|"OpenList + rclone"| Q["夸克网盘"]
```

## 文件说明

| 路径 | 作用 |
| --- | --- |
| [scripts/watchdog.sh](scripts/watchdog.sh) | 守护进程，负责启动前检查、崩溃退避重启、巡检和日志轮转 |
| [scripts/start.sh.example](scripts/start.sh.example) | 启动示例，默认 `-Xms512M -Xmx3G` |
| [scripts/auth/](scripts/auth/) | 用服务端的 Java 检查认证接口，按需构建 HTTPS 代理适配器 |
| [scripts/status.py](scripts/status.py) | Minecraft Java Server List Ping 探测，不查 SRV |
| [scripts/console.py](scripts/console.py) | 通过 `console.fifo` 向 Watchdog 托管的进程发单行指令 |
| [scripts/backup-offline.sh](scripts/backup-offline.sh) | 停服打包 `world/`，输出 `SHA256SUMS` 和 `READY` 标记 |
| [relay/minecraft-relay@.service](relay/minecraft-relay@.service) | VPS 多实例 SSH 转发 `systemd` 模板 |
| [relay/game.conf.example](relay/game.conf.example) | OpenSSH `LocalForward` 配置示例，默认绑回环 |
| [docs/开服笔记.md](docs/开服笔记.md) | 服务端部署、Watchdog 运维、状态表与停服步骤 |
| [docs/转发与备份.md](docs/转发与备份.md) | VPS 转发配置、多实例、排障与备份恢复 |
| [tests/](tests/) | 守护与工具脚本的本地单元测试，本地模拟环境 |

## 文档与测试

- 云端部署与运维 [docs/开服笔记.md](docs/开服笔记.md)
- SSH 转发与备份 [docs/转发与备份.md](docs/转发与备份.md)
- 本地测试

```bash
python3 -B -m unittest discover -s tests -v
```

<details>
<summary>实测截图</summary>

![桌面端进服截图](screenshots/03-desktop.png)

</details>
