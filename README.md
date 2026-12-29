# MinecraftServer-on-CodeXCloud

在 Codex Cloud 上开了个 Minecraft Java 26.3 的服，喊了个外地的朋友来试，能玩

主要是为了学习 Linux )

[开服笔记](docs/开服笔记.md) · [SSH 转发和存档备份](docs/转发与备份.md) · [我就拿个 watchdog](scripts/watchdog.sh)

## 还真是

翻聊天记录翻到最前面，我当时问的原话

> 怎么ssh连接你的电脑

好不容易拿手机连上去了

> ssh连上去之后可以干啥
>
> 可以拿来学linux吗

甚至中间还花了点时间研究怎么让输入法别把我敲的命令扣在候选栏里，按一下回车上屏，再按一下回车执行，明明都切英文了啊我操

后面装了个 fastfetch 看配置，speedtest 没测出来，想再装个 btop。因为我在用手机嘛，就想着能不能弄个网页看，去设置里翻了一下，还真有个「添加 HTTP 端口」

接下来这两条消息是连着的

> 可以通过这里的http端口，在云电脑是部署Minecraft，让别人进来玩吗
>
> 能带动一个200mod的整合包吗

## 127.0.0.1:25565

先说下，往那个框里填 25565 是没用的，Java 版客户端连不上 HTTP 预览

playit.gg 也试过，网页上点了批准，回到终端一直刷 `timeout waiting for pong`，我这儿没跑通。后来在 Termux 里用 SSH 把云电脑上的测试端口转到了手机，打开手机浏览器一看

```text
Minecraft TCP Test OK
```

> 我让朋友下个Minecraft26.3客户端，来试试!

嗯，地址栏里写的就是这节的标题

我成功证明了我的手机离我很近

好在手机到云电脑这段确实通了，剩下的事就是想办法让我朋友连上我的手机。最后用 Pinggy 把手机上的端口临时映射出去了

（我之前一直管这叫 frp，特地翻了一下记录，确实是 Pinggy）

```text
朋友的电脑 → Pinggy → 我的手机（Termux）→ SSH → 云端的 Minecraft
```

这期间我还很关心一件事

> 不是，这个必须得我也进服务器吗，我现在是让朋友先试试能不能进服务器

我在这局里玩的是网线 )

## 进去了

第一次其实没进去，他那边弹了个身份验证服务器宕机，我这边日志里也有

```text
Authentication servers are down. Please try again later, sorry!
```

但上面有他游戏名诶

就很神奇，我俩压根不在一个地方，他在他电脑上点一下加入服务器，我在手机上就能看见他被踢了

后面又折腾了下云端 Java 连官方认证服务用的代理和证书，正版验证开着，再试就进去了

<table>
<tr>
<td width="50%" valign="top"><strong>我跟 Codex</strong><br><br><img src="screenshots/01-termux.jpg" alt="朋友首次进服后，我把游戏截图发给 Codex，说 np，成功了"></td>
<td width="50%" valign="top"><strong>我跟朋友</strong><br><br><img src="screenshots/02-friend.png" alt="朋友发来进服截图，我回复日志看到了"></td>
</tr>
</table>

同一张图，我跟 Codex 说「np，成功了」，跟我朋友说「日志看到了」

## 总不能我手机一没电你就掉线吧

朋友说有点卡，我寻思要不换个穿透，正好我还有 NatGo 的会员，问着问着

> 等会，其实我有个美西的走bgp线路的vps，用这个会不会比frp好

……我有台公网 VPS 啊

洛杉矶的，1 核，内存 968 MB，接替我手机的工作绰绰有余。把 SSH 转发挪过去以后配了条 A 记录，朋友直接填域名就能进，我也终于敢关 Termux 了

据当事人反映，比刚才好点，撸方块还是有一点卡

行吧，SSH 能转发端口，也没法把太平洋折起来

## 后来稍微改了一下

```mermaid
flowchart LR
    P["玩家电脑"] -->|"域名 · TCP 25565"| V["洛杉矶 VPS"]
    V -->|"SSH 本地转发"| C["Codex Cloud · MC Java 版 26.3"]
    W["Watchdog V2"] -->|"守护进程"| C
    C -.->|"VPS 每 6 小时拉取"| V
    V -.->|"电脑上线补传"| D["Windows · Q 盘"]
    D -.->|"OpenList + rclone"| Q["夸克网盘"]
```

中间 Codex 额度还用完了一次，我自己接着捣鼓了好一会儿，等能接着聊了还得发张图过去问它，我现在这套东西是这么跑的吗

其实我连了两条 SSH，图上只画了游戏那条。给玩家用的那条后来交给了 VPS 上的 systemd，tmux 里那条是我自己上去敲指令的，关了没事

至于开个 MC 服怎么还开到夸克网盘去了，开之前觉得能进就行，进了又觉得这档丢了多可惜啊，就让 VPS 每 6 小时取一份，等家里电脑开机了再把最新那份补到 Q 盘（用 OpenList 和 rclone 挂的夸克）

云电脑上还有个 [watchdog.sh](scripts/watchdog.sh)，服崩了自己再开。第一版是等 10 秒再开，万一哪天真让我塞进去 200 个 mod，里面俩打架，这一宿就光看它俩打了，所以后来又加了重试上限

顺带连第二个服怎么转发也试了，两条隧道可以一起跑，重启其中一条不影响另一条。测完临时那条就撤了，原来那条还在用

翻到我自己的白名单申请了

> 帮我把我的玩家名加进白名单，xiezai233
>
> 你帮我输入，我这边不方便

批了，附本人进服证明

![后来我自己在电脑上进服截的图，夜里站在一棵树底下](screenshots/03-desktop.png)

看眼物品栏第一格

搞了 SSH、域名、进程守护、异地备份、多实例转发

**我他妈才撸了两块木头**

---

## 仓库里有啥

| 想解决的事 | 文件 |
| --- | --- |
| 崩了重启，主动停服别又爬起来 | [watchdog.sh](scripts/watchdog.sh) 和 [启动示例](scripts/start.sh.example) |
| 不进游戏，看看那头到底是不是 MC | [status.py](scripts/status.py) |
| 往正在跑的服务端发一条控制台指令 | [console.py](scripts/console.py) |
| 停服后给世界留一份带校验值的副本 | [backup-offline.sh](scripts/backup-offline.sh) |
| 一台 VPS 管多条独立 SSH 转发 | [systemd 模板](relay/minecraft-relay@.service) 和 [SSH 示例](relay/game.conf.example) |

我那套定时备份跟家里的电脑绑得有点死，怎么弄的、关机几天会漏掉哪些档，都写在[这里](docs/转发与备份.md)了。放出来的脚本是**停服备份**，别直接丢进定时任务里

个人整活，跟 OpenAI、Mojang、Microsoft 都没官方关系。想试的话先确认平台允许，遵守 [Minecraft EULA](https://aka.ms/MinecraftEULA)。云环境可能休眠或回收，别把唯一一份存档留在里面
