# TANGMEN `/cmds/app` 权限宏与命令树独立审计

- 审计日期：2026-11-20（Asia/Shanghai）
- 工作区：`.`
- 范围：`TANGMEN/include/command.h` 的权限路径宏、`feature/command.c` 的角色路径选择、`adm/daemons/commandd.c` 的命令目录扫描、virtual/master fallback、实际命令树和代表性 `SECURITY_D->valid_grant()` 检查。
- 约束：只读审计；本报告未修改 TANGMEN 源码、命令目录、权限配置、存档或运行服务。报告写入是唯一新增内容。
- 证据分层：S=源码静态，O=目录/清单扫描，F=本报告的离线核对；没有 FluffOS listener，因此不存在 I/R 级运行证据。
- `changed_branch=permission_command_path_audit`; `changed_field=app_path_presence_and_role_command_search_semantics`.

## 结论

当前工程在源码静态层明确存在六组权限路径宏对同一个不存在的 `/cmds/app/` 目录的引用：`ADM_PATH`、`ARC_PATH`、`WIZ_PATH`、`APR_PATH`、`IMM_PATH`、`PLR_PATH`（`include/command.h:3-8`）。当前 `TANGMEN/cmds` 只有 `adm, arch, chat, imm, skill, std, usr, wiz` 八个物理子目录；对整个 `.` 的强制递归目录/文件扫描没有发现 `cmds/app` 路径、`app` 目录或 app 命令文件。工程没有为 `/cmds/app/` 提供仓库内 virtual object fallback：`adm/daemons/virtuald.c:13-18` 的 `compile_object()` 恒返回 0，`adm/single/master.c:30-37` 只委托给该 daemon。

因此 `/cmds/app/` 是**需要补写的兼容/清单缺口**，不是已证实可以删除的死代码，也不是已证实所有旧 app 命令均丢失。`commandd.c` 的静态控制流会对该 path 调用 `get_dir()`，若没有目录/条目则不写入 `search[dir]`，`find_command()` 随后继续其他 path；缺失目录在实际 FluffOS driver 中的返回/日志细节仍为 UNKNOWN。没有历史 app 目录或 app 文件可供映射，不能擅自创建空目录或补造命令。

本审计不宣称权限系统、命令可达性或整体重写完成。

## 1. 权限宏与角色路由

### 1.1 六个含 app 的宏

| 宏 | 源位置 | 顺序（静态） | app 引用 |
|---|---|---|---:|
| `ADM_PATH` | `include/command.h:3` | `adm, arch, wiz, app, imm, usr, std, skill` | 1 |
| `ARC_PATH` | `include/command.h:4` | `adm, arch, wiz, app, imm, usr, std, skill` | 1 |
| `WIZ_PATH` | `include/command.h:5` | `adm, arch, wiz, app, imm, usr, std, skill` | 1 |
| `APR_PATH` | `include/command.h:6` | `adm, arch, wiz, app, imm, usr, std, skill` | 1 |
| `IMM_PATH` | `include/command.h:7` | `adm, arch, wiz, app, imm, usr, std, skill` | 1 |
| `PLR_PATH` | `include/command.h:8` | `skill, std, usr, adm, arch, wiz, app, imm` | 1 |

`UNR_PATH`, `NPC_PATH`、`PNE_PATH`（`command.h:9-11`）不含 app。六个含 app 的宏各有 8 个路径、各 1 个 app 项；它们不是六套不同的目录边界，而是五个 privileged macro 完全相同、另一个 player macro 仅改变顺序。

`feature/command.c:118-174` 将角色映射到这些宏：非玩家/NPC（且非 chatter）→`NPC_PATH`（139）；`(admin)`→`ADM_PATH`（144）；`(arch)`→`ARC_PATH`（148）；`(wizard)`→`WIZ_PATH`（152）；`(apprentice)`→`APR_PATH`（156）；`(immortal)`→`IMM_PATH`（160）；囚犯→`PNE_PATH`（165）；普通玩家→`PLR_PATH`（167）；chatter 随后移除 skill/usr（170-174）。这证明 path 选择存在，但不证明每个 role 的实际命令加载或权限行为。

### 1.2 命令加载调用图

```text
char::enable_player()
  -> feature/command.c:set_path(my_path)                  [S:118-174]
  -> command_hook()->find_command(verb)
  -> COMMAND_D->find_command(verb, path)                  [S:10-12, 56-75]
      -> commandd.rehash(path[i])                         [S:64-70]
          -> get_dir("/cmds/app/")                       [S:27-30]
          -> enumerate *.c and *.alias                    [S:32-48]
          -> search[dir] only if sizeof(cmds)              [S:50-51]
      -> first matching path result or 0                  [S:64-75]
```

