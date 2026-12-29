# MinecraftServer-on-CodeXCloud

我本来是想拿 Codex Cloud 学一下 Linux 的，后来不知道怎么回事，喊了个朋友过来陪我测 MC 服

他在外地用电脑，我这边就一部手机，连游戏都没开

**还真让他进去了 hh**

想自己试试的可以直接看 [开服笔记](docs/开服笔记.md) 和 [转发与备份](docs/转发与备份.md)，我俩玩的是 Minecraft Java 版 26.3

## 我翻了下当时的聊天记录

最开始我问的是

> 怎么ssh连接你的电脑

连上以后又问

> ssh连上去之后可以干啥
>
> 可以拿来学linux吗

其实到这里都还挺正常的，装个 fastfetch 看看配置，跑个 speedtest，结果 speedtest 上来就报 SSL 错误，网速也没测成

后来想装个 btop 玩玩，又琢磨着能不能把监控放网页上，手机打开就能看。翻设置的时候看到有个「添加 HTTP 端口」，我就顺口问了句，这地方能不能拿来开个 MC 服，让别人进来玩？

我现在看这个记录觉得最好笑的是，上一条还在问能不能开服，下一条我已经在问

> 能带动一个200mod的整合包吗

好家伙，朋友怎么进服还没整明白，整合包都惦记上了

## 有一阵子我手机还真不能关

HTTP 预览给网页用倒是挺方便，MC Java 版客户端直接往上连就不行了。我先试了 playit.gg，账号绑好了，浏览器里也点了批准，回到终端就看它一直刷 `timeout waiting for pong`

具体卡在哪儿我也没弄明白，反正那次没跑通

后来在 Termux 里用 SSH 把云电脑的端口转到手机上，开了个测试服务，手机浏览器访问 `127.0.0.1:25565`，终于看到了这么一行字

```text
Minecraft TCP Test OK
```

我立马就准备喊朋友下客户端了

等会儿，我总不能把 127.0.0.1 发给他吧？

最后拿 Pinggy 把手机上这个端口临时映射了出去。当时聊天我管这叫「手机上开了个 frp」，具体用的是 Pinggy 的 TCP 隧道，游戏数据得这么走一趟

```text
朋友的电脑 → Pinggy → 我的手机（Termux）→ SSH → 云端的 Minecraft
```

第一次连，朋友发过来的截图上写着「身份验证服务器目前处于宕机状态。请稍后再试。抱歉！」

我这边也看到了

```text
Authentication servers are down. Please try again later, sorry!
```

说实话看到这个报错我还挺高兴的，因为就在它上一行，**我看见我朋友的游戏名了**

他在自己家点了一下加入服务器，绕了这么一大圈，我手上这个破手机里居然真能看到他在连，剩下就是折腾云端 Java 访问正版认证服务时的代理和证书问题了。现在这个服开着正版验证

再后来就是这两张图，左边是我跟 Codex，右边是我跟朋友

<table>
<tr>
<td width="50%" valign="top"><strong>我跟 Codex</strong><br><br><img src="screenshots/01-termux.jpg" alt="朋友首次进服后，我把游戏截图发给 Codex，说 np，成功了"></td>
<td width="50%" valign="top"><strong>我跟朋友</strong><br><br><img src="screenshots/02-friend.png" alt="朋友发来进服截图，我回复日志看到了"></td>
</tr>
</table>

我回朋友的时候还挺淡定的，「日志看到了」

转头就去跟 AI 报喜了哈哈哈哈

## 等会，我好像有台 VPS 啊

进是进去了，朋友说有点卡。我还跟 Codex 研究了半天要不要换个内网穿透，连我自己买过会员的那家都翻出来了，聊着聊着才想起来

> 等会，其实我有个美西的走bgp线路的vps，用这个会不会比frp好

洛杉矶的，1 核，内存连 1 GB 都差一点，拿来跑我那心心念念的 200 个 mod 够呛，干我手机刚才干的活倒是正合适

于是把 SSH 挪到 VPS 上，又给它配了个域名。朋友那边改一下服务器地址就行，我这边终于可以把 Termux 关了

我问他现在怎么样，他说比刚才那次好点，撸方块还是有一点卡

……行吧，太平洋还在那儿

## 中途 Codex 额度还用完了一次

那段时间我自己又折腾了好一会儿，等额度恢复，已经得画张图跟它确认一下我现在这套东西到底是怎么跑的了

```mermaid
flowchart LR
    P["玩家电脑"] -->|"域名 · TCP 25565"| V["洛杉矶 VPS"]
    V -->|"SSH 本地转发"| C["Codex Cloud · MC Java 版 26.3"]
    W["Watchdog V2"] -->|"守护进程"| C
    C -.->|"VPS 每 6 小时拉取"| V
    V -.->|"电脑上线补传"| D["Windows · Q 盘"]
    D -.->|"OpenList + rclone"| Q["夸克网盘"]
```

我那会儿一直没捋明白，VPS 上的 tmux 到底能不能关，关了我朋友会不会跟着掉线？

后来才分清楚，给玩家走的那条 SSH 转发已经交给 VPS 上的 systemd 管了，tmux 里是我自己进控制台敲指令用的另一条 SSH 连接，随便关

至于为什么图上还有个夸克网盘……

本来就想试一下能不能开服，真有人进来以后又舍不得丢档了。偏偏我自己电脑也没法 24 小时开着，就让 VPS 每 6 小时取一份，等我回家开机，再把最新那份传到 Q 盘。Q 盘是我用 OpenList 和 rclone 挂的夸克网盘

还给 Java 搞了个 [Watchdog](scripts/watchdog.sh)，崩了能自己起来。第一版是崩一次等 10 秒再开，后来一想，万一我往里塞了个不兼容的模组，它岂不是能给我报一宿同样的错？这才加了重试上限

到最后连以后开第二个服怎么转发都试好了，两条隧道一起跑，单独重启一条，另一条照常用。测完就把临时那条撤了，第二个服还没开

这是架构改完以后，我自己在电脑上进服截的图

![夜里站在树下，物品栏第一格有两块原木](screenshots/03-desktop.png)

刚才整理截图的时候才注意到物品栏第一格

**我他妈才撸了两块木头**

---

## 顺手把能用的东西也放这儿了

| 想解决的事 | 文件 |
| --- | --- |
| 崩了重启，主动停服别又爬起来 | [watchdog.sh](scripts/watchdog.sh) 和 [启动示例](scripts/start.sh.example) |
| 不进游戏，看看那头到底是不是 MC | [status.py](scripts/status.py) |
| 往正在跑的服务端发一条控制台指令 | [console.py](scripts/console.py) |
| 停服后给世界留一份带校验值的副本 | [backup-offline.sh](scripts/backup-offline.sh) |
| 一台 VPS 管多条独立 SSH 转发 | [systemd 模板](relay/minecraft-relay@.service) 和 [SSH 示例](relay/game.conf.example) |

我自己用的在线备份牵扯到家里的挂载和定时任务，具体怎么做的写在了[这篇笔记](docs/转发与备份.md)里。仓库里的备份脚本只在停服后用，别直接往定时任务里一扔就走了

个人整活，跟 OpenAI、Mojang、Microsoft 都没官方关系。开服前记得确认平台允许这样用，遵守 [Minecraft EULA](https://aka.ms/MinecraftEULA)。云环境可能休眠或被回收，唯一一份存档可别放上面。
