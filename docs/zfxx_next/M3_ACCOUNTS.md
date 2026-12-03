# M3 账号持久化与重连 —— 设计说明与 FORMAT §7 待合并条目

状态：已实现（2026-11-21）。代码：`zfxx_next/kernel/zfxx_kernel/accounts.py`、
`session.py`（登录状态机）、`__main__.py`（`--accounts`）。
证据：`zfxx_next/kernel/evidence/accounts/`、`zfxx_next/kernel/evidence/VERIFICATION.txt`。

> 写入范围说明：`zfxx_next/content/**` 由另一个代理在改，本任务**没有**直接编辑
> `content/FORMAT.md`。本文第 4 节给出可直接粘贴进 §7 的完整行，请合并时照抄。

## 1. 存储格式

单文件 JSON，默认路径 `zfxx_next/kernel/data/accounts.json`，可用
`--accounts <path>` 覆盖。`kernel/data/` 已加入仓库根 `.gitignore`
（运行时数据不入库）。

```json
{
  "format": "zfxx-accounts",
  "version": 1,
  "kdf": {"algorithm": "pbkdf2_hmac_sha256", "iterations": 200000, "salt_bytes": 16},
  "accounts": [
    {
      "login_id": "probe01",
      "password_hash": "<64 hex>",
      "salt": "<32 hex>",
      "display_name": "探针",
      "current_room": "temple",
      "created_at": "2026-11-21T09:43:12+00:00",
      "last_login_at": "2026-11-21T09:45:30+00:00",
      "session_count": 2
    }
  ]
}
```

* 字段齐全：`login_id`、`password_hash`、`salt`、`display_name`、`current_room`、
  `created_at`、`last_login_at`、`session_count`（至少要求的 8 个字段）。
* `session_count` 语义：建角成功 = 1；每次**重连成功** +1；口令错误不加。
* `current_room` 在角色移动后更新（房间没变不重写文件）。
* 迭代次数写在文件头 `kdf.iterations`；读到旧文件时**以文件里的值为准**，
  不静默重新哈希。`version` 不认识或算法不符 → 视为损坏，拒绝启动。

### 为什么是 JSON 而不是 SQLite

* 规模只有几十～几千账号，整份读进内存最简单；
* 账号库需要能直接读文件审计（「不含明文口令」就是读字节断言），SQLite 是二进制；
* 服务端单线程 asyncio，所有写都在事件循环里，SQLite 的锁/事务能力用不上；
* `json` + `os.replace` 就够给出「整份原子替换」，零第三方依赖。

代价：每次写入重写整份文件（移动一次落盘一次）。账号规模变大后再迁移 SQLite，
`AccountStore` 的公开方法保持不变即可。

## 2. 口令方案（与旧服的有意偏差）

* `hashlib.pbkdf2_hmac('sha256', password, salt, iterations)`，每账号
  `os.urandom(16)` 随机 salt，迭代次数 200000（写在文件头）；
* 校验用 `hmac.compare_digest`；明文口令只在登录行到落盘/校验之间短暂存在内存，
  **绝不写盘**（测试读文件字节断言）；
* 与旧服 `oldcrypt`/`crypt` 的差异是**有意**的：旧服驱动自身也警告该方案不安全，
  新内核不复制这个缺陷。已在 FORMAT §7 登记（见第 4 节）。

## 3. 登录/建角/重连与重复登录

登录行 4 段（`id║口令║起始IP║邮箱`）：

| 条件 | 行为 |
| --- | --- |
| 账号不存在 | 旧服建角路径：`\r\n` + `ESC0000008`，等待 3 段建角行 |
| 账号存在 + 口令正确 | **重连路径**（立即，无 1.7s 延迟） |
| 账号存在 + 口令错误 | `ESC015游戏密码错误，请联系管理员！` + CRLF，随后断开 |

