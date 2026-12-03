# 12 — 存档、恢复、认证与迁移语义审计

**观察日期：** 2026-11-20（Asia/Shanghai）  
**审计范围：** 账号认证、`cmds/usr/save.c`、`feature/save.c`、`feature/obsave.c`、登录恢复/角色重建、存档版本迁移、`tools/verify_save_field_matrix.py` 与现有字段矩阵。  
**执行边界：** 本轮只读检查源码、配置、目录/文件元数据和隔离格式样本；没有启动旧目录服务、登录账号、写入角色存档、执行真实 restore、迁移、备份切换或故障注入。真实账号、角色、邮箱、地址、口令/哈希、令牌、IP、货币值和其他存档值均以脱敏结构处理。

## 结论摘要

- **OBSERVED/DERIVED：** 账号 `LOGIN_OB` 与角色 `USER_OB` 是两份独立的 FluffOS `save_object` 存档，分别按 ID 首字符写入 `/data/login/...` 与 `/data/user/...`；对象/物品/私宅等还有 `DBASE_D` 外部记录。源码没有显示把这些记录封装进同一个 schema、generation、checksum 或提交指针。
- **OBSERVED：** `feature/save.c` 只是取得 `query_save_file()`、调用 `assure_file()`，再直接调用 `save_object()`；恢复直接调用 `restore_object()`。没有在该层看到 temp+rename、fsync、锁、WAL 或跨文件提交。`.o` 的物理扩展名已从当前目录观察到，但 `__SAVE_EXTENSION__` 定义未在源码树中找到，驱动宏展开和写入原子性为 **UNKNOWN**。
- **DERIVED：** 手动 `save`、正常退出、关服分别先后保存账号和角色，两个文件不是一个事务。认证成功后对在线角色走 `reconnect()`，不重新 restore/setup；离线角色走 `make_body()`、`USER_OB->restore()` 和 `enter_world()`。因此“账号已写、角色未写”“角色已写、账号未写”“内存对象已重连但未重新恢复”都属于未被旧实现消除的状态窗口。
- **OBSERVED/DERIVED：** `USER_OB` 的 `sec_id` 完整性校验仍在注释块内；有效路径只依赖底层 `restore()` 返回值，然后把 `id` 设为 `getuid()`。`user_cracked` 分支还能返回成功值而跳过实际写入；该分支的运行时可达性没有测试。
- **DERIVED：** `enter_world()` 在 `user->save()` 和 `link_ob->save()` 之后才调用 `UPDATE_D->check_user()`；`check_user()` 会删除/修正字段、技能、状态和关系映射，但该调用点没有紧接着再次保存。进程在下一次保存前退出时，这些修正可能只存在于内存中。
- **OBSERVED：** 重启路径在保存前删除角色的 `quest` 字段；管理员 restore 会先删除当前 login/user 文件，再分别复制备份，只检查文件是否存在/大小。`-c` 还会清理若干关系、外部物品索引和余额字段。两者均未达到无损恢复或回滚的证据门槛。
- **OBSERVED：** 旧 importer 先分别复制 login/user，随后可能改变 ID、清理关系、调整外部物品/戒指和 `DBASE_D` 记录，最后才把旧文件改名为 `.bak`；这是历史迁移先例，不是已验收的无损迁移方案。
- **OBSERVED：** 字段校验器本轮返回 PASS，但其自身明确标记 `static consistency only: true`、`runtime migration verified: false`；它不读取 `.o`，不启动 FluffOS，不证明 restore、autoload、外部引用或真实迁移。
- **结论：** 当前证据足以证明旧保存/恢复调用链和主要一致性风险，尚未证明任一真实角色已经完成可逆迁移、坏档可恢复、双文件原子提交或回滚后保留新进度。

## 证据等级

- **OBSERVED：** 本轮直接读取的源码、配置、文件元数据或命令输出。
- **DERIVED：** 由上述静态证据按调用顺序推导出的行为/一致性结论，不等同于运行时验收。
- **INFERRED：** 面向重写或迁移的建议，不是旧系统已具备的能力。
- **UNKNOWN：** 本轮没有证据证明，按 UNKNOWN 保留。

