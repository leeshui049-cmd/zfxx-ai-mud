# TANGMEN 实时运行基线与可运行性核查 v4

- **采集日期：** 2026-11-20（Asia/Shanghai）。
- **范围：** 只读核查本机进程、TCP 监听、工作区启动脚本/配置、驱动元数据和隔离目录元数据；没有启动 TANGMEN/FluffOS，没有连接或操作角色，没有读取存档内容或 token 值。
- **写入：** 仅新增本报告。未修改正式覆盖索引、旧源码、配置或隔离数据。
- **证据标签：** OBSERVED = 本轮命令直接观察；STATIC = 文件/源码静态事实；UNKNOWN = 当前无法从本机证据确认。

## 结论摘要

OBSERVED 本机采集时没有匹配 TANGMEN/FluffOS 或工作区运行路径的非 shell 进程；TCP 监听表中没有 3300、3310、23300、23310，四个 127.0.0.1 端口探测均为 False。所以当前可报告的是**本机服务未运行**，不是旧日志/历史隔离运行事实。

STATIC 工作区 .\TANGMEN 的旧 mudlib 根配置为 3300；AI gateway 头文件配置 3310。发现两个独立临时副本 tmp\isolated_lab_20261119 和 tmp\growth_caps_semantics_20261120\runtime_lab，各自配置 23300/23310。二者都有非空 data、log 目录，来源与其中对象是否全是临时测试角色未核实；没有读取内容。它们不是空白 fixture，当前也没有目标端口监听。

UNKNOWN 本机目录 .\TANGMEN 是否对应任何正式服主机/正式服务。目录名、配置和数据文件本身不能证明其生产身份；本轮没有探测任何外部主机。正式服真实在线状态、驱动成功启动、preload 完成、3310 实际绑定地址、token 有效性及真人/MCP live 兼容均未验证。未运行 start-64.bat 或 tangmen.exe。

## 1. 本轮运行态快照

### 进程与监听

命令（过滤 server 名称及工作区可执行路径/命令行，排除当前 PowerShell 命令壳）：

