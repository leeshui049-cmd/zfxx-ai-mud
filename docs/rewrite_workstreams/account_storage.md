# 账号与角色存档重写工作流

- **执行日期**：2026-11-19
- **工作区**：`.\TANGMEN`
- **工作流状态**：静态源码与目录元信息盘点已完成；未访问运行中的服务、未登录角色、未恢复真实角色、未写入任何真实存档，未执行迁移、重启或服务切换。
- **结论边界**：本文是账号/角色存储重写的证据基线和实施工作流，不是迁移完成报告。静态代码能说明调用链和可能的数据边界，不能证明任何存档已经可恢复、角色已经进入世界或整体迁移已经完成。

## Exploration: Account Storage and Persistence

### Entry Points

| Entry point | Trigger and responsibility |
|---|---|
| `TANGMEN/adm/single/master.c:10-23` | 连接创建 `LOGIN_OB`；这是登录对象的入口，不是角色恢复结果。 |
| `TANGMEN/clone/user/login.c:18-30` | 设置登录超时/IP 临时状态，并调用 `LOGIN_D->logon()`。 |
| `TANGMEN/adm/daemons/logind.c:70-101` | 版本/客户端握手；握手通过后才读取账号输入。 |
| `TANGMEN/adm/daemons/logind.c:103-227` | 解析账号输入、检查账号存档、`restore()`、密码 `crypt()` 比对；区分在线重连、已有角色恢复和新角色创建。 |
| `TANGMEN/adm/daemons/logind.c:229-320` | 新角色初始化；设置身份、属性、默认资源、频道和出生相关默认值。 |
| `TANGMEN/adm/daemons/logind.c:322-472` | 绑定 link/body、`setup()`、保存、更新、出生/注册/监狱/死亡房间判定、移动入世界及登录次数更新。 |
| `TANGMEN/adm/daemons/logind.c:474-494` | 已在线角色的断线重连；只重新绑定对象，不等同于重新 `restore()` 或保存。 |
| `TANGMEN/cmds/usr/save.c:9-28`、`TANGMEN/cmds/usr/quit.c:47-132` | 手动保存、正常退出、doing/closed 状态和强制退出的持久化路径。 |
| `TANGMEN/inherit/char/char.c:204-220` | 在线角色约每五分钟自动保存角色状态。 |
| `TANGMEN/adm/single/master.c:40-91`、`TANGMEN/adm/daemons/backupd.c:137-168` | 崩溃转储和每日 `/data` 目录备份。 |
| `TANGMEN/cmds/arch/restore.c:81-225` | 账号/角色双文件恢复、`/temp` 临时副本、在线对象重新恢复和可选的关联数据清理。 |

### Execution Flow

1. **连接与握手**：`master.connect()` 创建登录对象；`login.logon()` 建立超时和 IP 临时状态，再进入 `logind` 的版本握手。握手成功只代表登录通道可继续，并不代表账号或角色有效。
2. **账号读取**：`logind.get_user()` 解析四段输入、规范化 ID，并根据 `query_save_file() + __SAVE_EXTENSION__` 检查 `/data/login/<首字符>/<id>`。文件存在时调用账号对象 `restore()`，随后用 `crypt()` 与已保存密码比较；文件不存在时只把 body 类型设置为 `USER_OB`，进入创建分支。
3. **角色分支**：先查找同 ID 的在线 body。在线时调用 `reconnect()`，只把新的 link 对象接回现有 body；离线时 `make_body()` 创建 `USER_OB`，有角色文件则调用 `user->restore()`，没有角色文件才进入新角色创建。恢复失败会回到输入错误路径，而不是完成登录。
4. **新角色初始化**：`get_char()` 设置姓名、性别和头像，`init_new_player()` 设置基础属性、`title`、`birthday`、`potential`、`food`、`water`、`channels`、`env/wimpy` 等默认值；还会调用 `VIP_D->restore_vdata()`，因此 VIP 临时数据也会参与角色创建/切换。
5. **进入世界**：`enter_world()` 绑定 `link_ob` 和 `body_ob`，设置 IP/注册状态，执行 `setup()`，分别保存角色和账号，调用 `UPDATE_D->check_user()`，再根据注册、出生、监狱、幽灵、异常属性和起始房间决定移动位置。这个过程把“文件恢复成功”推进为“对象 setup 后进入世界”，两者必须分开验证。
6. **在线保存与退出**：`save` 命令先保存账号 link 再保存角色；`quit`、强制退出和角色心跳也分别调用保存。账号和角色不是一个事务提交，两个文件可能出现部分成功。
7. **备份与恢复**：崩溃路径先复制在线用户的账号/角色文件到 `/dump/YYYY-M-D/` 再调用对象保存；日常备份复制整个 `/data` 到 `/backup/YYYY-M-D/`。`restore` 会先检查备份中的两个文件，必要时将当前文件复制到 `/temp`，删除当前文件，再复制备份；在线对象还会再次 `restore()` 和 `setup()`。这个流程不是原子双文件快照，也不覆盖所有外部对象数据。