## 1. 当前环境与存档材料

### 1.1 运行状态（OBSERVED）

- 当前未发现原始或隔离的 `tangmen.exe` 进程，也未发现目标端口 `3300/3310/4000/23300/23310` 监听。因此本轮没有把静态结论冒充为在线服务行为。
- `TANGMEN/start-64.bat:8` 使用 `fluffos64\tangmen.exe config.hell` 启动；`TANGMEN/config.hell:13,21,54,60,63` 分别显示旧端口、心跳、cleanup、swap 和 reset 配置。`TANGMEN/adm/etc/config:8,20` 记录最大用户/编码信息；未把其他配置中的敏感值读入报告。
- `TANGMEN` 不是当前 Git 工作树；本轮未以 Git diff 判断并行改动的归属。

### 1.2 目录元数据（OBSERVED）

只统计路径、扩展名、数量和大小，不读取原始存档内容：

| 位置 | 文件数 | `.o` 数 | 字节数 | 说明 |
|---|---:|---:|---:|---|
| `.\TANGMEN\data` | 158 | 27 | 365,826 | 原始数据目录，仅作元数据检查 |
| `data\login` | 6 | 6 | 1,314 | 账号存档目录 |
| `data\user` | 6 | 6 | 9,073 | 角色存档目录 |
| `.\TANGMEN\backup` | 12,021 | 10,095 | 16,645,257 | 文件级历史备份，最新观察文件时间为 2019-02-16 |
| `.\TANGMEN\dump` | 0 | 0 | 0 | 当前为空 |
| `.\TANGMEN\temp` | 0 | 0 | 0 | 当前为空 |
| `.\tmp\isolated_lab_20261119\data` | 29 | 29 | 19,311 | 隔离格式样本，不作为原始数据证据 |

隔离样本的安全结构探测显示 `.o` 为文本化对象存档，包含对象源路径头、`dbase` mapping 和普通对象成员；本报告只使用字段名/结构，不复述其中任何值。该观察尚未证明旧驱动会序列化哪些继承成员，也尚未证明样本与原始数据属于同一快照。

## 2. 账号、角色与对象保存模型

### 2.1 保存原语（OBSERVED）

`TANGMEN/feature/save.c:3-14,16-23` 的有效逻辑为：

1. 调用对象的 `query_save_file()`；
2. 保存时对 `file + __SAVE_EXTENSION__` 调用 `assure_file()`；
3. 直接调用 `save_object(file)`；
4. 恢复时直接调用 `restore_object(file)` 并返回其整数结果。

源码未在该包装层提供 schema envelope、generation、内容校验和、临时文件提交、fsync、重试或跨记录事务。`__SAVE_EXTENSION__` 在当前 `TANGMEN` 源码搜索中没有定义，宏来自驱动/未纳入源码的构建环境这一点为 **UNKNOWN**。

### 2.2 账号 LOGIN_OB（OBSERVED/DERIVED）

- `TANGMEN/clone/user/login.c:5-6` 继承 `F_DBASE`、`F_SAVE`；`:55-61` 按账号 ID 首字符生成 `DATA_DIR/login/<首字符>/<id>` 路径。
- `:74-81` 在底层恢复成功后用静态 `my_id` 再写回 `id`。这会保护本次对象中已解析的路径 ID，但不是跨文件 revision 或账号/角色关联校验。
- 隔离样本中观察到过 `id`、`password`、`email`、`body`、`registered`、`last_on`、`last_from`、`name`、`purename` 等字段名；未读取或记录其值。
- `logind.c:164-178` 先检查账号文件并恢复，再用 `crypt()` 与存档口令字段比较；新账号分支设置 `body` 类型。`:182-186` 在认证成功路径再次以源码内固定盐格式生成 password 字段，与 `changepasswd.c` 的另一格式分支存在兼容风险；本轮没有用真实账号验证任何格式。

