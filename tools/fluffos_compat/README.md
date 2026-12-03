# fluffos_compat — 让原 ZFXX mudlib 跑在现代 FluffOS 上所需的全部改动

**定位**：把「现代 FluffOS v2026.1101.0 启动原 mudlib」所需的方言修补集中成一个可检查、可复现、可回归的补丁集。不含任何玩法改动，不含任何玩家可见的行为改变（唯一可见效果是**去掉**刷屏的编译警告）。

## 为什么只有 5 处

2026-11-28 的隔离实测：原 mudlib（14 145 个 `.c`）在现代驱动上 **0 编译错误**，运行期问题全部收敛到 `efun::message()` 的第四参数类型（旧驱动接受 `0`，新驱动只接受 object / object[]）。`apply.py` 里每条补丁的 `why` 都写明它是从哪次真实报错里读出来的；**没有一条是预防性猜测**。新增补丁的门槛：必须先有一条实测报错或玩家可见回归。

## 一个必须记住的 LPC 陷阱

在 `simul_efun` 对象**内部**，裸写的 `message(...)` 编译成 **efun 调用**，而不是同文件里定义的那个 `message()` 包装函数。所以：

- 外部对象调 `message()` → 走包装函数（补丁 2 在那里归一化）；
- `simul_efun` 自己的 `tell_room()` / `shout()` / `message_system()` → 直连 efun，包装函数**保护不到**（补丁 1 / 4 / 5）。

因此「全部玩家文本都汇聚到 message() 包装」这个说法只对其他对象成立。做事件桥时不能只挂包装函数，必须同时挂 `simul_efun` 内的 `tell_room`/`write`/`say`/`shout` 出口。

## 两类补丁：方言修补 vs 原服缺陷

`apply.py` 现在管理两个互不混淆的家族：

| 家族 | id 前缀 | 定义位置 | 修什么 |
|---|---|---|---|
| 驱动方言补丁 | `simul-efun-*` / `master-*` | `apply.py` 内 `DIALECT_PATCHES` | 只让现代 FluffOS 接受原 mudlib；换回老驱动就不需要 |
| 原服缺陷补丁 | `mudfix-*` | `mudlib_fixes/` 包（自动加载） | 原 mudlib 自身的真实缺陷，换任何驱动都修不好 |

原服缺陷补丁有两种形态：

```python
{"id": "mudfix-...", "file": "...", "why": "...", "old": "...", "new": "..."}  # 就地改既有文件
{"id": "mudfix-...", "file": "...", "why": "...", "add": "<文件全文>"}       # 补原库缺失的文件
```

`add` 形态的语义：**目标不存在才写入，已存在即视为「already applied」**。新增文件的
正文放在 `mudlib_fixes/templates/*.c`，模块导入时读入 `add` 字段——这样文件本身是真实
字节，可以直接和原库同类文件 `diff` 核对，不用在 Python 字符串里维护转义。

当前 `mudfix-*` 只有 `poison_conditions.py` 一个家族：按
`kernel/evidence/gap_closure/03_damage_hooks.md` 的 B1–B8，补写 6 个缺失的中毒条件程序
（覆盖 7 个技能调用点，`x2_sandu` 被两个技能共用），并修 `xuanming_poison` 的接口错配。
B9（`qingmang-jian` 的 `random(0)` 死分支）**有意不改**：原服即死代码，改了反而引入行为变化。

写入统一用 `newline="\n"`：原 mudlib 是 LF，Windows 文本模式会把整文件改写成 CRLF。

## 幂等与冲突

### 判定顺序：状态清单优先

每个 mudlib 副本根下有一份 `.zfxx_patches.json`（只在副本里生成，不进仓库；驱动按名字加载 `.c`/`.h`，不扫描根目录），路径只由 `--lib` 决定：

```json
{
  "schema_version": 1,
  "applied": [
    {
      "id": "simul-efun-tell-room-exclude",
      "applied_at": "2026-11-28T14:39:25Z",
      "patch_digest": "f215ed9753a843d6"
    }
  ]
}
```

`apply.py` 对每条补丁按这个顺序判定：

1. **id 在清单里且 digest 相同** → 已应用，连文件都不读；
2. **id 在清单里但 digest 变了** → 打印「补丁定义已变更（digest x -> y），建议重放」，再按文本重新判定（摘要不匹配本身不判失败）；
3. **文本兜底** → `new` 在文本里 / 删除形态的 `old` 已不在 / `add` 目标已存在 → 视为已应用，并补登记进清单（老副本没有清单时走这一步，随后重建清单）；
4. 否则施加，成功后写清单。

`--check` 只读不写：不创建、不修改清单。

### 两种真实踩坑（都别再犯）

**坑 1：`new=""` 永远为真。** 旧实现用 `if p["new"] in text` 判「已应用」。想删一段代码只能把 `new` 写成空串，而空串在任何文本里都存在 → 补丁被永久当成已应用，一次都没执行过。上一批只能绕成「整段重写、保留非空 `new`」，属于规避而非修复。现在删除是一等形态：

```python
{"id": "...", "file": "...", "why": "...", "old": "<要删掉的整段>", "delete": True}
# 或者直接省略 new：{"id", "file", "why", "old"} 也表示删除
```