~~~powershell
Get-CimInstance Win32_Process | Where-Object {
  $_.Name -notmatch '^(pwsh|powershell)(\.exe)?$' -and (
    $_.Name -match 'tangmen|fluffos|ldmud' -or
    ($_.ExecutablePath -and $_.ExecutablePath.StartsWith('.\',[System.StringComparison]::OrdinalIgnoreCase)) -or
    ($_.CommandLine -and $_.CommandLine.IndexOf('.\ai\',[System.StringComparison]::OrdinalIgnoreCase) -ge 0)
  )
}
~~~

输出：空结果；本轮符合筛选条件的候选进程数为 0。进程查询退出码 0。

命令：

~~~powershell
Get-NetTCPConnection -State Listen |
  Where-Object { $_.LocalPort -in 3300,3310,23300,23310 }
~~~

原始结果：No listener on target ports 3300/3310/23300/23310；退出码 0。

Test-NetConnection -ComputerName 127.0.0.1 -Port <port> -InformationLevel Quiet 的本轮输出：

~~~text
127.0.0.1:3300 reachable=False
127.0.0.1:3310 reachable=False
127.0.0.1:23300 reachable=False
127.0.0.1:23310 reachable=False
~~~

这是本机当前端口连通性结果，不代表外部服务器状态、历史运行或服务端防火墙规则。

### 文件元数据

~~~text
TANGMEN\data: files=158 bytes=365826 newest=2026/11/19 23:19:56
TANGMEN\log: files=132 bytes=12891161 newest=2026/11/19 23:03:28
tmp\isolated_lab_20261119\data: files=29 bytes=19311 newest=2026/11/20 12:00:55
tmp\isolated_lab_20261119\log: files=5 bytes=2733 newest=2026/11/20 11:55:21
tmp\growth_caps_semantics_20261120\runtime_lab\data: files=29 bytes=19311 newest=2026/11/20 12:00:55
tmp\growth_caps_semantics_20261120\runtime_lab\log: files=5 bytes=2733 newest=2026/11/20 12:22:46
~~~

上表仅为目录中文件数、总字节数和最新 mtime；没有读取 .o、日志正文或角色字段。两临时副本根目录均未观察到 reparse point；这不构成对硬链接、其他卷挂载、ACL 或数据来源的完整证明。

## 2. 启动入口与工作区服务边界

### 本地旧 mudlib 根 .\TANGMEN

- TANGMEN/config.hell:2,12-16,24,34：文件注释标为 “MudOS 0.9.20” 自定义运行配置；port number 为 3300、mudlib directory 为 ./、日志目录为 /log、master 为 /adm/single/master。版本注释不等于已识别的驱动构建版本。
- TANGMEN/start-64.bat:4-11：先用 tasklist /nh|find /i "tangmen.exe" 按全机进程名检查；若没有匹配则执行相对路径 fluffos64\tangmen.exe config.hell，之后约每 9 秒轮询。脚本未自行切换到脚本所在目录，也没有 3300/3310 readiness、preload 健康检查或端口探测。正确工作目录是其隐含前置条件；相同文件名的另一实例也会影响此全机进程名守卫。
- 驱动文件 TANGMEN/fluffos64/tangmen.exe 存在，5,343,091 bytes，mtime 2016-04-15；Windows FileVersion/ProductVersion 元数据为空。运行目录中可见随附 DLL。两个隔离副本中的 driver SHA-256 均与此文件相同：C661E3A2EC03DE145F3AF7BAB7DFA2736687BB459B918048BBEED3AC1A995535。未调用该二进制，不能据文件存在或 hash 相同断言可启动。
- TANGMEN/adm/etc/preload:29-30 包含 aistated 与 aigatewayd；这是静态启动意图，不是本机当前 preload 成功证据。
- TANGMEN/include/aigateway.h:7-11 定义 gateway v1、3310、daemon/state 路径及 token 文件路径。TANGMEN/adm/daemons/aigatewayd.c:75-83,100-110,136-153 静态显示启动时读 token；缺失/空值时拒绝监听；通过 socket_bind(fd, AI_GATEWAY_PORT) 创建 listener，但调用未显式给出 host。代码注释提及 loopback，不能据此确认实际监听地址。本轮没有读取 token 值或检验有效性。
- ai/mud_client.py:44-48 默认连接 127.0.0.1:3300 和 127.0.0.1:3310；这是客户端默认目标，不是服务端在线证据。

### 两个临时副本

本轮在 tmp 下发现的 config.hell 共两份，配置摘要如下：

~~~text
.\TANGMEN\config.hell: port=3300; mudlib=./
.\tmp\isolated_lab_20261119\config.hell: port=23300; mudlib=./
.\tmp\growth_caps_semantics_20261120\runtime_lab\config.hell: port=23300; mudlib=./
~~~

两份副本的 include\aigateway.h 均静态配置 23310；目录根、配置、data 和 log 路径与 TANGMEN 分开。驱动二进制与主工作区 TANGMEN 目录 hash 相同，start-64.bat 和 preload 文件 hash 也相同；每个副本都带有自己的配置和文件树。临时副本的 start-64.bat 仍按全机 tangmen.exe 名称守卫，且使用相对路径，因此不可把脚本存在当作已安全或成功启动。两副本共用 23300/23310，不能同时占用这组 listener 端口。

**边界判断：** 当前可确认的是本机文件树彼此独立且端口配置不同；无法确认临时数据来源、角色是否均为 disposable fixture、NTFS hardlink/ACL/运行身份隔离，也不能确认 .\TANGMEN 是正式服 mudlib 而非工作副本。正式服务器主机/部署路径需另有可核实证据。

## 3. 可运行性判定

| 项目 | 本轮判定 | 依据/限制 |
|---|---|---|
| 驱动与依赖文件存在 | OBSERVED | 驱动及 DLL 文件存在，副本 driver 与主目录 SHA-256 相同。 |
| 配置可静态定位 | OBSERVED | 主目录端口 3300；两个临时副本端口 23300；daemon 常量为 3310/23310。 |
| 当前本机 FluffOS/TANGMEN 进程 | OBSERVED 未发现 | 进程快照无匹配项；不能推广到外部主机。 |
| 当前本机目标 listener | OBSERVED 未发现 | 四个目标端口均无 TCP listener，localhost 探测失败。 |
| driver 能否成功启动、编译/加载 mudlib | UNKNOWN | 未执行 driver；版本元数据空白；静态配置不等于启动成功。 |
| preload/gateway ready、绑定地址、token 有效 | UNKNOWN | 无运行中 listener；仅有静态源码，token 内容未读取。 |
| 玩家客户端/MCP live 登录和玩法 | UNKNOWN | 未连接 3300/3310；离线 fixture 与历史日志不升级为 runtime 证据。 |
| 正式服当前状态 | UNKNOWN | 本机 workspace 的进程与端口查询无法识别或探测正式服主机。 |

未执行 start-64.bat、tangmen.exe config.hell、任何登录/游戏动作，也未重跑含 29 个 data 文件的隔离目录；本轮不产生隔离运行/角色行为结论。

## 4. 对正式覆盖索引的建议（本代理未修改索引）

1. COV-041 readiness：建议状态继续为 需要补写。可将本报告加到证据引用，注明“2026-11-20 本机无进程/四端口 listener；当前无法验证 ready”；启动脚本仍只有全局进程名轮询，无健康检查，不能标为 已重写并验证 或 已有等价实现并验证。
2. COV-040 logging-security：建议保持 需要补写。本轮确认源码的 socket_bind 未给 host 参数，但没有 listener，实际绑定地址仍应记 无法确认；源码/历史日志不能替代当前隔离运行检查。
3. 将正式部署身份、远端服务状态、临时目录中数据来源继续单列为 无法确认，不要把 tmp 路径命名、静态端口配置、文件存在、离线测试或历史 log mtime 当成正式服或完整隔离证据。
4. 当前没有产生能升级全量兼容、真人/AI 共用权威规则、存档兼容或整体验收状态的 runtime 证据。

## 5. 尚未解决的 UNKNOWN

- 正式服的主机、部署目录、进程标识、监听地址和当前运行状态。
- 本机驱动可否正常启动、确切 FluffOS 版本、所有 preload 结果与 MudOS 配置兼容性。
- 3310 最终 bind 地址/IPv4/IPv6 可达范围、运行时 peer 校验、token 文件当前有效状态及权限。
- 两个临时副本的 29 个 data 文件来源/角色性质、是否与其他数据通过 hardlink 或其他方式共享，以及它们是否可清空。
- 本机以外的端口/防火墙/网络路径、真实玩家客户端和 MCP 的实时握手、玩法与恢复行为。