### 2.3 角色 USER_OB（OBSERVED/DERIVED）

- `TANGMEN/clone/user/user.c:9-11` 继承 `CHARACTER`、`F_AUTOLOAD`、`F_SAVE`；`:112-121` 用 euid（不存在时回退 getuid）生成 `DATA_DIR/user/<首字符>/<id>`。
- `:135-158` 保存时在已 setup 的对象上先 `save_autoload()`、写入 `sec_id`，再调用父类 `save()`；保存后清理 autoload 内存。若 `user_cracked` 为真，`:139-141` 直接返回成功值而不调用底层保存。
- `:161-197` 的 `sec_id` 验证全部位于注释块；当前有效路径只看 `::restore()` 结果，随后清除 `user_cracked` 并设置 `id`。旧代码的“数据被篡改即拒绝”行为应按未启用保护分支处理。
- `F_DBASE` 的 `mapping dbase` 是非 static，`tmp_dbase` 是 static（`feature/dbase.c:7-8`）；`skill.c:5-9` 的 skills/learned/skill_map/skill_prepare/wprepare 是非 static；`attack.c:9-17`、`damage.c:11-23` 同时存在非 static 与 static 的战斗成员。旧驱动对继承成员、对象引用、static 成员的完整序列化边界没有在本轮 round-trip 验证，标为 **UNKNOWN**。

### 2.4 自动加载（OBSERVED）

- `TANGMEN/feature/autoload.c:7-26` 将可自动加载物品记录为 `base_name[:param]` 字符串数组。
- `:28-87` 恢复时检查源文件、实例化对象、导出 UID、移动到角色并执行 `autoload()`；缺失对象、加载异常或 no-clone 冲突会记录日志并跳过/丢弃该项。
- 因而角色 `.o` 中有 autoload 名称并不等于物品外部状态完整；物品的独立 `DBASE_D` 记录、对象代码版本和当前 UID 也必须分别比对。

### 2.5 DBASE_D 与外部对象（OBSERVED/DERIVED）

- `TANGMEN/adm/daemons/dbased.c:14-18` 维护全局 `save_dbase` mapping；`:39-46` 启动时 restore，失败时初始化空 mapping；`:69-99` 遍历已登记对象调用对象 `save()`，最后保存自身；`:132-139` 以心跳定时触发。
- `:154-205` 以对象 `base_name`/路径为 key 读取和写入外部记录。`feature/obsave.c:5-15` 把对象的 `save_dbase_data()` 放入 DBASE_D，并在恢复时调用 `receive_dbase_data()`。
- 因此私宅、物品、宠物、魔兽、戒指等对象状态不一定在角色 dbase 中；只导出 login/user 两份文件尚不足以确认角色拥有的所有外部实体可恢复。

### 2.6 关系、任务、经济与修正副作用（OBSERVED/DERIVED）

- `updated.c:37-148` 的 `check_user()` 会删除无 generation 的 family、设置 class、清理过期 combat/today、补 static/marry、重建名字映射、修正 channels/eff/max qi/jing/neili，并按 combat_exp/属性下调或删除技能。
- `logind.c:352-366` 的 `enter_world()` 先 `setup()`、保存角色和账号，再调用 `UPDATE_D->check_user()`。调用点没有立即再次保存；这是“修正已发生但未落盘”的 **DERIVED** 风险，而非已注入崩溃的实测结果。
- `reboot.c:136-143` 在角色保存前删除 `quest`；这是明确的进度丢弃分支，需从新系统的重启流程中排除。
- `restore.c:278-286` 的 `-c` 分支删除 private_room、can_summon、couple、brothers、league，并清零余额字段。字段存在与清理行为是源码证据；没有读取任何真实余额值。

## 3. 账号认证到角色重建的调用链