### Architecture Insights

- **保存格式不是 JSON**：`F_SAVE` 通过驱动的 `save_object()`/`restore_object()` 处理对象变量，扩展名由 `__SAVE_EXTENSION__` 决定；当前目录元信息显示为 `.o`。任何重写工具都不能把 `.o` 当作可直接转换的 JSON 或稳定的公开 schema。
- **角色主体是开放 mapping**：`F_DBASE` 持久字段为 `mapping dbase`，支持 `a/b` 形式的树形键；`tmp_dbase` 是 static 临时映射，不应迁移为角色持久状态。字段集合由运行时的 `set()` 调用不断扩展，不存在统一版本字段。
- **对象路径是数据的一部分**：autoload、`DBASE_D`、私宅、装备和戒指都保存 LPC 对象路径；路径、ID、文件名或对象是否可加载变化，都可能改变恢复结果。
- **登录成功、进入世界、离线保存/恢复成功是三个事实**：在线重连路径只重新绑定 link；`enter_world()` 的 `setup()` 会建立心跳、命令和角色系统；离线恢复还要验证 `restore()`、autoload、外部对象和后续心跳行为。
- **安全校验目前不完整**：角色保存前会生成 `sec_id`，但 `user.c:169-189` 中用于恢复时校验的代码被注释，现状不能把 `sec_id` 当作已执行的完整性验证。

## 现有持久化布局与 schema 字段清单

### 1. 账号存档（LOGIN_OB）

**路径规则**：`TANGMEN/clone/user/login.c:55-61` 返回 `DATA_DIR "login/%c/%s"`；由 `TANGMEN/feature/save.c:3-23` 加上 `__SAVE_EXTENSION__` 后执行驱动保存。

以下为源码中明确读取或写入的字段清单，标记为“观察到的字段”而非封闭 schema：

| 分组 | 字段 | 证据/用途 |
|---|---|---|
| 标识 | `id` | 登录输入规范化后写入；也是账号路径分片键。 |
| 凭证 | `password` | `crypt(input, "zj")` 写入；已有账号使用 `crypt(input, saved)` 比较。报告只记录字段名，不记录任何值。 |
| 联系/来源 | `email`、`last_ip` | `logind.c:156-162` 写入 email；web/普通登录路径写入最近 IP。 |
| 登录审计 | `last_on`、`last_from`、`login_times` | 退出和进入世界时维护，登录时显示最近登录信息并增加次数。 |
| 角色关联 | `body` | 新账号设置为 `USER_OB` 类型；账号对象还会复制/读取 `registered`。 |
| 生命周期 | `registered` | `enter_world()` 在 link 和角色之间同步，用于注册/出生流程。 |

账号字段没有发现显式 `schema_version`、迁移版本、事务序号或提交指针。密码字段的现有格式是 LPC `crypt()` 结果，不应在迁移中按明文或通用密码哈希假设处理。

### 2. 角色存档（USER_OB）

**路径规则**：`TANGMEN/clone/user/user.c:112-121` 返回 `DATA_DIR "user/%c/%s"`；继承 `CHARACTER`、`F_AUTOLOAD`、`F_SAVE`，最终仍由对象变量布局保存。

