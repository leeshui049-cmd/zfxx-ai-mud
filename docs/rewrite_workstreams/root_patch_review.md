# TANGMEN AI/MCP 控制面 patch 审查

日期：2026-11-20

## 范围与结论

审查对象仅为本次控制面 patch：ai/mcp_server.py、ai/mud_client.py、build/lpc/adm/daemons/aistated.c、TANGMEN/adm/daemons/aistated.c、两份被改测试及同步文档；基线是 tmp/rewrite_transaction_20261119/original/。未操作真实服、真实角色、账号、令牌或存档，也未重启服务。

**结论：Block（仅针对当前 AI/MCP 事件、绑定和动作控制 patch）。** 发现 4 个需要修复的可靠性/控制权问题，另有 2 个中低严重度问题和相应测试缺口。LPC 镜像/GB18030 生成路径在离线验证中通过，但这不等同于真实服热加载或全项目重写完成。

## Findings

[HIGH] 异角色 terminal 事件会撤销当前 GatewayClient 绑定

File: ai/mud_client.py:775-787

Issue: _handle_line() 收到 unbound/logout 时，无论事件中的 char 是否等于当前 bound_char，都会先执行 self.bound_char = None 并递增 _binding_generation。上层 Session._ingest_event() 虽会在 ai/mcp_server.py:402-404 过滤异角色事件，但此时 GatewayClient 的控制权已经被撤销。延迟的旧角色事件因此会把新角色的后续 snapshot/exec 变成未绑定；在 bind 竞态中还会阻止本应成功的本地绑定恢复。

Offline reproduction（GatewayClient._handle_line() 直调，无 socket）：

    MISMATCH None 1

其中当前 bound_char 初始为 char-b，输入为带 char-a 的 logout；期望是保留 char-b。

Fix: 在修改 bound_char/generation 前，对带 char 的 terminal 消息与当前绑定做匹配；异角色消息只进入事件回调，不得撤销当前绑定。对没有 char 的旧协议消息保留现有兼容分支，并增加真实 reader/socketpair + Session 回归测试。

[HIGH] mud_action 把前置拒绝报告成“已执行且结果不确定”

Files: ai/mcp_server.py:839-850, ai/mcp_server.py:914-926

Issue: 新增的 PRE_EXECUTION_ERROR_CODES 只在 mud_execute() 中区分了前置拒绝与未知错误；mud_action() 随后捕获所有 ToolError，统一返回 executed: true、verification.status: "unknown"、reason_code: "transport_uncertain"，并写成“命令已发出”。例如 not_bound/bad_request 在网关前置阶段明确没有调用 force_me()，但调用方会得到错误的已执行/不确定结论，可能据此重复执行或错误地不重复执行。

Offline reproduction（fake Gateway 的 execute() 仅抛 GatewayError(code="not_bound")）：

    PREEXEC True unknown transport_uncertain

Fix: 让 mud_execute() 返回带 phase/code 的结构化异常（或引入专用 PreExecutionRejected），由 mud_action() 对前置拒绝返回 executed: false、verification.status: "rejected" 和稳定的 reason_code；仅 timeout/closed/internal 等可能发生在发送后或处理中的错误才返回 unknown。补充 mud_action 包装层测试，而不只测试直接 mud_execute。

[HIGH] terminal 后切换角色会复用旧角色事件缓存

Files: ai/mcp_server.py:405-418, ai/mcp_server.py:730-744

Issue: terminal 事件处理先把 self.char 置为 None。随后 mud_bind() 仅在 self.char and self.char != target 时清空 _events、_cursor、_dropped 和 _implicit_delivered；terminal 后该条件恒为假。新角色绑定成功后，旧角色的 text/logout 事件仍留在同一缓存并可由 mud_events(since=0) 返回，dropped/cursor 也会污染新角色的流。

Offline reproduction（两个合成角色、fake Gateway）：

    ROLE_CACHE [1, 2]

其中 seq 1/2 是旧角色在 terminal 前后的事件，随后绑定 char-b，新角色仍读到 [1, 2]。

Fix: 保存 terminal 前的 binding epoch/角色，绑定切换时无论 self.char 是否已清空都重置缓存和游标；更稳妥的是给缓存项附 binding epoch/char，并在读取时只返回当前 epoch。补充“terminal 后显式切换角色”的测试。

[HIGH] 隐式游标的去重集合无上界，长期会绕过 2000 条事件缓存的内存界限

Files: ai/mcp_server.py:348, ai/mcp_server.py:382-386, ai/mcp_server.py:1013-1018

