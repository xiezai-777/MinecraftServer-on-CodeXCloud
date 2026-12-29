# MinecraftServer-on-CodeXCloud

> 我问 Codex 怎么学 Linux。几个小时后，我在给两块原木做异地备份。

**Minecraft Java 26.3** · 手机起步 · 异地联机成功 · 服务器跑在 Codex Cloud

[想抄作业](docs/开服笔记.md) · [只拿守护脚本](scripts/watchdog.sh) · [看看转发怎么配](docs/转发与备份.md)

## 得从一个很正经的问题说起

我最开始问的是：

> 可以拿来学linux吗

我当时确实很想学。手机上装好 Termux，敲了几次 SSH，终于看到 Debian 的命令行。装个 fastfetch 看看配置，再研究研究 btop 怎么用。

然后我看到了一个按钮。

**添加 HTTP 端口。**

我跟 Codex 商量了一下，能不能往里填个 25565，让我朋友进来玩 Minecraft。

学 Linux 的事先放一放。

## 手机上能打开，朋友怎么进不来？

我一度在手机浏览器里看到了非常振奋人心的一行字。

```text
Minecraft TCP Test OK
```

地址栏里写着 `127.0.0.1:25565`。

现在回头看就很好笑。我在自己手机上访问自己手机的本地端口，成功证明了我的手机离我很近。

当时我用 SSH 把云端端口转到了手机。这个测试有用，至少手机到云端测试程序这段通了。但朋友人在外地，他电脑上的 `127.0.0.1` 是他自己。云平台给我的 HTTP 预览入口也不能直接接 Java 版客户端的游戏协议。

于是开始折腾内网穿透。

- **playit.gg**　账号绑了，程序批准了，后台服务就绪了。接下来屏幕上全是 `timeout waiting for pong`。那次在这个环境里没跑通，原因没查死。
- **Pinggy**　我把手机上那个端口临时挂了出去。这回朋友点了连接，云端日志里真出现了他的名字。

紧跟着就是一句：

```text
Authentication servers are down. Please try again later, sorry!
```

操。路修通了，售票处下班了。

这次报错倒帮了大忙。既然服务端已经在验他是谁，那他的连接确实从外地穿过了我的手机，到了云电脑。后来单独排查了 Java 访问官方认证服务时的代理和证书问题。现在这台服开着正版验证。

## 「进去了」

当时大概是这么一条路。平时聊天我把这个叫临时 FRP，这次实际用的是 Pinggy 的 TCP 隧道。

```text
朋友的电脑 → Pinggy → 我的手机（Termux）→ SSH → 云端的 Minecraft
```

朋友给我发来一张游戏截图。我回了四个字。

> 他：进去了<br>
> 我：日志看到了

再看看我跟 Codex 说的是什么。

<table>
<tr>
<td width="50%" valign="top"><strong>我跟 Codex</strong><br><br><img src="screenshots/01-termux.jpg" alt="朋友首次进服后，我把游戏截图发给 Codex，说 np，成功了"></td>
<td width="50%" valign="top"><strong>我跟朋友</strong><br><br><img src="screenshots/02-friend.png" alt="朋友发来进服截图，我回复日志看到了"></td>
</tr>
</table>

对朋友冷静得像个值班网管，转头就去跟 AI 报喜了。

还有件事。我当时甚至特意问了句，朋友要进去的话，**是不是还得我先进去？**

是的，这个服的第一位玩家比服主更早知道这服到底长什么样。

## 总不能我手机一没电，你就掉虚空吧

朋友说有点卡。我这才想起来，我自己还有台洛杉矶的 VPS。

一核，差不多 1 GB 内存。让它跑 Java 有点为难它了，转发倒是可以试试。于是我把手机从游戏流量中间摘掉，改成 VPS 主动连云电脑，给朋友一个固定地址。

```mermaid
flowchart LR
    P["玩家电脑"] -->|"域名 · TCP 25565"| V["洛杉矶 VPS"]
    V -->|"SSH 本地转发"| C["Codex Cloud · Java 26.3"]
    W["Watchdog V2"] -->|"守护进程"| C
    C -.->|"VPS 每 6 小时拉取"| V
    V -.->|"电脑上线补传"| D["Windows · Q 盘"]
    D -.->|"OpenList + rclone"| Q["夸克网盘"]
```

VPS 上让 systemd 管游戏隧道，tmux 留给我开控制台。现在我可以安心关掉终端了。朋友的评价大意是，比刚才好点，撸方块还是有一点卡。

行吧，SSH 能转发端口，也没法把太平洋折起来。

## 我到底什么时候才开始玩？

我本来打算这就上号，结果又想到几个问题。

**服崩了怎么办？** 写了个 [Watchdog](scripts/watchdog.sh)。第一版每 10 秒拉起来一次。后来一想，万一装了个不兼容的模组，这玩意能坚持不懈地把同一个错误再给我表演一宿。于是有了退避、重试上限、日志轮转和状态检查。

**云电脑哪天没了怎么办？** 让 VPS 定时拉存档。家里电脑开机后再把最新一份补到 Q 盘，背后挂的是夸克网盘。电脑关三天，中间那些被轮换掉的版本就没了。这是拿恢复时间点换 VPS 磁盘空间，别照抄完了才发现没法回到昨晚。

**万一以后还想再开个服呢？** 把 systemd 转发做成了多实例模板，临时拉第二条隧道，测完独立启停又撤了。老服继续走原来的转发。第二个服？还没开。

然后，终于轮到我自己坐到电脑前面了。

![架构改完后，我用自己的电脑进了服。天已经黑了，背包里有两块原木](screenshots/03-desktop.png)

看左下角物品栏。

搞了 SSH、域名、进程守护、异地备份、多实例转发。

**我他妈才撸了两块木头。**

---

## 能拿走什么

| 想解决的事 | 文件 |
| --- | --- |
| 崩了重启，主动停服别又爬起来 | [watchdog.sh](scripts/watchdog.sh) 和 [启动示例](scripts/start.sh.example) |
| 不进游戏，看看那头到底是不是 MC | [status.py](scripts/status.py) |
| 往正在跑的服务端发一条控制台指令 | [console.py](scripts/console.py) |
| 停服后给世界留一份带校验值的副本 | [backup-offline.sh](scripts/backup-offline.sh) |
| 一台 VPS 管多条独立 SSH 转发 | [systemd 模板](relay/minecraft-relay@.service) 和 [SSH 示例](relay/game.conf.example) |

这里放的是整理过的公开版。自家那套在线冻结、定时拉取和网盘补传写了[实现思路和坑](docs/转发与备份.md)，公开备份脚本只做停服备份。

个人整活记录，和 OpenAI、Mojang、Microsoft 没有官方关系。请在有权使用且允许此用途的环境里实验，遵守平台规则和 [Minecraft EULA](https://aka.ms/MinecraftEULA)。云环境可能休眠、回收或改变网络能力，别把唯一一份世界留在里面。
