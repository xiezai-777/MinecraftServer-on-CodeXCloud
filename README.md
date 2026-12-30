# MinecraftServer-on-CodeXCloud

在 Codex Cloud 上部署 Minecraft Java 服务端，通过 VPS 的 SSH 本地端口转发提供公网入口。仓库包含进程守护、状态查询、控制台、停服备份脚本和 systemd 转发模板。

## 部署环境

| 用途 | 服务端 | Java | 说明 |
| --- | --- | --- | --- |
| 仓库部署示例 | Minecraft 原版 26.3 | 25 | [开服笔记](docs/开服笔记.md)和启动脚本以此版本为准 |
| 当前实例 | Fabric 1.21.1 | 21 | 使用新建世界，启动方式见 [Fabric 配置](docs/正版验证与代理.md#5-fabric-与其他加载器) |

<details>
<summary>Fabric 1.21.1 服务端模组</summary>

- **性能优化**　Lithium、FerriteCore、Krypton、ModernFix、Noisium、ServerCore
- **性能分析**　spark
- **依赖**　Fabric API

仓库不包含模组文件或世界存档。

</details>

## 运行架构

```mermaid
flowchart LR
    P["玩家客户端"] -->|"域名 · TCP 25565"| V["VPS (systemd)"]
    V -->|"SSH LocalForward"| C["Codex Cloud · Fabric 1.21.1"]
    W["watchdog.sh"] -->|"进程守护 / 巡检"| C
    C -.->|"VPS 每 6 小时拉取"| V
    V -.->|"Windows 登录后及每 30 分钟补传"| D["Windows · Q 盘"]
    D -.->|"OpenList + rclone"| Q["夸克网盘"]
```

实线表示游戏连接和进程管理，虚线表示当前实例的异地备份流程。仓库提供停服备份脚本，在线备份与补传流程见[转发与备份](docs/转发与备份.md)。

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
| [relay/game.conf.example](relay/game.conf.example) | OpenSSH `LocalForward` 配置示例，默认监听回环地址 |
| [tests/](tests/) | Watchdog、认证适配器和工具脚本的本地测试 |

## 文档与测试

- [开服笔记](docs/开服笔记.md) — 环境准备、首次启动和 Watchdog 运维
- [转发与备份](docs/转发与备份.md) — SSH 隧道、多实例配置与存档恢复
- [正版验证与代理](docs/正版验证与代理.md) — 排查 `Authentication servers are down`，检测 Java 出站连接与 TLS 证书链

在仓库根目录运行本地测试

```bash
python3 -B -m unittest discover -s tests -v
```

<details>
<summary>原版 26.3 联机截图</summary>

![桌面端进服截图](screenshots/03-desktop.png)

</details>
