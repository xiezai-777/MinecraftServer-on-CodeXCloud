# MinecraftServer-on-CodeXCloud

在 Codex Cloud（Linux + Java 25）上部署 **Minecraft Java 26.3** 服务端，配合 VPS 的 SSH 本地端口转发对外联机

## 架构

```mermaid
flowchart LR
    P["玩家客户端"] -->|"域名 · TCP 25565"| V["VPS (systemd)"]
    V -->|"SSH LocalForward"| C["Codex Cloud · MC Java 26.3"]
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
| [scripts/status.py](scripts/status.py) | Minecraft Java Server List Ping 探测，不查 SRV |
| [scripts/console.py](scripts/console.py) | 通过 `console.fifo` 向 Watchdog 托管的进程发单行指令 |
| [scripts/backup-offline.sh](scripts/backup-offline.sh) | 停服打包 `world/`，输出 `SHA256SUMS` 和 `READY` 标记 |
| [relay/minecraft-relay@.service](relay/minecraft-relay@.service) | VPS 多实例 SSH 转发 `systemd` 模板 |
| [relay/game.conf.example](relay/game.conf.example) | OpenSSH `LocalForward` 配置示例，默认绑回环 |
| [docs/开服笔记.md](docs/开服笔记.md) | 服务端部署、Watchdog 运维、状态表与停服步骤 |
| [docs/转发与备份.md](docs/转发与备份.md) | VPS 转发配置、多实例、排障与备份恢复 |
| [tests/](tests/) | 守护与工具脚本的本地单元测试，纯模拟环境 |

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

## 注意事项

- 与 OpenAI、Mojang、Microsoft 无关，部署前确认平台条款并遵守 [Minecraft EULA](https://aka.ms/MinecraftEULA)
- 云端沙盒可能随时休眠或回收，别把唯一存档留在里面
- [scripts/backup-offline.sh](scripts/backup-offline.sh) 只支持停服后跑，别直接丢进定时任务