| 分组 | 字段/键 | 持久化和消费说明 |
|---|---|---|
| 身份 | `id`、`surname`、`purename`、`name`、`gender`、`img`、`title`、`birthday` | 创建、进入世界、姓名映射和显示使用；`make_body()` 会复制账号侧身份字段。 |
| 基础属性 | `str`、`dex`、`con`、`int`、`kar`、`per` | 新角色默认均为 10；后续角色规则持续读取。 |
| 生存与节奏 | `qi`、`jing`、`max_qi`、`eff_qi`、`max_jing`、`neili`、`max_neili`、`food`、`water` | 心跳、移动、战斗、饥渴和进入世界路径消费；字段集合不是固定 schema。 |
| 成长 | `potential`、`combat_exp`、`learned_experience`、`level`、`relife/zhuanshi`、`gift/lighting` | 进入世界异常属性检查、学习与心跳保存会使用。 |
| 行为配置 | `channels`、`env/wimpy`、`env/wimpy_apply`、`startroom` | 默认初始化、逃跑、出生/监狱/死亡房间和命令系统使用。 |
| 生命周期/审计 | `registered`、`born`、`last_ip`、`last_save`、`online_time`、`sec_id` | 进入世界、心跳保存、完整性候选校验和在线统计使用；`sec_id` 现行恢复校验被注释。 |
| 经济 | `balance`、`yuanbao`、`zjvip/vipgift`、`zjvip/all_pay`、`tap_pinglun` | 银行余额直接位于角色 dbase；VIP 临时数据还会与 `vipd` 跨对象转存。 |
| 技能映射 | `skills`、`learned`、`skill_map`、`skill_prepare`、`wprepare` | `TANGMEN/feature/skill.c:5-9` 明确声明为对象变量并参与技能查询/恢复。 |
| 持续效果 | `conditions`、`cond_applyer` | `TANGMEN/feature/condition.c:9-10,74-141` 说明这些条件会保存并由心跳继续消费。 |
| 关系与跨对象引用 | `family/*`、`league/*`、`couple/*`、`brothers`、`can_summon/*`、`private_room/*`、`party` | 门派、联盟、婚姻、兄弟、物品/戒指、私宅和队伍清理逻辑会读写；不能只迁移角色主文件。 |
| 库存 | `autoload`（由 `F_AUTOLOAD` 管理） | 保存为对象路径与参数数组，恢复时 `new(file)` 并调用 `autoload(param, user)`。 |

**明确不应混入角色持久 schema 的状态**：`F_DBASE` 的 `tmp_dbase` 为 static；`alias.c:12-13` 的命令历史/输入状态为 static；`attack.c:13-18` 的 `enemy`、`competitor`、`next_action` 等为运行时 static。`killer`/`want_kills` 没有 static 声明，迁移时应通过实际对象检查确认其是否进入驱动保存集合，不能仅凭“战斗状态”名称丢弃。

### 3. 外部对象、全局 daemon 与关联存储