`commandd.c:20-25` 只拒绝不以 `/cmds/` 开头的 path；`/cmds/app/` 通过该格式检查。`commandd.c:27-51` 没有显式 `file_size`/`directory_exists` 分支，也没有为缺失 app 记录结构化 error；因此静态上只能得出“尝试 rehash 后若无 search 项则跳过”，不能得出 FluffOS 对 `get_dir` 缺失路径的确切返回值或日志。

### 1.3 权限检查边界

路径优先级不是唯一的授权机制。代表性命令静态检查：

- `cmds/adm/clear.c:15-16` 调用 `SECURITY_D->valid_grant(me, "(admin)")`；
- `cmds/arch/call.c:18-19` 要求 `(arch)`；
- `cmds/wiz/clone.c:13-14` 要求 `(wizard)`；
- `cmds/imm/goto.c:14-15` 要求 `(immortal)`。

但这不是全量证明：对 `cmds/adm`, `arch`, `wiz`, `imm` 的静态启发式扫描发现少数文件没有 `wizardp/SECURITY_D/is_admin` 字样（例如 `cpasswd.c`, `p2.c`, `chinese.c`, `smash5.c`），这些命令是否通过其他继承/调用链保护、是否为低风险辅助命令需逐项核对。由于所有 privileged path 宏相同，不能把 path 选择本身当作最小权限隔离。

## 2. 实际目录与动态/virtual 路径核对

### 2.1 目录扫描

扫描包含 `.\TANGMEN`、`build`、`backup`、`clone`、`bad`、`bak`、`tmp` 的强制递归目录和文件名，未发现名为 `app` 的目录或包含 `cmds\app` 的文件。对整个 `.` 的宽扫描同样为 0。该结果是 O 级，不证明旧版本、外部部署包或运行时挂载点没有 app 内容。

当前 `TANGMEN/cmds` 的物理命令目录和源计数（O）：

| 目录 | `.c` | `.alias` |
|---|---:|---:|
| `adm` | 37 | 0 |
| `arch` | 35 | 0 |
| `chat` | 11 | 0 |
| `imm` | 8 | 1 |
| `skill` | 43 | 22 |
| `std` | 77 | 5 |
| `usr` | 72 | 1 |
| `wiz` | 35 | 0 |

### 2.2 `/cmds/app/` 直接引用

全树严格 GB18030 文本扫描只找到 6 行，全部位于 `include/command.h:3-8`；未发现 app 目标、alias、`load_object`, `find_object`, `call_other`, virtual route 或配置引用。`adm/daemons/virtuald.c:15-18` 返回 0，也没有把 app path 映射到其他目录。这里“未发现”不能排除预处理器拼接、运行时外部文件或部署覆盖。

## 3. 可复核命令与原始结果

### 3.1 宏、目录和静态 rehash 模型（F/O）

命令：

```text
py -3 - <<'PY'
# parser used by the audit; reads command.h as GB18030,
# counts app paths and compares physical cmds directories.
PY
```

字面输出（exit 0）：

```text
MACROS_WITH_APP=6 names=ADM_PATH,ARC_PATH,WIZ_PATH,APR_PATH,IMM_PATH,PLR_PATH
APP_REFERENCES=6
PHYSICAL_COMMAND_DIRS=8 names=adm,arch,chat,imm,skill,std,usr,wiz
APP_PHYSICAL_DIR=False
ADM_PATH_MISSING_DIRS=/cmds/app/
ARC_PATH_MISSING_DIRS=/cmds/app/
WIZ_PATH_MISSING_DIRS=/cmds/app/
APR_PATH_MISSING_DIRS=/cmds/app/
IMM_PATH_MISSING_DIRS=/cmds/app/
PLR_PATH_MISSING_DIRS=/cmds/app/
STATIC_REHASH_MISSING_APP=skip_after_rehash_if_search_undefined
RUNTIME_GET_DIR_AND_PERMISSION_SWITCH=UNKNOWN
```

### 3.2 编码/换行和源 hash（F）

命令对未修改的源文件执行严格 GB18030/UTF-8 解码、CRLF 和 SHA-256 读取；未写回任何源文件。结果：

- `include/command.h`：1750 bytes，GB18030 PASS，UTF-8 PASS，LF-only 34；SHA-256 `8FEFC6B26D877B12518F45DCD9752A82E6E8E4DC03740D8772DFD01C7A6D6045`。
- `feature/command.c`：3781 bytes，GB18030 PASS，UTF-8 FAIL，CRLF 191，bare LF 0；SHA-256 `9F91AA4092F1626F8030FB1E9845A0ADF9FFAD07C0D712DEDA5D5DA5F1E6CAE2`。
- `adm/daemons/commandd.c`：1431 bytes，GB18030 PASS，UTF-8 FAIL，LF-only 76；SHA-256 `32314EB66A35C08181AF0D1778A56CD19E585FF8CA3638D156D9062CAF1FD33F`。
- `adm/daemons/virtuald.c`：源码只读，未改动；`compile_object()` 静态返回 0。