Issue: _events 有 EVENT_BUFFER_SIZE 上限，但 _implicit_delivered 是不断追加的 set[int]，只在 close、网关 boot 变化等少数路径清空；每个持续调用隐式 mud_events() 的事件 seq 都会永久保留。事件缓存被裁剪并不能裁剪该集合，长期运行的 MCP 进程内存随历史事件数单调增长。

Offline reproduction（10,000 个事件，每次隐式读取一次）：

    MEMORY 2000 10000 8000

三列分别为 _events、_implicit_delivered、_dropped。期望去重状态也应有确定上限。

Fix: 让 late-event 去重状态绑定当前 boot/epoch，并在缓存裁剪后删除低于最小 retained seq 的集合项；或用单调游标加一个有上限的 late-seq LRU/窗口集合。补充长序列/内存边界测试。

[MEDIUM] 网关 session 丢失时 mud_events 不返回本地缓存和 gap 状态

File: ai/mcp_server.py:994-1009

Issue: GatewayClosed/GatewayTimeout 会降级为本地缓存，但 GatewayError(code="no_session") 或没有 terminal 事件的 not_bound 会直接抛 ToolError。这类错误表示服务端 session/binding 已失效，调用者既拿不到已缓存事件，也拿不到 stream_state/gap，与文档宣称的“断线或终止时返回本地缓存并标出状态”不一致。

Offline reproduction（fake Gateway 的 events() 抛 GatewayError(code="no_session")）：

    NO_SESSION ToolError

Fix: 将 no_session、明确的 not_bound 等 session-loss 错误归入 stream invalidation：保留缓存，设置 disconnected 或 unbound、gap: true 和原因，并要求调用方显式 mud_bind；internal、bad_token 等真正的协议/服务错误继续抛出。补充无 terminal 事件的 session-loss 测试。

[LOW] 非法布尔 seq 被“局部规范化”后仍原样进入缓存

Files: ai/mcp_server.py:393-395, ai/mcp_server.py:420-440, ai/mcp_server.py:1014-1023

Issue: _ingest_event() 将 bool/非整数 seq 的局部变量设为 None，但追加的是原始 event。Python 中 bool 是 int 的子类，后续 _events_since()、page_seq 和 latest 又把 True 当 seq 1 使用，导致游标返回布尔值并可破坏排序/去重。

Offline reproduction：

    bool True bool True

输出依次为缓存 seq 类型、latest、latest 类型和 cursor。

Fix: 对事件做副本并删除/置空非法 seq，或者统一使用 type(seq) is int；对缺失/非法 seq 的协议事件明确采用一次性无游标事件语义并避免重复返回。

## LPC / 编码核验

- build/lpc/adm/daemons/aistated.c 与部署文件的逻辑改动一致；ai_outdoors() 覆盖字符串、整数、浮点和异常查询，query_commands() 覆盖字符串行、数组行和 mapping key。
- py build/build_lpc.py --check：same adm\daemons\aigatewayd.c、same adm\daemons\aistated.c、same include\aigateway.h。
- test_action_projection 的离线 FluffOS projection、命令数组排序/去重/上限以及 GB18030 mirror 检查均通过。
- 没有重启或热加载真实服；运行态 LPC 行为仍以现有离线 disposable fixture 为证据边界。

## 测试与静态检查证据

实际运行：

- py -m unittest discover -s ai/tests -p 'test_*.py' -v：57 tests OK。
- py ai/tests/test_mcp_protocol.py：PASS，14 tools。
- py -m py_compile ai/mcp_server.py ai/mud_client.py ai/tests/test_action_projection.py ai/tests/test_mcp_protocol.py：PASS。
- py build/build_lpc.py --check：PASS。
- py ai/tests/test_isolated_play.py：退出 1，连接 127.0.0.1:23300 被拒绝；脚本使用独立 lab 端口，说明该 disposable lab 当时未运行。本次没有改用真实端口或真实服，因此不能把该次重跑记为 PASS；此前提供的 isolated-lab PASS 仍属于另一次运行证据。
- pylint ai/mcp_server.py ai/mud_client.py -sn --score=n：运行完成但输出大量既有配置/版本兼容、行长和复杂度告警；本 patch 新增的 Session.mud_events() 也达到 65 statements/17 branches，建议按上述状态机拆分后再跑 lint。
- ruff、mypy、black、bandit 当前环境未安装。
- git diff -- '*.py'：. 不是 Git worktree，命令退出 128；本审查使用 tmp/rewrite_transaction_20261119/original/ 与当前文件的逐文件 unified diff/sha256 比对。

当前结论只适用于上述 AI/MCP 事件、绑定、动作和 LPC projection workstream；不代表 TANGMEN 全面重写、内容/存档/客户端兼容或整项产品已完成。