| 存储/对象 | 观察到的 schema 或引用 | 迁移边界 |
|---|---|---|
| `/data/baibao/<首字符>/<id>.o` | `baibao` 对象保存 `owner_id` 和 `baowus`；每个槽位含 `short`、`id`、`file`、`data`（`save_variable(dbase)`）和可选 `amount`。取出时按 `file` `new()`，再 `restore_variable(data)`。证据：`TANGMEN/clone/misc/baibao.c:24-31,121-181`。 | 这是独立文件；不能从角色 dbase 推断已包含。对象路径、物品 dbase 类型和数量必须同时核对。 |
| `/data/mail/<首字符>/<id>.o` | `mails` 数组；邮件映射字段为 `from`、`title`、`to`、`time`、`text`。收件人存在性只用 `/data/user/...` 文件存在性判断。证据：`TANGMEN/clone/misc/mailbox.c:49-95,106-137`。 | 邮件是独立数据；迁移要保留顺序、时间、文本和收发人引用，同时避免把文件存在误判为角色可登录。 |
| `/data/dbased` | `DBASE_D` 保存按对象 `base_name` 索引的任意 `save_dbase` 映射，心跳约每 15 分钟触发保存。证据：`TANGMEN/adm/daemons/dbased.c:14-18,39-46,69-99,132-205`。 | 全局对象数据必须随对象路径/ID 重写；缺失 LPC 对象不能静默删除引用。 |
| `/data/room/...` 与动态房间 | 私宅使用 `F_OBSAVE`/`F_AUTOLOAD`，字段包括 `long`、`short`、`room_key`、`autoload`；动态房间保存 `exits`、`private_room`。证据：`TANGMEN/inherit/room/privateroom.c:13-16,48-112`、`buildroom.c:64-97,208-217`。 | 私宅和出口是角色可见世界状态，需验证房间对象、出口目标和 autoload 一致性。 |
| `/data/item/...` 与戒指/强化装备 | `itemmake.c` 通过 `DBASE_D` 保存 `combat`、`owner`、`magic`、`user`、`consistence`；装备 autoload 参数为 `equipped` 或 `kept`，恢复时可能自动穿戴。证据：`TANGMEN/feature/itemmake.c:418-459,463-484,585-599`。 | 文件、DBASE_D 记录、角色 `can_summon/*` 和 autoload 必须成组迁移；装备效果需在隔离环境验证。 |
| `familyd` | 全局 `family_fame`、`last_family_fame`、`family_leader`、`family_leader_bouns`、`lunjian_leader`、`lunjian_leader_bouns`、仇恨和 `last_check`；保存路径为 `/data/familyd`。证据：`TANGMEN/adm/daemons/familyd.c:8-10,20-75,263-336,470-521`。 | 角色 `family/*` 只是一侧引用；门派声望/仇恨和掌门映射需独立核对。 |
| `leagued` | `league_fame`、`last_league_fame`、`last_check`，以及按联盟键保存的 `member`、`time` 和仇恨；保存路径为 `/data/leagued`。证据：`TANGMEN/adm/daemons/leagued.c:8-21,26-67,338-369,420-486`。 | 联盟成员数组与角色 `league/*` 双向一致性必须验证。 |
| `vipd` | `vips`、`qiandao`、`paym`、`vdata`、`daoshi`，保存路径 `/data/vipd`；`vdata` 跨对象暂存 `yuanbao`、`zjvip/vipgift`、`zjvip/all_pay`、`tap_pinglun`。证据：`TANGMEN/adm/daemons/vipd.c:7-45,202-230`。 | 迁移顺序必须保证 vdata 的消费/清除幂等；不能把角色字段和 daemon 暂存各迁移一次。 |
| 银行 | 没有独立银行文件；余额就是角色 dbase 的 `balance`，银行检查和监狱赎出直接读写该字段。证据：`TANGMEN/feature/banker.c:6-17`、`TANGMEN/d/changan/prison.c:62-70`。 | 余额是 P0 经济字段，必须在角色迁移中保留并做范围/货币单位校验。 |
| 清理联动 | `UPDATE_D->clear_user_data()` 会处理 private room、ring/DBASE_D、item 文件、board、family/league hatred、brothers、league 等；删除账号还删除 login/user/baibao 三类主文件。证据：`TANGMEN/adm/daemons/updated.c:150-384`。 | 清理清单可作为迁移引用扫描的反向边界；不能只按 login/user 两个文件做“完整迁移”。 |

### 4. 当前目录元信息（只读观察）

2026-11-19 只读取目录和文件元信息，没有读取任何 `.o` 的内容、账号 ID、角色字段或邮件文本：

- `TANGMEN/data/login`：6 个 `.o`。
- `TANGMEN/data/user`：6 个 `.o`。
- `TANGMEN/data/baibao`：1 个 `.o`。
- `TANGMEN/data/mail`、`item`、`room`：当前无文件。
- `board`、`dbased`、`vipd`、`familyd`、`leagued` 路径当前不存在。

该快照只证明当前目录元信息，不证明文件完整、配对正确、对象可加载、角色可登录或外部数据永远不存在。

## P0/P1 兼容风险

### P0（迁移前必须封闭）