| 阶段 | 源码位置 | 观察到的行为 | 语义等级 |
|---|---|---|---|
| 连接/握手 | `adm/daemons/logind.c:70-101` | 客户端版本/握手校验后进入账号输入 | OBSERVED |
| 账号解析 | `logind.c:103-164` | 解析协议字段、规范化 ID、设置账号对象字段并检查账号文件存在 | OBSERVED |
| 已有账号认证 | `logind.c:164-178` | `LOGIN_OB->restore()` 后用 `crypt(input, saved_password)` 比较；失败则销毁/返回输入阶段 | OBSERVED |
| 新账号分支 | `logind.c:179-186` | 无账号文件时设置 body 类型；成功认证后还会重写 password 字段 | OBSERVED |
| 在线角色 | `logind.c:190-205,474-494` | 找到已有 body 时切断旧 link、重新绑定 link/body、执行 reconnect；不重新 restore/setup | OBSERVED/DERIVED |
| 离线角色 | `logind.c:207-226` | `make_body()` 新建 USER_OB；有角色文件则 restore，失败停止登录；无文件则进入创建角色流程 | OBSERVED |
| 创建角色 | `logind.c:278-300` | 新建对象、导出 UID、复制账号 ID/surname/purename，随后由初始化逻辑设置默认状态 | OBSERVED |
| 默认初始化 | `logind.c:303-320` | 写入默认 title/birthday/potential/food/water/channels/wimpy 等字段 | OBSERVED |
| 进入世界 | `logind.c:322-428` | 绑定 link/body、setup、保存角色与账号、检查用户、决定出生/监狱/ghost/startroom | OBSERVED |
| 登录次数 | `logind.c:430-448` | 新建 LOGIN_OB、restore 后递增 login_times；该段没有 `login_ob->save()` | OBSERVED；持久化结果 UNKNOWN |

认证后 `crypt()` 的固定盐/格式差异只作为兼容风险记录，不在本报告重述字面常量。真实密码验证率、旧哈希兼容率和升级策略均为 **UNKNOWN**。

## 4. Save→restore 关联矩阵

| 数据主体 | 物理路径/索引 | 保存入口 | 恢复入口 | ID/外键约束 | 缺失/异常行为 | 证据等级 |
|---|---|---|---|---|---|---|
| 账号 LOGIN_OB | `/data/login/<首字符>/<id>` | `feature/save.c:3-14`；手动 save、quit、enter_world、shutdown 的 link 保存 | `login.c:74-81`；`logind.c:164-178,430-448` | `login.c:58-60,78-79` 重设 id；securityd 还检查保存路径 | 账号文件不存在时进入 body/创建分支；restore 失败回到输入流程 | OBSERVED |
| 角色 USER_OB | `/data/user/<首字符>/<id>` | `user.c:135-158`；`cmds/usr/save.c:21-24`；quit/shutdown/reboot | `user.c:161-197`；`logind.c:207-220`；restore 指令 `:171-203` | euid/getuid 与角色 `id` 必须一致；路径由 ID 派生 | restore 只以底层返回值为主；autoload/对象外链异常可跳过 | OBSERVED/DERIVED |
| 外部对象 | `DBASE_D.save_dbase`，key 为 base_name/路径 | `dbased.c:69-99,132-139`；`obsave.c:5-9` | `dbased.c:39-46`；`obsave.c:11-15` | 对象与 base_name/路径必须仍可解析 | 缺失对象、代码变化、外链不匹配的完整行为未做 round-trip | UNKNOWN |
| 自动加载物品 | 角色 autoload 数组 + DBASE_D 外部记录 | `autoload.c:7-26`，由 `user.c:143-148` 触发 | `autoload.c:28-87` | `base_name:param`、UID、对象代码 | 缺失对象记录日志并跳过/丢弃；不等于外部状态恢复 | OBSERVED |
| 版本同步文件 | `versiond.c:1170-1183,1191-1247` 的 `.svr` 暂存/改名路径 | 版本同步接收写入 | 接收后 `restore_object()` 校验版本 dbase | `APPENDFIX` 与 `__SAVE_EXTENSION__` 由源码/驱动组合决定 | 未证明跨 login/user 的原子提交；宏展开和运行成功 UNKNOWN | OBSERVED/UNKNOWN |