判据是「`old` 已不在文本里」，不再依赖空串，所以 `new=""` 这种写法再也不会静默跳过补丁。删除形态要求 `old` 在文件里恰好出现 1 次，多或少都报 FAIL 而不是猜。

**坑 2：重叠补丁互相破坏幂等。** `mudfix-p13-fly-mu-amu` 的 `new` 哨兵跨了 `"jin"` / `"shui"` 两行，而 `mudfix-p15-fly-wuxing-stub-open/close` 要处理的正是这两行之间的四条仙宗登记。若真把那两行删掉，p13 二次施加时 `"new" in text` 不再成立 → `expected exactly 1 match, got 0` 的 FAIL。上一批只能改用块注释（登记留在注释内、原文不消失）规避。

现在 p13 一旦记进清单，二次施加**根本不看文本**；锚点被兄弟补丁吃掉也不会 FAIL——这就是「清单优先」的意义：文本只是老副本的兜底，不是幂等的唯一依据。实测在副本里手动删掉 p13 哨兵那一行后：有清单 → 全集 298 条全 OK 且文件零改动；删掉清单 → 退回旧行为并准确 FAIL 在 `mudfix-p13-fly-mu-amu`。

### 加载期重叠检测

同一文件的两条就地补丁，若 A 的 `old`/`new` 与 B 的 `old`/`new` 存在**包含**（含相等），或**首尾重叠 ≥ 8 字符**，加载时就打印：

```
[WARN] 同文件补丁区间重叠 cmds/usr/fly.c: mudfix-p13-fly-mu-amu <-> mudfix-p15-fly-wuxing-stub-open（old 与 old 互相包含）
[NOTE] 1 对补丁的锚点区间相交：先施加者会改动后者的锚点。幂等已由 .zfxx_patches.json 记账兜底，但新写补丁时不要把 old 锚在别人会改的段上。
```

警告不阻止运行；`--check` 把它计入 `SUMMARY ... overlap=N` 作为需要注意项，不算 FAIL。当前全集里已知且预期只有 p13/p15 这一对（恰好就是坑 2）。`find_overlaps()` 是字符串级静态判定，不解析文件偏移——真要精确区间再上 AST。

### 补丁摘要（digest）与重放提示

每条补丁的 digest = `sha256(id | file | 形态 | old/new 或 add 正文)[:16]`。补丁定义被改写后 digest 不匹配，只提示「建议重放」；若文本已符合新定义，顺手把新 digest 记回去。只改 `why` 不算定义变更。

### 防二次转义（真实回归）

2026-11-28 改写 `apply.py` 时，4 条 `message.c` 方言补丁的 `old` 被写成了**字面「反斜杠 + t」两字符**，而原文件那里是真实 TAB（0x09），锚点永远匹配不上，`--check` 与 boot 一起 FAIL。现在加载期有 `escape_guard()`：若某条 `old`/`new` 原样匹配不上、但把字面 `\t`/`\n` 还原成真实 TAB/换行后就能匹配，就按补丁定义错误拒跑（rc=2），打印 patch id 与字节偏移；`--check` 同样触发。这条检查专治「改共享机制时改坏别人东西」，细节见 `kernel/evidence/fluffos_compat/PATCH_STATE.md`。

```bash
# 25 项断言：删除形态、清单幂等、重叠检测、老副本兜底、摘要变更、非法定义、二次转义
py -3 zfxx_next/tools/fluffos_compat/apply.py --selftest
```

## 用法

```bash
# 打到隔离副本（幂等；已打过的会跳过）
py -3 zfxx_next/tools/fluffos_compat/apply.py --lib tmp/zfxx_spike/lib

# 只检查：既能验证原始源码可干净套用，也能验证副本已打好
py -3 zfxx_next/tools/fluffos_compat/apply.py --lib mudlib --check

# 端到端：从只读原版全新复制 → 打补丁 → 起驱动 → 断言零错误（端口 15101/15104）
py -3 zfxx_next/verify/fluffos_boot.py
```

`--check` 在源码漂移（某条 `old` 匹配数 ≠ 1）时**失败并说明是哪个文件**，不会静默跳过——补丁与源码脱节必须显式暴露。

## 文件

| 文件 | 作用 |
|---|---|
| `apply.py` | 入口：5 条方言补丁在此定义（`DIALECT_PATCHES`），并自动加载 `mudlib_fixes/` 下所有模块的 `PATCHES`；支持就地改与新增文件两种形态 |
| `mudlib_fixes/` | 原服缺陷补丁包：`__init__.py` 自动发现子模块，`poison_conditions.py` 为中毒条件家族，`templates/*.c` 是新增文件的真实正文 |
| `config.fluffos.template` | 实测可用的驱动配置（端口与 mudlib 目录由 `fluffos_boot.py` 注入） |
| `../../verify/fluffos_boot.py` | 端到端验证：复制 → 补丁 → 启动 → 协议探针 → 心跳 15s → 断言 0 编译错误 / 0 运行期错误 |

## 当前实测结果

见 `zfxx_next/kernel/evidence/fluffos_compat/REPORT.md`：启动 0 编译错误；打补丁前每秒 4 条 `Bad argument 4 to EFUN message()`，打补丁后 0 条；完整建角→游玩→存盘重登全部走通。