| 编号 | 风险 | 影响与封闭条件 |
|---|---|---|
| P0-1 | LPC `save_object()` 格式、驱动版本和开放 dbase 没有稳定 schema/version | 直接按文本/JSON 解析可能丢字段、类型或嵌套键。必须用同版本驱动只读加载或建立经过实测的解码层，并输出 canonical schema 与未知字段清单。 |
| P0-2 | 账号、角色、外部对象不是原子事务 | `save.c`、`enter_world()` 和 `quit.c` 分别保存两个对象；崩溃或中断可能只成功一侧。必须以迁移 manifest/提交指针把一组记录作为一个 generation，未完成组不可见。 |
| P0-3 | restore 流程会删除现有文件再复制备份 | `restore.c:98-149` 只保证文件存在性检查，不保证复制后的语义一致。必须先在新版本目录构建并校验，再以原子指针切换；原目录永不被直接覆盖。 |
| P0-4 | autoload 依赖 LPC 文件和参数，缺失对象会跳过 | `autoload.c:48-72` 会记录日志后继续，可能造成装备/物品静默缺失。必须逐项记录 `loaded/missing/error/quarantined`，禁止以“登录成功”代替库存完整。 |
| P0-5 | DBASE_D、物品、戒指、私宅和角色引用按对象路径/ID 关联 | ID 重写或新目录布局若只改主文件，会留下悬挂引用或错误归属。必须做双向引用扫描和路径重写后再恢复。 |
| P0-6 | `sec_id` 生成存在但恢复校验被注释 | 现有文件不能当作已验证完整性。迁移必须单独生成源哈希、记录校验结果，并在新格式中启用明确的完整性/版本策略。 |
| P0-7 | 经济与 VIP 跨角色/daemon 边界 | `balance`、`yuanbao`、VIP vdata、物品 owner 等有重复或暂存路径。必须定义单一权威字段、单位、范围和幂等消费顺序，做余额守恒测试。 |

### P1（首轮重写必须验证）

| 编号 | 风险 | 验证重点 |
|---|---|---|
| P1-1 | 在线重连绕过 restore/setup | 分开测离线恢复、首次进入、断线重连；不要把 `reconnect()` 的可见成功当作存档恢复成功。 |
| P1-2 | setup/心跳会改变恢复后状态 | 条件、饥渴、自动装备、死亡/幽灵、`last_save` 和起始房间在 setup 后可能变化；需要恢复前、setup 后、首个心跳后的三份只读摘要。 |
| P1-3 | 动态字段、函数值和缺失对象 | `dbase.query()` 会对值做 `evaluate`；迁移工具应标出函数/对象/闭包等非数据值，不把它们当普通 JSON 标量。 |
| P1-4 | 邮件存在性检查过弱 | mailbox 只检查 user 文件路径；需增加角色 ID、邮件归属、重复投递和不存在收件人的测试。 |
| P1-5 | 备份/转储覆盖边界不同 | `/dump` 是崩溃时在线用户的双文件拷贝，`/backup` 是整棵 `/data`，`/temp` 是恢复过程临时目录；必须分别记录来源 generation 与缺少的外部数据。 |
| P1-6 | 清理命令和 `-c` 具有不可逆副作用 | `updated.c`、`restore.c` 的清理会删除关系/物品/私宅等；迁移核对器只读运行，清理只能在隔离副本并有显式清单后执行。 |
| P1-7 | 编码和驱动差异 | 旧 LPC 源码为 GB18030，`.o` 由驱动写入；文本字段转码、排序、姓名映射需单独做编码回归。 |

## 只读核对工具方案与“原档不覆盖”策略

### A. 分层只读流程

1. **Inventory 层**：只枚举相对路径、扩展名、大小、修改时间、SHA-256、目录存在性和配对关系；输出账号/角色键的脱敏指纹，不输出原始 ID、密码、邮件正文或字段值。
2. **Decode 层**：禁止在生产服务中调用 `restore()`。优先启动与旧驱动版本一致的隔离只读 harness，从 staging 副本加载对象；禁用心跳、网络、`save_object`、`rm`、`cp` 和 daemon 的写入口。若驱动不支持只读钩子，则只做文件级清单并将字段解析标为 `unverified`。
3. **Schema 层**：把账号、角色、baibao、mail、DBASE_D、room/item、family/league/VIP 分成独立记录，记录 `source_path`、`source_sha256`、`observed_type`、`field_path`、`value_class`（标量/数组/mapping/对象路径/函数/未知）和 `schema_version=unknown`；未知字段保留原始类型摘要，不自动丢弃。
4. **Reference 层**：检查 login↔user、角色↔autoload、角色↔item/ring、角色↔room、角色↔family/league、角色↔vipd/mail/baibao 的正向和反向引用；对缺失对象、重复 owner、路径跨分片和数量/余额异常输出阻断级错误。
5. **Report 层**：每个记录输出 `paired`、`decode_ok`、`refs_ok`、`warnings[]`、`quarantine_reason` 和 `ready_for_transform`；报告不包含秘密值，原始值只留在受控 staging，不回写工作区。