## 4. Findings and status ledger

| ID | 严重度 | 项目 | 证据 | 状态 | 后续 |
|---|---|---|---|---|---|
| PERM-APP-01 | P1 兼容缺口 | 六组 path 宏引用物理缺失 `/cmds/app/` | `command.h:3-8`; 目录 O=0; `commandd.c:27-51` | 需要补写 / 运行语义无法确认 | 在隔离 FluffOS 中为普通、immortal、wizard 分别设置 path，显式 `rehash("/cmds/app/")`，记录 raw `get_dir`、cache、错误/跳过；再对照旧 backup/release manifest（当前本地无 app）。不创建空目录替代证据。 |
| PERM-APP-02 | P2 权限边界 | 五个 privileged macro 完全同数组，PLR 也包含 privileged paths；path 不是最小权限隔离 | `command.h:3-8`; role routing `feature/command.c:144-167`; representative `valid_grant` guards | 无法确认（静态风险） | 对所有命令逐项检查 `main`/继承/授权；在隔离临时角色测试 `find_command`、command result、拒绝消息和 `valid_grant`。 |
| PERM-APP-03 | P3 运行证据缺口 | app 缺失时 get_dir/rehash 行为、virtual path 和客户端命令回显未运行验证 | `commandd.c:27-30,50-70`; `virtuald.c:15-18`; 当前无 FluffOS listener | 无法确认 | 启动隔离副本并记录权限切换、`query_path`, `COMMAND_D->test`, command cache、unknown command 和重连。 |

状态分类严格使用：已重写并验证 / 已有等价实现并验证 / 需要补写 / 无法确认 / 用户接受的调整。本审计将宏解析和静态调用图标为“已有等价实现并验证（S/O边界）”，但把 `/cmds/app` 缺口和 runtime 行为保持为上表的“需要补写/无法确认”。

## 5. 最小动态验证矩阵（未执行）

| case | 隔离输入 | 必须记录 | 通过条件 |
|---|---|---|---|
| APP-MISSING | 临时副本；普通玩家/immortal/wizard；调用 `enable_player` 后运行 `COMMAND_D->find_command` | `query_path`, `get_dir`返回、rehash缓存、错误/跳过和命令结果 | 缺失目录不崩溃；语义明确且可诊断；无 app 命令不误称丢失 |
| APP-HISTORIC | 仅在隔离副本放入已核实的历史 app command fixture | verb→target、权限、消息、event | 映射保留稳定 ID；每条命令有 grant/拒绝证据 |
| ROLE-CROSS | 临时 admin/arch/wizard/apprentice/immortal/player | 同一 verb 在 6 种 path 的 resolved target 与 `valid_grant` | path 顺序和授权结果一致；未授权命令 fail-closed |
| CACHE-REFRESH | 增加/删除 fixture 命令后重新 `rehash`/重启 | cache revision、旧/新解析 | 不使用陈旧 command object；失败可恢复 |

这些步骤需要隔离 FluffOS/临时角色；当前没有 listener，未执行，不能把计划当结果。

## 6. 未覆盖与交付边界

- 未获取旧发布包、外部备份或运行时 `/cmds/app` 挂载内容；当前本地搜索为 0 不是历史不存在证明。
- 未编译 LPC、启动 FluffOS、运行权限切换、执行 `get_dir`、真实客户端或 MCP；`commandd.c` 对不存在 path 的具体 driver 返回/错误格式仍 UNKNOWN。
- 未修改六个宏、创建 app 目录、调整权限模型或删历史材料。
- 此报告只覆盖 command path/app 引用，不能推断任务、NPC、地图、经济、存档、AI 或全项目整体重写状态。

## 7. 交付与状态

- 主报告：`.\docs\parallel_agents\36_permission_app_reference_audit.md`
- 事务工件目录：`.\tmp\permission_app_reference_audit_20261120`
- `MODIFIED_FILE` 是本报告的 UTF-8 副本；正式报告与 `MODIFIED_FILE` 逐字节相同。
- `DIFF_FILE.diff` 显示 baseline（空文件）到报告的新增内容；`ROLLBACK.sh` 只作用于独立 rollback copy，正式报告保持新增。
- 原始 TANGMEN 源码 hash 在审计期间保持不变。