### 4.1 安全读写约束（OBSERVED）

`TANGMEN/adm/daemons/securityd.c:429-456` 要求 clone 对象只能向其 `query_save_file()` 对应的 `/data/...` 保存，并检查 euid/getuid 与 USER_OB 的 `id`；`:548-554` 对 restore 施加相同的对象/路径匹配。迁移若改变 ID、首字符分片、euid 或文件名，必须同时满足这些约束，否则“文件复制完成”仍不足以确认对象能 restore。

## 5. 手动保存、退出、关服、崩溃与恢复

### 5.1 正常写入顺序（OBSERVED）

- `cmds/usr/save.c:9-28` 有 30 秒限频；有效 startroom 时先更新 startroom；随后先 `link_ob->save()` 再 `me->save()`。只有两个调用都返回真才更新 `last_save`。这不是双文件事务：首个成功、第二个失败时没有补偿或提交标记。
- `cmds/usr/quit.c:61-70` 退出前保存账号的 last_on/last_from/registered；`:114-117` 再保存角色并销毁。`:121-132` 的强退只保存角色。
- `cmds/adm/shutdown.c:17-32` 逐个保存角色，再保存 link，随后调用 `DBASE_D->mud_shutdown()`。循环中使用 `catch`，未见按失败集合中止或回滚。
- `cmds/arch/reboot.c:136-155` 先删除 `quest`，再保存角色和 link，然后停止多个 daemon；这条路径会主动丢弃一类角色进度。

### 5.2 崩溃与备份（OBSERVED/DERIVED）

- `adm/single/master.c:43-92` 在 `INSTALL_CRASH_SAVE` 宏有效时，对每个在线对象先复制当前已存在的 login/user 文件到 `/dump/日期/`，之后才调用 `ob->save()`。因此 dump 可能早于最新内存状态；宏是否进入当前二进制、复制失败处理和掉电行为均 **UNKNOWN**。
- `adm/daemons/backupd.c:137-168` 先删除同名目标并递归复制整个 `/data`，只记录文件计数；`:170-194` 清理旧目录。源码没有逐文件 manifest、hash、完成标记或恢复 smoke test。
- 当前原始 `backup` 有历史文件，但文件存在不等于其对应 login/user 能被旧驱动完整 restore；本轮没有读取或恢复任何备份。

### 5.3 管理员 restore（OBSERVED/DERIVED）

`cmds/arch/restore.c:25-95` 先检查权限、备份状态和两个源文件存在；`:98-139` 在需要时把当前两个文件分别复制到 `/temp`，然后删除当前 login/user，再分别复制备份；`:142-150` 只通过目标文件大小判断复制是否完成。不存在 login/user 双文件原子发布、hash、generation 或中断恢复。

在线对象随后在 `:171-203` 再次 restore、清空/迁移 inventory、调用 setup，并在无环境时移动到 fallback room；`:205-224` 强制 look/hp/prompt。`-c` 的关系/余额清理见 `:278-286`。这意味着管理员 restore 还会改变运行时对象和业务关系，应按受控业务操作处理而非只读文件替换。

## 6. 版本同步、历史 importer 与迁移风险

### 6.1 versiond（OBSERVED）

- `adm/daemons/versiond.c:59-74` 定义 `.svr` 暂存后缀，版本目录排除 `/data`、`/dump`、`/temp`、`/backup` 等，只包含少量明确列出的数据文件；这是代码/版本同步机制，不是 login/user 全量 schema 迁移。
- `:1170-1183,1191-1227` 将收到的内容写入暂存文件，随后执行删除/改名；`:1234-1247` 对版本 dbase 运行 `restore_object()` 检查。`__SAVE_EXTENSION__` 未在当前源树定义，且没有跨账号/角色双文件提交，因此实际目标后缀、失败后的旧文件状态、跨文件一致性都为 **UNKNOWN**。
- `:1250-1253` 对普通版本文件也存在先删除后改名的路径；未进行断电、半写或磁盘满注入。