### B. 原档不覆盖

- **源目录只读**：工具不以服务端当前 `/data` 为输出目录，不执行 `save()`、`restore()` 后的对象保存、不执行 `rm`/`cp` 回源目录。
- **分代 staging**：为每次核对创建新的 `staging/<run-id>/source-copy` 和 `output/<run-id>`；源文件先复制，复制后立即计算哈希，后续只读 staging。
- **双重提交**：先写新的 canonical 记录和 manifest，再写校验结果；只有全部 P0 检查通过才生成新的 active pointer。active pointer 切换前，旧目录与旧 pointer 保留不动。
- **异常隔离**：任何解码失败、缺对象、引用冲突或未知类型进入 quarantine，不覆盖成功记录，也不自动修复源文件。
- **回滚语义**：回滚只切换 active pointer 或删除未激活的 staging；不把“重新启动旧服务并丢弃新进度”当作数据回滚。正式切换前必须在另一份副本上实测恢复和回滚。
- **可审计输出**：manifest 中保留每个源文件的原 SHA-256、目标记录、转换版本、校验结果和时间；日志脱敏，不记录密码、令牌、邮件正文或账号原值。

### C. 建议的 canonical 记录外壳

新格式至少应有：

```text
record_id            稳定内部 ID（不直接依赖文件名）
record_kind          account | character | baibao | mail | object_dbase | daemon
schema_version       明确整数版本
source_path          原始相对路径
source_sha256        只读输入哈希
source_generation    输入快照代次
payload               结构化数据；未知字段保留
references            显式关系与外部对象路径
integrity             校验算法、状态、错误/警告
migration_status      pending | verified | quarantined | committed
```

此处是重写契约草案，不代表旧 `.o` 已经具有这些字段。

## 备份、恢复与故障注入测试矩阵

所有测试都应对隔离 staging 副本执行；测试输入使用合成账号/角色或脱敏 fixture，不使用真实珍贵资源。每个测试都保存输入哈希、manifest、结果哈希和状态，不写回 `TANGMEN/data`。

| ID | 场景/注入 | 预期结果 | 关键证据 |
|---|---|---|---|
| B-01 | 正常成对快照：login、user、baibao、mail、DBASE_D 和 daemon 记录齐全 | 生成同一 generation；配对、哈希和引用均通过；输出可提交但未激活 | 每个源文件 SHA-256、manifest、reference report |
| B-02 | 复制 login 后在复制 user 前中断 | 目标 generation 标为 incomplete/quarantine；active pointer 不变；源文件哈希不变 | 事务阶段、缺失成员、旧 pointer |
| B-03 | user 文件复制后注入截断/字节损坏 | 解码或哈希校验失败；不删除、不覆盖旧记录；错误可重复 | `source_sha256`、decode error、quarantine reason |
| B-04 | 账号存在但 user 缺失，或反向缺失 | 不把文件存在误判为可登录；标记 pair mismatch | pair report、无运行时副作用 |
| B-05 | autoload 指向不存在 LPC 文件/参数非法 | 角色主记录可单独核对，但库存条目标为 missing/error；不能静默丢弃 | autoload item 状态、日志摘要、数量差异 |
| B-06 | DBASE_D 中 item/ring/room 对象路径缺失 | 阻断相关记录提交或进入 quarantine；其他无关角色不受影响 | object path、owner、反向引用报告 |
| B-07 | 角色 ID/分片目录重写 | login、user、baibao、mail、item/ring、room、family/league/VIP 的引用全量更新；旧路径仍只读 | old/new reference graph、哈希和计数 |
| B-08 | `balance`、`yuanbao`、VIP vdata 重复/缺失/单位错误 | 余额守恒检查失败即阻断；vdata 消费重复执行结果相同 | before/after totals、idempotency result |
| B-09 | mail 接收人文件存在但角色 decode 失败；或邮件重复发送 | 邮件不丢失、不重复结算；收件人状态明确为 unresolved/quarantine | mail hash、message identity、recipient status |
| B-10 | setup、首个心跳、自动装备和条件更新后状态变化 | 记录恢复前/setup 后/首心跳后的三份摘要；可解释变化才通过 | state delta、condition/autoload report |
| B-11 | 在线对象重连而非离线恢复 | 单独标记 `reconnect_only`；不能充当 restore 通过证据 | login path、restore call、object state |
| B-12 | `/backup`、`/dump`、`/temp` 三种来源恢复 | 每种来源都先构建新 generation；缺外部关联时显式告警；源目录不变 | source kind、manifest、post-restore read-only check |
| B-13 | 在目标副本激活前强制进程崩溃 | 旧 active pointer 和源数据可用；未完成 generation 可清理 | crash point、pointer before/after、reopen result |
| B-14 | 回滚另一份修改副本 | rollback 后副本恢复到基线状态/基线哈希；正式 MODIFIED_FILE 仍保持新内容 | rollback command、scratch hash/status、final target hash |

