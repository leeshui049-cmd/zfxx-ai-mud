# d/city NPC / 物品抽取报告

由 `content/tools/extract_objects.py` 生成，源目录只读。数据文件为
`content/data/city_objects.json`，格式依据见 `content/FORMAT.md`。

## 覆盖统计

| 指标 | 数量 |
| --- | --- |
| 扫描房间文件 | 217 |
| 房间数（按 id） | 217 |
| 源码出现 `set("objects"` 的房间（含注释/空映射） | 139 |
| —— 只出现在注释里 | 2 |
| —— 空映射 `([ ])` | 47 |
| 语法上写了 `set("objects")` 的房间 | 90 |
| 有对象引用的房间 | 90 |
| 有 `item_desc` 的房间 | 43 |
| 对象引用条数 | 144 |
| 去重后对象文件 | 117 |
| —— NPC | 106 |
| —— 物品 | 11 |
| —— 无法分类 | 0 |
| 对象文件命中（存在） | 117 |
| 对象文件缺失 | 0 |
| —— 路径别名修正 | 3 |
| 引用无法解析 | 0 |
| 数量非字面量 | 0 |
| 有 name 的对象 | 117 |
| 有 long 的对象 | 105 |
| item_desc 条目 | 56 |
| item_desc 值无法解析 | 13 |

## 口径说明

- 对象路径统一**去掉前导 `/` 与 `.c`**，与 `city_rooms.json` 的房间 id 一致；
  原服条目里的动作串用 `file_name()`，带前导 `/`（依据见 FORMAT.md）。
- `__DIR__"x"` 按房间所在目录解析；`CLASS_D("x") + "/y"` 按
  `include/globals.h:145` 展开为 `/kungfu/class/x/y`；其它宏/变量不猜。
- 数量只接受整数字面量；非字面量记入房间 `notes`，`quantity` 为 null。
- 「源码出现」用原文子串计数（含注释、含空映射）；「有对象引用」只算词法器
  剥掉注释后仍然存在的非空 mapping，所以两个口径不同，不是漏抽。
- 分类依据 inherit 链：出现 `/inherit/char/` 记为 NPC，否则出现
  `/inherit/` 记为物品，都解析不到记为 unknown。
- 对象字段只取源码里的**字面量**；`clonep()` 分支里 `set_default_object(__FILE__)`
  的字段在蓝图 `else` 分支里，照样会被扫到（同一文件的 token 流）。

## 对象文件缺失（confirmed-missing）

无。

## 路径别名（对象引用，缺陷修正）

源文件里少数 `set("objects", ...)` 键写成「无前导 `/` 但其实是根路径」的字面量。
按 LPC 纯相对名规则会相对房间目录拼成 `d/city/adm/npc/...`，文件不存在。
`content/data/path_aliases.json` 登记这些内容笔误；抽取器只在目标文件确实存在
时应用，每条都带源码位置与目标文件 name 的证据。

| 房间 | 原文 | 原解析结果 | 修正目标 | 源码位置 | 存在性证据 |
| --- | --- | --- | --- | --- | --- |
| `d/city/qianzhuang` | `"adm/npc/licai"` | `d/city/adm/npc/licai` | `adm/npc/licai` | `d/city/qianzhuang.c:22` | adm/npc/licai.c 存在；adm/npc/licai.c:10 set_name(HIY "理财钱老板"NOR, ({ "lc", "lc" })) → name=理财钱老板 |
| `d/city/shiji` | `"adm/npc/beastseller"` | `d/city/adm/npc/beastseller` | `adm/npc/beastseller` | `d/city/shiji.c:21` | adm/npc/beastseller.c 存在；adm/npc/beastseller.c:33 set_name(HIY"幻兽商人"NOR, ({ "shang ren", "ren", "shangren" })) → name=幻兽商人 |
| `d/city/wuguan/wuchang4` | `"adm/npc/renou"` | `d/city/wuguan/adm/npc/renou` | `adm/npc/renou` | `d/city/wuguan/wuchang4.c:35` | adm/npc/renou.c 存在；adm/npc/renou.c:7 set_name(HIM "测试人偶"NOR, ({"ren"})) → name=测试人偶 |

## 引用无法解析 / 数量非字面量

无。

## 对象最多的房间（前 20）

| 房间 | 对象引用 |
| --- | --- |
| `d/city/zuixianlou3` | 6 |
| `d/city/gbxiaowu` | 5 |
| `d/city/majiu` | 4 |
| `d/city/kedian` | 4 |
| `d/city/ximen` | 3 |
| `d/city/pomiao` | 3 |
| `d/city/nanmen` | 3 |
| `d/city/nandajie2` | 3 |
| `d/city/nandajie1` | 3 |
| `d/city/lichunyuan` | 3 |
| `d/city/jiaowai4` | 3 |
| `d/city/jiaowai2` | 3 |
| `d/city/jiaowai10` | 3 |
| `d/city/bingyin` | 3 |
| `d/city/beimen` | 3 |
| `d/city/zuixianlou2` | 2 |
| `d/city/ymzhengting` | 2 |
| `d/city/yaopu` | 2 |
| `d/city/wuguan/wuchang4` | 2 |
| `d/city/qianzhuang` | 2 |

## 无法分类的对象

无。

## 字段缺失（有文件但没取到 name）

无。