### 6.2 importer 历史先例（OBSERVED）

`adm/single/importer.c:412-437` 分别复制旧 login/user；`:447-459` 可能改变 login/user ID；`:467-498` 清理 private_room、brothers、league、party；`:501-611` 调整 couple、ring、item 和 DBASE_D 外部数据；`:613-620` 先做 raw save，再把旧 login/user 改名为 `.bak`。这些步骤跨多个文件和对象，任何中途失败都可能产生半迁移状态；源码没有批次 manifest、输入 hash、幂等提交或自动回滚。它仅是历史行为证据，非新迁移验收标准。

## 7. 字段矩阵与 validator 边界

本轮执行真实 Python 3.12：

```text
<HOME>\AppData\Local\Programs\Python\Python312\python.exe .\tools\verify_save_field_matrix.py --check
```

literal 输出摘要：

```text
save_field_matrix validation: PASS
rows: 182
source files checked: 42
source files missing or unreadable: 0
unique field keys: 182
sensitive pattern hits: 0
errors: 0
static consistency only: true
runtime migration verified: false
EXIT=0
```

`--check --json` 的统计为：`account=8`、`character=174`；`static_proven=174`、`needs_isolated=7`、`unknown=1`；源文件缺失/读取失败 0；敏感模式命中 0。敏感扫描是正则启发式，0 命中仅表示本次扫描未发现匹配模式。

矩阵中仍需隔离/未知的代表项包括账号 password、角色 killer/want_kills、vip paym/daoshi，以及 world wdata/banghuis/menpais。它们是矩阵字段标签，不是实际存档值。

`docs/rewrite_workstreams/save_matrix_validator.md:3-5,34-61` 明确校验器只打开 CSV 和显式 `source_path_lines`，不解码 `.o`、不启动 FluffOS、不读 `data/backup/dump/temp`、不验证 autoload/跨对象引用/真实迁移/回滚。

首次误用命令：

```text
python .\tools\verify_save_field_matrix.py --help
EXIT=9009
```

原因是 WindowsApps `python` alias 未提供可执行解释器入口；随后用上面的真实 Python 3.12 路径完成校验。该失败记录为 WindowsApps alias 的退出码 9009；validator 随后已由真实解释器完成。

## 8. 数据完整性结论与未知项

### 8.1 已由源码支持的结论

1. 账号、角色和 DBASE_D 外部对象分属不同保存调用；没有观察到统一跨对象提交。
2. 正常 save/quit/shutdown 的账号与角色写入顺序是分步的；返回值只在调用层局部判断，没有 durable commit id。
3. restore、backup、importer、versiond 中存在先删除/改名再完成下一步的路径；源码没有表现出可证明的双文件原子切换。
4. autoload 恢复会跳过缺失对象；`check_user` 和 restore `-c` 会主动修改业务状态；重启会先删除 quest。
5. ID、euid、首字符路径和外部 base_name 是迁移必须保持或显式映射的约束。

### 8.2 UNKNOWN（本轮未执行）

1. 旧 FluffOS `save_object/restore_object` 的精确序列化边界、写入原子性、文件锁、fsync、并发覆盖、磁盘满返回值和半写行为。
2. 真实 login/user `.o` 是否来自同一时间点、是否可由旧驱动 round-trip、是否存在损坏/重复/引用断裂。
3. `__SAVE_EXTENSION__` 的实际定义、当前 `tangmen.exe` 是否由这份源码构建，以及 securityd/宏在运行时是否生效。
4. 认证口令格式的兼容率、登录次数修改是否在其它路径隐式保存、在线重连时内存状态与文件状态的差异。
5. autoload 缺失对象、对象代码变更、UID/euid 变化、DBASE_D 缺失和外部关系断裂的完整恢复结果。
6. crash-save、backup copy、restore、versiond、importer 在中途进程退出、只读、磁盘满、目标已存在或网络/文件系统错误时的实际结果。
7. 真实迁移、断点续传、停写切换、恢复后回滚及“加入新进度后仍保留新进度”的演练均未执行。