建角成功：先发 12B `ESC0000007 + 行尾 + "> "`（保持旧服时序），随后落盘账号与
角色（当前房间 = 起始房间），约 1.7s 后经 `Scheduler.call_later` 推房间块。

重连输出（单次 flush，按 `relogin_after_0007.raw`）：

```
ESC0000007 CRLF
ESC015 登录成功，正在加载世界。。。
重新连接成功。 CRLF
单次房间视图（空行 + ESC002 + ESC004 + 空行 + ESC003 [/ ESC005]）
```

* **没有** `"> "`；**没有** ESC100 广播、ESC022 状态栏（旧服重连本来也没有）；
* **没有** ESC006 按钮栏、ESC021 快捷菜单：本内核尚未实现这些渲染，按约定
  **不伪造**——这是与旧服字节的已知差异，不是遗漏；
* 角色恢复到 `current_room`；房间已不存在时回退起始房间并在 `store.warnings` 记录。

**重复登录规则：新会话接管、旧会话立即踢下线。**
`SessionRegistry.active_logins` 保证同一 `login_id` 任何时刻只指向一个控制会话；
旧会话 `detach_reason == "duplicate-login"`，并从世界位置移除。会话 `quit`/断线
会释放占用（且不会误删已被新会话接管的占用）。

## 4. FORMAT §7 待合并条目（照抄即可）

替换现有「重连路径」行：

```markdown
| 重连路径 | `relogin_after_0007.raw`（1166B，单次 flush）：`ESC015+登录成功，正在加载世界。。。+CRLF`、`重新连接成功。`、`ESC006`、`ESC021`、单次房间视图；无 `"> "`、无广播、无 `ESC022` | **部分对齐**：账号库就绪后已实现重连；前三段（0-81B）与旧服逐字节一致，单次房间视图、恢复上次房间、无 `"> "`、无 ESC100/022。**有意差异**：ESC006/ESC021 本内核未实现，不伪造。证据 `kernel/evidence/accounts/relogin_after_0007.raw`（结构与旧服对照见 `kernel/evidence/VERIFICATION.txt` 第八节） |
```

在表后「已知偏差」列表追加：

```markdown
* **口令存储与旧服不同（有意）**：旧服 `logind.c` 用 `oldcrypt`/`crypt` 存口令，
  其驱动自身也警告不安全；新内核改用 PBKDF2-HMAC-SHA256（每账号随机 16B salt，
  迭代次数写在 `kernel/data/accounts.json` 文件头，默认 200000），明文不落盘。
  旧账号无法直接迁移，需要重置口令（本阶段没有迁移需求）。
* **同一账号重复登录**：规则为「新会话接管、旧会话立即踢下线」，旧会话
  `detach_reason="duplicate-login"`；旧服行为未实测，这是新内核的明确选择。
* **重连不渲染按钮栏/快捷菜单**：旧服重连含 `ESC006`/`ESC021`，新内核未实现菜单，
  因此只发重连提示 + 单次房间视图，**不伪造**未实现通道码。
* **口令错误提示来自静态证据**：`ESC015游戏密码错误，请联系管理员！` 取自旧服
  `logind.c` 的静态阅读，**未实测**（没有用错口令去污染旧服登录记录）。
```

## 5. 未做与风险

1. 旧服账号（`data/login/*.o`）**不迁移**；本阶段只支持新内核自建账号。
2. 生产路径写盘是同步的：PBKDF2 200k 次约几十毫秒会占用事件循环；建角已改为
   「先回 0007 再落盘」，重连时先算 hash 再回包（可能比旧服 <10ms 慢几十 ms）。
3. 每次换房重写整份 JSON；账号规模大时迁 SQLite。
4. 目录不可写时降级只读：登录/建角照常进行但存档不落盘，`store.warnings` 与启动
   日志都会打印；坏 JSON 则明确拒绝启动（退出码 1）且不覆盖原文件。
5. 旧服 `ESC006/021` 等菜单未实现属已知范围外；重连路径不伪造它们。
