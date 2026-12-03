# content_extract：数据优先抽取

从 `tools/lpc_index` 的静态证据（SQLite + manifest）与只读 LPC 源树抽取规范 JSON，
供迁移对照使用。抽取只读取源码字面量与 `#define`，**不执行 LPC、不连接驱动**；
静态无法确定的字段写入记录的 `unknown`，不做启发式猜值。

## 用法

工作目录任意，只要 `tools/` 在 `sys.path`（推荐从 `tools/` 下用 `-m`）：

```bash
cd tools
py -3 -m content_extract extract --domain items          # -> content/data/items.json
py -3 -m content_extract extract --domain rooms          # -> content/data/rooms.json
py -3 -m content_extract extract --domain all --check     # 幂等自检，不写文件
py -3 -m content_extract validate                         # schema + 行号 + 差集
py -3 -m content_extract coverage                         # -> content/data/migration_coverage.json
```

等价独立脚本（可在仓库任意目录执行）：

```bash
py -3 tools/content_extract/validate.py
py -3 tools/content_extract/coverage_report.py
```

常用参数：`--index <lpc_index 输出目录>`（默认 `tools/lpc_index/_out/zfxx`）、
`--src <源树根>`（默认取 manifest 的 `config.src`）、`--limit N`（只处理前 N 个候选，测试用）。

## 输出约定

- 信封字段：`schema_version`、`domain`、`tool`、`source_root`、`index`（manifest 的逻辑摘要）、
  `counts`、`unknown_summary`、`unparsed_reasons`、`abstract_reasons`、`records`、`unparsed`、`abstract`。
- 每条记录含 `schema_version`、`id`、`source`（`相对文件:行号`）、`notes`、`unknown`、`dynamic`。
- `counts.candidates = records + unparsed + abstract`；`abstract` 是 `inherit/` 下的抽象基类模型
  （源里没有身份声明、不可实例化），单列而不混进 `unparsed`。
- 排序：记录按 `id` 升序；JSON 键排序、UTF-8、LF、末尾一个换行。
  输出中不含时间戳或随机量，同一输入连续两次运行逐字节一致（`--check` 校验）。

## 抽取口径

- **候选**：`inherits` 关系做反向可达，取继承闭包包含
  `inherit/item/item.c`（items）或 `inherit/room/room.c`（rooms）的程序；
  排除 `backup/` 下带日期的历史副本。
  items 另加 `INCLUDE_FALLBACK` 的 10 条显式路径（`inherit/item/combined.c` 是独立基类，
  `COMBINED_ITEM`/`THROWING` 后代不在 item.c 的反向可达里）；rooms 另加
  `INCLUDE_FALLBACK` 的 `d/fuben_huanjing/huanjing`（world_full 登记为房间的动态模板）。
- **扫描位置**：items 扫描 `create()`/`setup()`；rooms 另加 `reset()`
  （部分房间的出口只在 reset 中设置）。
- **字面量**：字符串拼接（含相邻字符串与 `__DIR__"x"`）、heredoc、数组、mapping、
  整数位运算、`#define`（include 目录 + 文件内本地宏，支持简单函数式宏）。
- **静态数组下标**：`titles[random(sizeof(titles))]` 若数组元素清洗 ANSI 后全部同文，
  归约为该文本；全为装饰空串时按空串并入拼接；元素不同则保持动态（不猜第一个元素）。
  文件级数组（`string *names = ({...});`）与函数内局部数组都会收集。
- **动态拼接静态片段**：`"武塔第"+z+"层"` -> `"武塔第层"`（与 `content/data/world_full`
  的既有口径一致）；纯动态、无静态片段时仍进 `unparsed`。
- **局部字符串**：`string name = HIY "..." NOR;` 后 `set_name(name, ...)` 可静态解析。
- **继承字段**：`skill_type`、`armor_type` 若本文件未声明，按继承链从 `inherit/` 模型文件里
  读取静态字面量；rooms 的 `short` 若本文件没有，也从自定义房间模型继承。
- **多值 short**：同一文件多处 `set("short", ...)` 时取第一个非空静态值（LPC 覆盖语义；
  `set("short","")` 占位不算），并记 `short_first_nonempty_of_N`。
- **unknown 语义**：只收录「源里有声明但静态不可判定」或「应可判定却冲突」的字段；
  源里根本没有该声明时字段为 `null`，属静态确认的缺失，另在 `notes`/`dynamic` 中可追溯。
  `equip` 只记录本文件声明的 `armor_*` 覆盖值，不含模型默认值（`armor_type` 除外，见上）。

## 校验与报告

- `validate`：schema（`schema.py` 的 JSON Schema 子集）、`source` 指向的文件与行号存在性、
  与 `objects_full.json` / `world_full.json` 的差集（新增/缺失/冲突）。行号或 schema 失败
  返回非 0；差集只报告，不影响退出码。
- `coverage`：按域输出「源候选数 / 已抽取 / 未解析 / 抽象基类 / 冲突」，写 `migration_coverage.json`；
  只报告，不接入 `verify/gate.sh`。

## 测试

```bash
cd kernel && PYTHONPATH=. py -3 -m pytest -q tests/test_content_extract.py
```

测试在临时目录自建源树与最小 SQLite 索引，跑真实抽取管线，覆盖 schema、行号、
幂等、差集自洽与坏数据拒绝；不依赖 271MB 的真实索引，也不写 `content/data`。