## 9. 只读迁移比对与回滚演练门槛（INFERRED）

以下步骤用于新实现的隔离验收；未执行步骤仍保留为 UNKNOWN，不归入旧系统已具备能力：

1. 对原始 `data` 只做路径、长度、mtime、SHA-256 manifest；源目录设置只读，所有解码和输出放入新的隔离目录。manifest 脱敏 ID，不输出账号/角色值。
2. 用与旧存档兼容的旧驱动只读加载每个 login/user/DBASE_D 记录，转换到中间模型，逐字段记录 `legacy_path/key/presence/type/value_hash/mapping_rule/status/unknown_reason`。缺失、未知类型、重复 ID、编码错误和引用断裂进入隔离清单，并保持 unknown 状态、源档原样和回写冻结。
3. 对账号→角色、角色→autoload、autoload→对象、对象→DBASE_D、couple/party/family/league、任务、物品和资源约束做双读比对；确认 ID/euid/首字符分片与 securityd 规则同时满足。
4. 在隔离目标写入带 `schema_version/entity_id/revision/world_revision/last_event_id/checksum` 的 envelope。每个分区写完并校验后再发布 generation；提交证明采用 generation，而非一个 login 文件和一个 user 文件的存在性。
5. 对同一批次至少执行一次重复迁移、一次未知字段输入、一次坏字节/半写输入、一次目标已存在输入和一次并发 revision 冲突。每次只允许目标副本变化，源 hash 必须不变。
6. 切换前停止写入并记录旧数据高水位；切换后先对账高水位，再允许新事务。恢复旧快照时必须合并/重放切换期间的新事件，以保留较新的角色进度。
7. 回滚演练须在已经产生新进度的目标副本上进行：验证旧快照、迁移事件和新事件三者的顺序、幂等键、余额/物品/任务守恒与权限结果；未完成这些后置条件时，状态仍为 `UNKNOWN`，不标记“回滚成功”。

## 10. 重写建议（INFERRED）

- 将 Account、Character、WorldEntity 和外部对象记录拆成稳定 ID；每条记录使用 `schema_version/entity_type/entity_id/revision/world_revision/payload/unknown_fields/last_event_id/checksum` envelope，明确区分 absent、default、null 和 unknown。
- 以 revision/CAS、operation_id、idempotency_key 和 durable event ledger 取代“两个 save 返回真”；超时返回 `unknown` 并查询权威后置状态，重发以幂等键保持扣除、发放和迁移各执行一次。
- 账号与角色使用同一提交批次或可验证的关联 revision；DBASE_D、autoload 和物品外链记录写入同一可追踪 generation，恢复时按 generation 和外键完整性对账。
- 迁移、备份和恢复均采用 staging→逐条校验→固定 manifest→原子发布；默认恢复步骤使用 staging、校验和原子发布；删除当前文件、覆盖旧目录或先清理业务字段属于显式受控操作。
- 将 `check_user`、quest、关系清理和资源修正改成显式版本迁移事件；每次变更后要求再次提交并记录迁移版本，避免“内存修正后进程退出即丢失”。

## 11. 本轮合成写入事务证据

本节是工具链要求的**合成本地夹具**；原始源码、原始 `data` 和真实角色保持原状态；变更字段为 `persistence_write_mode`，仅用于验证“修改副本、生成 diff、隔离回滚、保留修改副本”的流程。四个工件及逐条命令、literal 输出、哈希与退出码记录在：

- `.\tmp\save_restore_audit_transaction_20261120\MODIFIED_FILE`
- `.\tmp\save_restore_audit_transaction_20261120\DIFF_FILE`
- `.\tmp\save_restore_audit_transaction_20261120\VERIFICATION.txt`
- `.\tmp\save_restore_audit_transaction_20261120\ROLLBACK.sh`

`MODIFIED_FILE` 保持 changed 状态；回滚只在另一个副本上验证。该夹具仅说明工具事务流程，未提供旧 FluffOS 存档恢复证据。