### 完成判定

- 通过 B-01 不代表迁移完成；至少要通过主文件、autoload、DBASE_D、经济、关系、备份恢复和回滚相关测试。
- 所有 P0 记录必须为 `verified`，`quarantine` 记录必须有逐项处置结论；未知字段不能被默认丢弃。
- 必须同时有静态源码证据、隔离驱动运行证据和恢复后行为证据，才能声明“兼容”；当前只有第一类证据和目录元信息。

## Key Files

| File | Role | Importance |
|---|---|---|
| `TANGMEN/adm/daemons/logind.c` | 账号/角色登录分支、创建和进入世界 | 最高：决定 restore、reconnect 和新建的边界 |
| `TANGMEN/clone/user/login.c` | LOGIN_OB 路径和登录对象状态 | 最高：账号文件键和 link 生命周期 |
| `TANGMEN/clone/user/user.c` | USER_OB 路径、save/restore、sec_id 现状 | 最高：角色主存档入口 |
| `TANGMEN/feature/save.c`、`feature/dbase.c` | 驱动保存包装和 dbase/temp 语义 | 最高：格式和字段边界 |
| `TANGMEN/feature/autoload.c`、`feature/skill.c`、`feature/condition.c` | 库存、技能和持续效果 | 高：恢复后行为与丢失风险 |
| `TANGMEN/adm/daemons/dbased.c` | 全局对象路径数据 | 最高：物品/戒指/房间引用完整性 |
| `TANGMEN/clone/misc/baibao.c`、`clone/misc/mailbox.c` | 独立宝物袋和邮件 | 高：主文件之外的玩家资产/通信 |
| `TANGMEN/adm/daemons/familyd.c`、`leagued.c`、`vipd.c` | 全局关系、联盟和 VIP | 高：跨角色、跨文件一致性 |
| `TANGMEN/adm/daemons/updated.c` | 清理联动清单 | 高：反向枚举引用边界 |
| `TANGMEN/cmds/arch/restore.c`、`adm/daemons/backupd.c`、`adm/single/master.c` | 恢复、日常备份、崩溃转储 | 最高：备份恢复和故障模型 |

## Dependencies

- **External/runtime**：FluffOS/LPC 驱动的 `save_object()`、`restore_object()`、`__SAVE_EXTENSION__`；实际驱动版本和运行配置尚未在本次任务中启动核对。
- **Internal**：`LOGIN_D`、`USER_OB`、`F_SAVE`、`F_DBASE`、`F_AUTOLOAD`、`DBASE_D`、`UPDATE_D`、`FAMILY_D`、`LEAGUE_D`、`VIP_D`、`NAME_D`、`MONEY_D`。
- **Filesystem boundaries**：`/data/login`、`/data/user`、`/data/baibao`、`/data/mail`、`/data/item`、`/data/room`、`/data/dbased`、`/data/familyd`、`/data/leagued`、`/data/vipd`、`/backup`、`/dump`、`/temp`。

## Recommendations for New Development

