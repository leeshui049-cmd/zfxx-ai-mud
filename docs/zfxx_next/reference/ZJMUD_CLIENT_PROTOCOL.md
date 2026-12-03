# ZJMUD / ZY 客户端协议参考（内核实现口径）

> 来源：`D:/迅雷下载/zjmud.h`、`D:/迅雷下载/指间MUD最新转义协议(utf-8).txt`、教程 `zjmud转zymud教程/`（`hp1.c`、`mycmds.c`、`look.c`）、oracle 抓包（`tmp/oracle_samples/`）与客户端反编译（`tools/client_patch/_work/unpacked`）。
> 帧格式：`\x1b` + 3 位通道号 + payload；`$zj#` 是条目分隔，`$br#` 是标签内换行；行尾由会话层补（telnet `\r\n` / ws `\n`）。

## 1. 登录/握手

- 服务端 `\n` + `ver1.0,<ZJKEY 随机串>\n`，客户端回 `crypt(ZJKEY, str[2..3])`；校验过发 `版本验证成功\n`。
- 账号行 `账号║密码║密文║email`；密文 = `crypt(ZJKEY,账号)+crypt(ZJKEY,密码)`。
- `SYSY"0007\n"` 老角色登录成功；`SYSY"0008\n"` 新角色建角。
- `ZJTMPSAY`（ESC015）用于登录/临时提示；`ZYCLIENTSTATUS`（611）开关网络状态/帧率；`ZYSYSEXIT`（609）延时回登录。

## 2. 房间/世界（0xx）

| 通道 | 宏 | 含义 | 格式 |
|---|---|---|---|
| 001 | `INPUTTXT` | 输入框 | `提示$zj#命令$txt#` |
| 002 | `ZJTITLE` | 房间标题 | `NOR+标题+NOR` |
| 003 | `ZJEXIT` | 出口/动作按钮 | `键:标签$zj#…`（可带尾随 `$zj#`） |
| 004 | `ZJLONG` | 房间长描述 | `NOR+文本+NOR` |
| 005 | `ZJOBIN` | 物件/NPC 列表 | `显示名:look /路径$zj#…` |
| 006 | `ZJBTSET` | 底部按钮集 | `bN:标签$br#说明:命令$zj#…` |
| 007 | `ZJOBLONG` | 长文本面板 | 标题 + `$br#` 属性/正文 |
| 008 | `ZJOBACTS` | 一列动作 | `$1,4,10,32#标签:命令$zj#…` |
| 009 | `ZJOBACTS2` | 多列动作 | `$3或4,4,10,32#标签:命令$zj#…`（尾随 `$zj#`） |
| 011 | `ZJMAPTXT` | 地图 | `color_filter(help/mapall)`，`$br#` 换行 |
| 013 | `ZJMORETXT` | 单帧分页 | 全部行，`$br#` 连接，无页脚 |
| 015 | `ZJTMPSAY` | 临时提示 | 一句；可带/不带 `NOR` |
| 021 | `ZJTTMENU` | 快捷栏 | `标签:命令$zj#…` |
| 022 | `ZJCHARHP` | 他者血条 | `look /路径$zj#qi:eff_qi:max_qi` |

## 3. ZY 新协议（6xx，客户端支持，内核此前未实现）

| 通道 | 宏 | 含义 | 格式 |
|---|---|---|---|
| 600 | `ZYRIGHTBTN` | 方向键右侧按钮 | `mycmds menu:菜单$zj#…` |
| 601 | `ZYHPTXT` | **个人状态栏** | `\n` + `look /路径` + `$zj#` + `气血.cur:cur/eff/max:#c71417ff║内力…║精神…║潜能…║怒气…║食物…║饮水…║精力…║经验…` + `\n`；战斗中追加 `忙乱` 与 `敌：名字/三围` |
| 602 | `ZYCHARHP` | 同房他者状态 | `\n` + `look /路径` + `$zj#` + `气血…║内力…║精神…` + `\n` |
| 603 | `ZYFIGHTBTN` | 战斗界面按钮 | `b1:命令:mycmds reset 1$zj#…`，固定 11/12 个；未设置用 `bN:未设置$br#(长按设置):skills:mycmds reset N` |
| 604 | `ZYHANDLERBTN` | 操作面板按钮 | `标签$br#副标题:命令$zj#…` |
| 605 | `ZYCLEARSCREEN` | 清空主界面 | 直接发 |
| 606 | `ZYRIGHTMENU` | 右侧菜单 | `标签:命令$zj#…`；无命令=分栏 |
| 607 | `ZYVOICE` | 语音界面 | `语音:[voice]$zj#…`（未实现） |
| 608 | `ZYPROGRESS` | 自定义进度条 | `经验.cur:cur/cur/limit:#color` |
| 610 | `ZYSTATUSINFO` | 通知栏文本 | 直接发（Web 无效） |
| 611 | `ZYCLIENTSTATUS` | 网络状态/帧率 | `开启`/`关闭` |
| 612 | `ZYSELECT` | 组件提示框 | `.mainChannelView|说明$zj#…` |
| 613 | `ZYATTACK` | 攻击伤害展示 | `look /路径$zj#伤害文案$zj##ff4444$zj#1500` |
| 614 | `ZYSKILL` | 技能展示界面 | 抓包确认（待补） |
| 615 | `ZYSTORYTEXT` | 逐字剧情 | `文本$zj#速度ms$zj#背景色`，`close` 关闭 |
| 616 | `ZYVIBRATE` | 震动 | 毫秒数 |
| 617 | `ZYBTSET` | 无限按钮集 | `标签$br#说明:命令$zj#…`（无 bN） |
| 618 | `ZYKJ` | 快捷键区域 | 直接发 |
| 1085 | `ZYMAP` | 地图查看框 | 地图协议头 |

## 4. 客户端行为要点（反编译确认）

- ESC005 左栏条目 → 点击发 `look /路径`；ESC007/008/009 驱动 NPC 面板（正文 + 两列动作）；ESC010 是对话界面，但**原服无生产者**（0 调用点，客户端仅消费）。
- 方向格发**裸方向**（`north`/`east`…），不是 `go north`。
- 022/602 都由 `$zj#` 后的 `look /路径` 绑定左栏条目；602 是新版他者状态，022 是旧版，客户端“新旧只显示一个”。
- 601 与旧 `ZJHPTXT` 同理：客户端只显示一个；内核应默认发 601。
- 按钮点击统一走 `mudsocketd.mudout(tag)`；`tag` 即按钮命令原文（可含空格，如 `learn ouyang ke 技能`）。

## 5. 实现状态（内核）

- 已接：001/002/003/004/005/006/007/008/009/011/013/015/021/022（独立模块 `zfxx_kernel/esc/`，逐字节对拍）。
- 本批新增：600/601/602/603/604/606/617 模块与发送（状态栏/按钮），见 `kernel/evidence/esc_channels/`。
- 未接：010（原服无生产者）、607（语音）、614（技能展示待抓包）、610/611/612/615/616 视需求接线。

## 6. 使用建议

- 新增任何面板/按钮前，先查本表选对通道；不要用 006 硬拼 ZY 按钮（分栏/长按语义会丢）。
- 状态类数值优先 601/602（新客户端），022 保留兼容。
- 所有帧格式以本表 + `esc/` 模块测试为准；不要凭记忆拼 `$zj#`/`$br#`。