1. 先冻结上述 canonical schema 和引用图，再写只读解码器；不要先写覆盖式转换脚本。
2. 用版本化 envelope、generation manifest 和 active pointer 取代账号/角色双文件的隐式提交；保存失败必须留下可诊断的未提交 generation。
3. 把 autoload、DBASE_D、baibao、mail、room/item、family/league/VIP 作为显式迁移单元；每个单元都需要 owner、source hash、引用和恢复状态。
4. 在新格式中启用完整性校验、未知字段保留、坏档 quarantine 和可重复迁移；不要复用旧版被注释的 `sec_id` 校验作为唯一保证。
5. 将“文件存在”“restore 成功”“setup 后对象可用”“进入世界”“离线重启后仍可恢复”分别建模和分别验收。
6. 以合成 fixture 和隔离驱动做 B-01 至 B-14；只有在真实运行证据补齐后，才给出角色级或整体迁移结论。

## Source path:line evidence index

- `TANGMEN/include/globals.h:7-21,87-94`：数据、备份、转储、临时目录以及 LOGIN_OB/USER_OB 常量。
- `TANGMEN/adm/single/master.c:10-23,40-91`：连接入口和崩溃双文件转储。
- `TANGMEN/clone/user/login.c:18-30,55-61`：登录对象生命周期和账号路径。
- `TANGMEN/adm/daemons/logind.c:70-227,229-320,322-494`：握手、账号恢复、角色分支、创建、进入世界和重连。
- `TANGMEN/clone/user/user.c:112-197`：角色路径、保存、autoload 保存触发和被注释的恢复完整性校验。
- `TANGMEN/feature/save.c:3-23`：save_object/restore_object 包装。
- `TANGMEN/feature/dbase.c:7-10,20-60,99-102,104-162`：持久 dbase 与临时 dbase。
- `TANGMEN/feature/skill.c:5-9,15-22,148-185`：技能映射集合。
- `TANGMEN/feature/condition.c:9-10,74-141`：持续条件保存和心跳消费。
- `TANGMEN/feature/alias.c:9-13`、`TANGMEN/feature/attack.c:9-18`：持久/运行时字段边界。
- `TANGMEN/feature/autoload.c:3-26,28-97`：对象路径/参数保存和缺失对象处理。
- `TANGMEN/inherit/char/char.c:55-64,77-220`：setup、心跳和自动保存。
- `TANGMEN/cmds/usr/save.c:9-28`、`TANGMEN/cmds/usr/quit.c:47-132`：双文件保存与退出路径。
- `TANGMEN/adm/daemons/backupd.c:137-168`、`TANGMEN/cmds/arch/restore.c:81-225`：备份和破坏性恢复流程。
- `TANGMEN/clone/misc/baibao.c:24-31,121-181`、`TANGMEN/clone/misc/mailbox.c:49-95,106-137`：宝物袋/邮件独立文件与字段。
- `TANGMEN/adm/daemons/dbased.c:14-18,39-46,69-99,132-205`：对象路径索引的全局 dbase。
- `TANGMEN/inherit/room/privateroom.c:13-16,48-112`、`buildroom.c:64-97,208-217`：私宅、autoload、出口和动态房间。
- `TANGMEN/feature/itemmake.c:418-459,463-484,585-599`：强化装备 DBASE 数据和自动装备参数。
- `TANGMEN/adm/daemons/familyd.c:8-10,20-75,263-336,470-521`、`leagued.c:8-21,26-67,338-369,420-486`：门派/联盟全局状态。
- `TANGMEN/adm/daemons/vipd.c:7-45,202-230`：VIP daemon 与跨对象 vdata。
- `TANGMEN/feature/banker.c:6-17`、`TANGMEN/d/changan/prison.c:62-70`：角色 dbase 中的 balance。
- `TANGMEN/adm/daemons/updated.c:150-384`、`TANGMEN/adm/single/importer.c:119-161,273-344,384-621`：清理联动和历史迁移器可复用的边界参考；历史迁移器不得直接在真实数据上运行。

## 当前未完成事项

- 尚未读取或解码真实 `.o` 内容，尚未在隔离驱动中调用 `restore()`。
- 尚未对任何真实角色、账号、物品、邮件、私宅、门派/联盟或 VIP 数据执行迁移、修复、保存或恢复。
- 尚未取得运行中的服务版本、驱动版本、配置、在线对象和真实重启后行为证据。
- 因此不能宣称“整体迁移完成”“角色兼容”“离线恢复成功”或“重写后行为等价”。下一步只能在隔离副本上实现只读核对器，并用测试矩阵补齐运行证据。
