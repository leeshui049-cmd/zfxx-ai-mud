# TANGMEN 物品、装备、库存、交易与经济域盘点

- 盘点日期：2026-11-20
- 代码根：.\TANGMEN
- 目标：为兼容旧角色存档、物品玩法、商店/交易/奖励和 AI/真人同规则的全面重写提供源码证据、域契约、经济不变量、迁移风险和隔离验收矩阵。
- 本文范围：物品身份与模板、对象生成/移动/销毁、堆叠拆分/合并、掉落/拾取、背包/装备/耐久/重量、普通货币/银行/元宝、商店、玩家交易、拍卖、寄售、任务/战斗/活动奖励、持久化与登录恢复。
- 只读边界：只读旧 LPC/FluffOS 源码；没有启动 FluffOS，没有连接正式服，没有登录角色，没有读取 token/password/实际存档值，没有修改旧源码、AI/MCP、配置或存档。本报告不把静态推断写成运行时结论。

## 0. 证据等级与扫描边界

本文统一使用以下标签：

- [已证实-静态]：源码分支、字段、调用顺序或保存路径可由指定 source:line 直接确认。
- [部分证据]：由多个静态入口/离线扫描归纳，存在未覆盖的动态入口、注释、条件分支或外部驱动行为。
- [未知-需隔离运行]：需要独立副本/独立角色/故障注入或真实 FluffOS 行为才能判定；本次没有执行。
- [风险推断]：根据已证实代码顺序推导出的守恒、重复、崩溃或迁移风险，不等于已观察到事故。

离线扫描在 TANGMEN 下遍历 .c 文件，并排除 backup、data、log、fluffos64 路径；统计可能包含注释、重复入口和分支，不替代运行时覆盖：

| 搜索项 | 命中行数 |
|---|---:|
| new( | 646 |
| clone_object( | 2 |
| destruct( | 831 |
| ->move( | 1,039 |
| set_amount( | 460 |
| pay_player( | 6 |
| player_pay( | 19 |
| add("balance" | 19 |
| add("yuanbao" | 23 |
| add("yuanbao_2" | 13 |
| vendor_goods | 111 |
| F_DEALER | 97 |
| F_VENDOR | 27 |

[已证实-静态] ITEM_DIR 是 /data/item/，标准货币模板是 /clone/money/{cash,gold,silver,coin}，相应常量定义在 TANGMEN/include/globals.h:8-18,82-111。[部分证据] 扫描统计覆盖主要源码，但不能证明没有由 call_other、efun、驱动或外部脚本触发的额外生成/转移。

## 1. 结论摘要

1. [已证实-静态] 旧系统没有持久化、不可变的物品实例 UUID。模板路径、克隆实例路径、命令 id、别名和显示名在不同域中混用：item.c:20-29、name.c:31-77,90-127、itemmake.c:63-71。
2. [已证实-静态] 堆叠拆分普遍使用 new(base_name(obj))，再 set_amount；原对象的自定义 dbase 不会自动复制。get.c:81-100、drop.c:36-50、give.c:82-102、dealer.c:288-300、purchase.c:309-335。
3. [风险推断] 耐久、强化、魔法、owner/combat、no_drop 等状态附着在实例时，旧拆分会产生“数量守恒但实例状态丢失/变成模板默认值”的风险。
4. [已证实-静态] move() 先检查容量，再扣旧环境/加新环境负重并 move_object；未提供统一事务、revision、日志或补偿。move.c:66-225。
5. [已证实-静态] 货币支付、商店购买、玩家交易、拍卖和寄售有“先扣后发”和“先发后扣”两种顺序；失败分支没有统一回滚。finance.c:36-79、dealer.c:348-409、paimai.c:172-223、saled.c:362-450。
6. [已证实-静态] 普通现金/金/银/铜、银行 balance、yuanbao、yuanbao_2、zjvip 统计是不同字段/资产域，旧接口不能把它们折算成单一余额。moneyd.c:53-186、banker.c:6-18,96-251、myshop.c:104-141、myshop2.c:102-140、payd.c:286-356。
7. [已证实-静态] 拍卖的 auction mapping 只在内存中保存对象指针，卖主物品仍留在背包；结算时付款成功但物品移动失败仍可能给卖主 balance。paimai.c:4-17,103-166,172-223,319-511。
8. [已证实-静态] 寄售市场把完整 dbase 序列化到 saled daemon，但 key 使用卖主显示名和时间；先收寄售费、再 destruct 原物品，失败路径没有退款。saled.c:39-171。
9. [已证实-静态] 任务、节日、签到、宝箱和副本奖励多数直接 add 字段或 new/move 对象，缺少 reward_tx/claimed/idempotency 记录；questd.c:203-216,218-327,623-758,904-906、giftd.c:111-166、getreward.c:23-85、fuben/jinbing/npc/gaoshou.c:75-89。
10. [已证实-静态] payd.c 读取 result_code 仅用于日志；充值分支在行 297-330 直接增加 all_pay/yuanbao，没有看到对 result_code == "0" 的发放门槛。payd.c:260-299,326-357。[风险推断] 失败回调或重放可能造成错误发放，需隔离验证并在重写中由幂等支付账本封闭。
11. [未知-需隔离运行] 以上风险在实际 FluffOS 的异常时序、对象析构回调、网络重连和驱动重启下的精确表现尚未测定。本报告不宣称重写已经整合或全项目完成。

## 2. 物品身份、模板、显示与持久化对象

### 2.1 四种当前身份

| 概念 | 旧实现 | 可否作为新系统资产主键 |
|---|---|---|
| 模板 | base_name() 返回源码路径，例如 /clone/vip/dan_str | 否；应成为 template_id |
| 克隆实例 | file_name()，通常带 # 克隆后缀 | 否；进程生命周期内可用，重启后不稳定 |
| 命令 id/别名 | query("id")、F_NAME 的 my_id、real_id() 生成 id 2 | 否；只用于匹配/展示 |
| 显示名 | query("name")、name()、short() | 否；可变、可重名、可被 mask |

[已证实-静态] item.c:20-29 的 set_name 缓存 name/id，short() 使用 real_id()。name.c:31-50 把首个 id 写入 dbase 并把数组保存为别名；name.c:52-77 根据同环境中相同 query("id") 的对象位置临时产生 id 2、id 3；name.c:90-127 的 name/short/long 是展示接口。它们都没有生成稳定 UUID。

[已证实-静态] itemmake.c:63-71 从 base_name(this_object()) 的 /data/item/<owner>-<suffix> 路径解析 item_owner()；globals.h:16 把 /data/item/ 定义为 ITEM_DIR。[风险推断] 这是旧工程的路径编码语义，不是独立不可变 item_id；迁移时只能记为 legacy_owner_path，不能把解析出的 owner 当新实例主键。

[已证实-静态] unique.c:6-16 只统计 children(base_name(this_object())) 的克隆数，判断是否有多个副本；create_replica() 在 unique.c:19-30 读取 replica_ob、new 后 destruct 当前对象。[风险推断] unique/no-clone 语义与持久化唯一性不同，不能替代 instance_id 或数据库唯一约束。

### 2.2 itemmake 保存字段

[已证实-静态] itemmake.c:418-435 的 save_dbase_data() 只保存 combat、owner、magic、consistence，以及对象不在环境/环境为玩家时的 user 字符串；itemmake.c:439-459 在 receive_dbase_data() 中恢复这些字段。itemmake.c:462-484 通过 DBASE_D 委托 restore/save。[风险推断] 自定义 dbase 中除上述字段以外的强化、附魔、临时关联或扩展字段，不能假设会被保存。

itemmake.c:585-599 将 equipped 转成 autoload 参数 kept、worn、wielded；autoload.c:7-26 保存 base_name + 参数。新迁移必须保留原始 dbase blob、旧 file_name、旧 query("id")、旧 autoload 参数和源时间，而不是只按模板重建。

### 2.3 对象保存和角色登录

[已证实-静态] obsave.c:3-15 对象通过 DBASE_D->set_data(save_dbase_data()) 保存；dbased.c:139、154-205 以 base_name(object) 作为 save_dbase key，并在 daemon 自身 F_SAVE 数据中维护 mapping。它不是以克隆 file_name 或实例 UUID 保存。

[已证实-静态] user.c:112-121 的 query_save_file() 为 /data/user/<id 首字符>/<id>；user.c:135-158 在 save() 时先 save_autoload，再保存角色 dbase；user.c:161-196 restore() 后重新设置 id。logind.c:164-180、207-226 通过 login object 和 user object restore；user.c:263-279 的 setup() 在父 setup 后执行 restore_autoload()。

[已证实-静态] autoload.c:28-85 从 path:param 加载模板、new(file)、move 到角色并调用 autoload(param)。失败只写提示和 log_file；对 /data/ 路径有“掉落”提示，但没有 instance UUID、版本、幂等记录或 durable transaction。[风险推断] 在创建/移动/save 前后崩溃时，可能产生丢失、重复、旧字段覆盖或重复恢复。


## 3. 生成、移动、销毁、掉落、拾取

### 3.1 普通生成和移动

[已证实-静态] npc.c:13-29 的 carry_object() 执行 new(file)、move(this_object())，返回值未检查；add_money() 生成货币堆并 set_amount。questd.c:123-216 的 special_bonus() 从固定路径 new 物品后 ob->move(who, 1)，不检查移动结果。storyd.c:188-235 也通过 new(gift)、move(env) 发放。

[已证实-静态] move.c:11-29 在对象/环境中维护 weight、encumb、max_encumb；move.c:50-60 的 set_weight() 会即时调整环境负重。move.c:66-112 先检查目的环境容量；move.c:114-190 再清理旧关系、扣旧环境负重、加目标负重；move.c:190-225 调用 move_object 并发送观察消息。没有 transaction_id、旧位置快照、目标 revision 或失败补偿。[风险推断] 任何调用者忽略 move() 返回值、或析构/回调在中途抛错，都可能形成对象悬空、负重不一致或经济对象已扣未发。

[已证实-静态] move.c:228-307 的 remove() 在对象销毁时：装备先尝试 unequip，若 is_ob_saved() 则 save，然后从环境扣 weight 并清理 handing。这个保存发生在销毁回调，不是与资产账本同一事务。

### 3.2 堆叠数量、合并和拆分

[已证实-静态] combined.c:20-41 用 amount 管理数量，set_amount(v <= 0) 直接 destruct；同时按 base_weight 设置重量、按 base_value 设置 value。combined.c:65-94 移到新环境后按 base_name 找同模板对象、累加数量并 destruct 被合并对象；combined2.c:20-119 基本相同。combined.c:112-120 只把数量写入 autoload 参数。

[已证实-静态] get.c:81-100 部分拾取先减少原堆，再 new(base_name(obj)) 创建 obj2；do_get 失败只把新对象移回环境，没有把原对象的全部自定义状态复制回去。drop.c:36-50、give.c:82-102 使用相同模式；give 失败时恢复原 amount，但 obj2 仍是模板新实例。dealer.c:288-300、purchase.c:309-335 也以 base_name + set_amount 拆分。

[风险推断] 对 itemmake 或任何带 owner、magic、combat、consistence、镶嵌、附魔、绑定、过期时间、自定义 user 的堆叠对象，数量可以守恒而实例状态不守恒。新系统必须显式定义 split_state_policy：同一实例拆成两个 stack record 时复制可复制字段、按业务规则分摊不可复制字段，不能只 new(template_id)。

### 3.3 玩家/NPC 差异和销毁

[已证实-静态] give.c:142-235 对 no_drop/no_give、目标容量和装备状态做检查。目标是 NPC 时会调用 override/accept_object 或 accept_object；give.c:217-226 允许接收函数先 destruct 对象，价值物品还可能直接 destruct。目标是玩家时最终走 obj->move(who)，没有跨角色事务。

[已证实-静态] corpse.c:150-248 把 victim 的 owner_id、killed_by、defeated_by 等字段写入尸体；对非 player 模板的 victim 遍历 inventory，把 worn 物品尝试 wear 到尸体，其他物品尝试 move 到尸体；move 失败没有统一处理。corpse.c:117-128 的 decay() 设置 owner_id=unknow 后 destruct。chard.c:66-89 负责 new(CORPSE_OB) 并调用 make_corpse。

[已证实-静态] combatd.c:1466-1504 的玩家死亡路径只把 id == "shaolin wuji" 的对象移出，随后把玩家移到固定房间并恢复；通用物品不会按一个统一掉落/死亡库存策略处理。user.c:937-950 调用父类 die() 后 save()。[未知-需隔离运行] 各种 NPC/子类重写 die()/unconcious() 的最终物品行为需按模板分类测试。

## 4. 背包、仓库、装备、耐久与重量

### 4.1 背包和容量

[已证实-静态] move.c:16-29 的环境 encumb 是递归累加；move.c:95-112 以目标 encumbrance + object weight 与 max_encumbrance 比较。give.c:162-168、purchase.c:286-302、dealer.c:238-242 还按 MAX_ITEM_CARRIED 计数。不同入口的“对象数量”与“重量”规则并不统一。[风险推断] 迁移时仅重算一个背包重量不足以复现旧行为，应同时保留对象边界、stack 数量和装备槽。

[已证实-静态] dealer.c:428-437 的 reset() 会销毁超过 100 个库存对象或 query_weight() 达到 1,000,000 的对象；这是 NPC/商店库存清理，不是玩家仓库。

[部分证据] 本次源码盘点没有发现一个独立、稳定、可查询的通用仓库实体；对象持久化主要依赖角色 autoload、itemmake DBASE_D、角色 save 和 saled daemon。银行保存的是 balance 货币字段而不是任意物品仓库。

### 4.2 装备关系

[已证实-静态] equip.c:41-85 的 wear() 检查 owner、consistence、armor_prop、armor_type，将对象放进角色 temp/armor/<type> 并写 equipped="worn"；equip.c:87-177 的 wield() 检查 consistence、no_wield、weapon_prop、skill_type、双手/副手，写 temp/weapon 或 temp/secondary_weapon 并设 equipped="wielded"。equip.c:179-224 的 unequip() 删除临时槽、回退属性并删除 equipped 字段。

[风险推断] 装备槽是角色进程临时 mapping，不是独立持久化关系；autoload 恢复时必须按 slot intent 重新 wear/wield，并记录失败原因、补偿位置和重试幂等键。新系统应把 equipment_slot 作为带 revision 的关系记录，不能只靠对象 dbase 的 equipped 字符串。

### 4.3 耐久与修理

[已证实-静态] itemd.c:975-995 的 reduce_consistence() 依据 stable 随机减 consistence，归零后 unequip；itemd.c:998-1092 依据 material 初始化 stable，paper/wood/stone 等材料设置 no_repair，非 itemmake 的 stable 再减半。repairv.c:21-50 先调用 MONEY_D->player_pay(me,cost)，再把 consistence 写为 100。

[风险推断] repairv.c 没有支付事务、expected revision 或失败恢复；如果后续 set/保存失败，钱可能已扣而耐久未恢复。新修理接口要把 wallet debit、item revision check、durability update、audit event 放在同一个幂等 transaction。

## 5. 普通货币、银行和转换

### 5.1 面额和资产域

[已证实-静态] 货币模板的 base_value 为：cash=100000（cash.c:5-20）、gold=10000（gold.c:5-19）、silver=100（silver.c:5-19）、coin=1（coin.c:5-19）。moneyd.c:53-87 的 pay_player() 以这四种对象创建货币堆；moneyd.c:90-166 的 player_pay() 读取身上四类对象、重算剩余面额。

[已证实-静态] moneyd.c:168-186 的 player_carry() 将 balance 与身上货币换算成 gold 单位，但只对 cash 以每个 10 gold 计算。finance.c:9-34 的 can_afford() 只统计 gold/silver/coin，不统计 cash；finance.c:36-79 的 pay_money() 先逐级扣 gold/silver/coin，最后不足时 error，且无成功返回和回滚。

[已证实-静态] banker.c:6-18 将 balance 解释为铜钱；banker.c:96-168 存款先 add("balance", value) 再减少身上货币；banker.c:170-251 取款先 new/set_amount/move 货币对象，成功后 add("balance",-v)。bank.c:11-53 负责换币，先从原对象扣 amount，再创建/增加目标对象。bank.c:57-59 的 do_deposit() 为空，实际存取主要在 feature/banker.c 及银行 NPC 路由中。

[风险推断] 由于 finance、moneyd、banker、paimai 自己各有一套可用资产集合，重写必须禁止把 cash、普通面额、balance、yuanbao、yuanbao_2 隐式相加。资产类型必须显式标记，余额转换只能走带精度和审计的兑换规则。

### 5.2 稳定的经济不变量

新系统至少要持续验证：

1. 钱包守恒：每笔 debit 必须有一个同 transaction_id 的 credit、sink 或明确手续费；每个 currency_type 分开核算。
2. 物品守恒：create、split、merge、move、destroy、tombstone 的数量与状态都可追溯；split 不能丢失实例字段。
3. 单一位置：一个 instance_id/stack_id 同一时刻只能在一个 location；装备槽、背包、房间、NPC、escrow、listing、destroyed 互斥。
4. 堆叠守恒：sum(quantity) 与 stack state hash 可按模板和绑定域核对；不同绑定/强化状态不能无条件合并。
5. 负重守恒：环境负重由可验证的 item weight 汇总重算，增量更新失败可由 full rebuild 修复。
6. 交易原子性：付款、物品锁定、目标容量、所有权转移和 commit audit 必须全部成功，否则全部 rollback/retry。
7. 装备一致性：装备槽引用的 instance 必须在角色 inventory/装备位置，属性加成只能由当前 revision 的装备计算。
8. 奖励幂等：reward_tx 唯一键重复提交不重复发钱/物品；claimed 标记和 ledger entry 同事务提交。
9. 重启可恢复：任何 pending/reserved 状态均有持久化 journal、超时补偿和 replay guard，不依赖 call_out 或内存 object pointer。
10. AI/真人同规则：所有调用方通过同一 domain service 和授权上下文，AI 不走绕过容量、价格、交易或奖励账本的特殊路径。


## 6. 商店、VIP 商店和库存

### 6.1 普通 dealer/vendor

[已证实-静态] dealer.c:95-196 读取 vendor_goods；它可以是对象路径数组，也可以是 path 到 price 的 mapping。list 时 call_other(path,"???")、读取模板默认字段、计算 base_unit/value/yuanbao，并显示价格；库存也可由 NPC 身上对象提供。[部分证据] 扫描得到 111 个 vendor_goods、97 个 F_DEALER 和 27 个 F_VENDOR 命中，实际 NPC 分布在多个 d/*/npc、shop 和 city 目录，本文按共享实现归类而不逐个罗列。

[已证实-静态] dealer.c:199-302 识别 NPC 身上对象或 new(vendor_good) 临时对象；堆叠对象用 new(base_name(old_ob)) 拆分。dealer.c:348-377 的 yuanbao 分支先把对象 move 给玩家，再 add("yuanbao",-amount*yuanbao)；dealer.c:378-409 的普通货币分支先 MONEY_D->player_pay，再 move 对象。临时对象通过 call_out("destruct_it",0,ob) 清理，dealer.c:416-421 仅在无 environment 时 destruct。

[风险推断] Premium 分支和普通货币分支的扣款/发物顺序相反；任一 move、容量、析构或 call_out 异常都可能造成一方已完成另一方未完成。dealer.c:428-437 reset() 还可能清理超过数量/重量的库存对象，使“列表可见库存”和“可交付库存”不一致。

### 6.2 VIP/元宝商店

[已证实-静态] myshop.c:3-39 扫描 /clone/vip/，myshop.c:82-141 先验证、扣 yuanbao 或普通货币，再 new(file)、set_amount、move(me)。myshop2.c:3-33 使用 /clone/vip/vip2/ 并在 :102-140 扣 yuanbao_2；myshop3.c:3-33 使用 /clone/vip/specialprice/ 并在 :102-140 扣 yuanbao。三者没有库存 reservation、产物 move 失败补偿或 idempotency key。

[风险推断] 这些商店实际上是模板目录商店，不是持久库存；若重写要兼容一次性物品、堆叠上限、普通货币价格、元宝价格和 no_shop，需把 catalog、stock policy、wallet debit、delivery transaction 分开。

## 7. 玩家给予、玩家购买、拍卖与寄售

### 7.1 give 与 purchase

[已证实-静态] give.c:68-103 对部分堆叠先减少原数量，再 new(base_name)；do_give 失败恢复数量。give.c:142-235 检查 no_drop/no_give、容量、装备，NPC 路由 accept_object，玩家最终 move。这个局部恢复只覆盖数量，不覆盖新对象的 dbase 状态和并发变化。

[已证实-静态] purchase.c:84-177 把 pending/purchase 和 pending/purchase_info 写在双方 temp dbase，记录对方 query("id")、item base_name、amount、money、count。purchase.c:194-223 的 do_right 先删除 pending；purchase.c:228-338 再检查库存/金钱，先将钱移给买方，随后把物品移给卖方或按 base_name 拆堆。[风险推断] pending 不是 durable escrow；任意一侧离线、重启、容量变化、move 失败都会留下不完整结算，而且 item identity 只有 base_name/角色 id 粒度。

### 7.2 内存拍卖

[已证实-静态] paimai.c:4-17 定义 auction mapping：值包含 object、price、竞买人、卖主、描述、auction_id、owner_id、显示名和 long。paimai.c:59-170 由 call_out 驱动状态机，依赖对象指针和在线玩家；重启后 mapping 不在 save_object 中。[未知-需隔离运行] 重启时 call_out 如何清理尚需隔离服验证，但静态上无法恢复 auction mapping。

[已证实-静态] paimai.c:319-415 上架对象仍在卖主 inventory，auctioning/discredit 等状态写角色 dbase/temp；没有把物品移到 escrow 或设置不可转移锁。卖主可能继续 give/drop/修改/出售同一对象。[风险推断] 这是双重引用和卖家可变库存风险。

[已证实-静态] paimai.c:172-223 结算时 buyer 先 player_pay(price*110%)；之后 ob->move(buyer)。move 失败时可能把物品 move 到 buyer 环境，或直接 destruct(ob)，但仍在 :220-222 给 seller add("balance",price) 并 auction_cancel。paimai.c:614-672 的 player_pay 还可能 destruct 买家身上货币对象并从 balance 补差；没有两阶段 commit、seller credit journal 或补偿。

[已证实-静态] paimai.c:417-511 出价只更新 auction mapping、buyer object 和角色状态，不锁定/托管出价资金；paimai.c:595-611 的 player_bank 将 balance 与 gold/silver/coin 相加，未包含 cash。[风险推断] 出价者可在结束前花掉资金，结算金额变化会依赖当前状态而不是出价时 escrow。

### 7.3 持久化寄售市场

[已证实-静态] saled.c:6-37 继承 F_SAVE/F_DBASE，保存于 /data/saled，并每 10 秒 heart beat。saled.c:39-75 过滤 equipped/no_drop/no_give/money；key 从卖主 query("name") 和 time() 组成。saled.c:128-158 保存 file_name、name、id aliases、amount、seller id、type、value、money、save_variable(query_entire_dbase())，先扣 10000 铜钱寄售费，再 destruct 原对象。

[风险推断] saled.c:160-170 在 destruct 仍成功判断失败时删除 listing，却没有退寄售费；同名改名、重名和显示名变化也会影响 key 路由。原始 dbase blob 是迁移价值，但不是新系统的 item identity。

[已证实-静态] saled.c:174-220 取回时删除 listing、new/restore dbase，再 ob->move(me)，不检查 move 结果；saled.c:265-310 到期只在卖主在线时返还，离线 listing 保留。saled.c:362-450 购买先扣买方资产、重建/移动对象、删除 listing，再给在线或临时 login 的卖主结算；yuanbao 税费按整数截断，低价可能卖主收到 0。创建/移动失败没有统一 rollback。

## 8. 任务、战斗、活动和充值奖励

### 8.1 任务奖励

[已证实-静态] questd.c:123-216 的 special_bonus() 从固定对象路径 new 并 move 给玩家；没有 move 成功后才写 reward ledger 的步骤。questd.c:218-316 的 bonus() 计算各类奖励，但在 :275-299 把经验和潜能固定为 1555（env/no_exp 时经验为 0），并直接 add yuanbao=100、yuanbao_2=300。questd.c:318-327 的 delay_bonus() 通过角色 call_out 延迟调用 bonus。

[已证实-静态] questd.c:623-758 处理信件、回执、尸体/头颅，多条路径先 destruct(ob)，questd.c:904-906 再调用 bonus；clone/questob/letter.c:173-229、231-260 也通过 call_out 和 obsolete 标记销毁任务信件。[风险推断] reward 账本、claimed、quest completion revision 不存在时，重连/重复回调可能重复或丢失奖励。

### 8.2 节日、签到和故事

[已证实-静态] giftd.c:111-137 以 holiday/name/day 标志防止每日礼物重复，但先 new/move 对象后写标志且不检查 move；giftd.c:147-166 的春节在线奖励直接 add("yuanbao",200) 并仅用进程 flag 防止当天重复。[风险推断] daemon 重启、同一奖励跨进程或 move 失败会破坏去重。

[已证实-静态] getreward.c:23-39 在线奖励直接增加 combat_exp、potential、balance 并把 online_time 清零；getreward.c:40-85 签到先写 last_day_sign/day_sign_times、增加 potential/combat_exp，再按随机结果 new/move 物品。storyd.c:24-45 的 story 状态/history 持久化，但 storyd.c:62-84、96-180 的流程靠 call_out；storyd.c:188-235 的 gift 发放不检查 move。

[已证实-静态] familyd.c:179-205 的家族领袖奖励先写当天领取时间、增加 balance/potential，再 new/move dan；familyd.c:208-240 的论剑领袖奖励用内存 mapping 去重，new/move 物品后 save。reward grant 与物品交付没有同一事务。

### 8.3 战斗和副本

[已证实-静态] combatd.c:1535-1608 的 winner_reward 主要更新击倒计数、每日统计和日志；combatd.c:1610-1770 的 killer_reward 增加 combat_exp/shen、记录击杀，并在 :1658-1663 随机 new /clone/box/chuji_box、move 到环境，没有统一奖励账本。

[已证实-静态] 副本 NPC 的 die() 直接 add yuanbao_2：fuben/jinbing/npc/gaoshou.c:75-89、shouling.c:76-94、fuben/poyuan/npc/duizhang.c:62-80、tongling.c:63-80、fuben/wuguan/npc/wuguan_jiaotou.c:50-68。fuben/wuguan/obj/baoxiang.c:63-75 直接 add yuanbao_2 并设置 open_1，即使随机未给奖励也会关闭宝箱。多个副本 NPC 还 new(item)->move(killer)。[风险推断] die() 重入、脚本重复调用或宝箱重置时没有 reward_tx/claim guard。

### 8.4 充值和管理员发放

[已证实-静态] payd.c:260-285 读取 order_id、pay_type、amount，并调用 VIP_D->add_order；payd.c:286-356 对在线/离线用户直接 add zjvip/all_pay、yuanbao，并给师父 add zjvip/dizi_pay。result_code 仅在 payd.c:356 的日志文本中使用，静态上没有围绕成功码的分支。[风险推断] 必须在迁移/重写前冻结并审计历史订单，新的支付接口要以 order_id + provider event id 唯一键先落账、再发放。

[已证实-静态] vipd.c:16-45 将 vips、qiandao、vdata、paym、daoshi 保存到 /data/vipd；vipd.c:47-60 的 add_order() 仅追加字符串并 save；vipd.c:209-230 的 save_vdata/restore_vdata 以角色 id 暂存 yuanbao、vipgift、all_pay、tap_pinglun。[部分证据] vdata 是补登录/离线路径的辅助映射，不是逐笔 ledger。

[已证实-静态] cmds/adm/paym.c:19-110 手工增加 zjvip/all_pay、yuanbao 和师父 dizi_pay，然后写日志并 VIP_D->add_paym。按时间戳写入 paym 不能替代唯一操作键和金额/操作者审计。

## 9. 迁移与重写的域契约建议

### 9.1 稳定数据模型

建议把以下字段作为新域的最小持久化契约：

| 字段 | 语义 | 迁移来源/规则 |
|---|---|---|
| template_id | 规范化源模板路径 | legacy_base_name；不作为实例主键 |
| instance_id | 永久不可变物品 UUID/单调 ID | 新生成；legacy file_name 仅索引 |
| stack_id | 当前堆实例 ID | 每个可独立转移的堆一个；split 产生新 stack 记录 |
| quantity | 数量 | combined query("amount")；校验数量守恒 |
| state_blob | 可变实例状态 | 原始 dbase 全量保留，同时映射 combat/owner/magic/consistence/user |
| location | inventory/equipment/room/NPC/escrow/listing/destroyed | 从 environment + equipped + listing 还原，未知则 quarantine |
| character_id | 稳定角色 ID | 新 ID；legacy query("id") 为 alias，显示名不作主键 |
| display_name / aliases | 展示和命令匹配 | name、parse_command_id_list；不参与所有权判断 |
| revision | 角色、stack、wallet、listing 的版本 | 每次成功 mutation +1 |
| transaction_id | 跨域操作唯一键 | 支付、交易、奖励、拍卖、寄售、维修必填 |
| legacy_* | 原始证据 | legacy_base_name、legacy_file_name、legacy_id、source timestamp、raw dbase blob |

必须保留的旧资产字段包括 balance（铜钱）、身上四种货币对象、yuanbao、yuanbao_2、zjvip/all_pay、zjvip/yuanbao_used、zjvip/dizi_pay、zjvip/vipgift、autoload 数组、itemmake dbase、saled data mapping。不得以“未知垃圾”删除。

### 9.2 交易边界

建议只允许以下可审计接口，命令、AI gateway、NPC、任务和管理员工具都调用同一层：

- item.create(template_id, state_blob, owner/location, transaction_id)
- item.split(stack_id, quantity, expected_revision, transaction_id)，复制/分配明确 state policy
- item.merge(stack_ids, state_compatibility_key, expected_revisions, transaction_id)
- item.reserve(instance/stack, purpose, transaction_id)
- item.move(instance/stack, from_revision, destination, transaction_id)
- item.equip(instance, slot, expected_revision, transaction_id)
- wallet.debit/credit(character_id, currency_type, amount, expected_revision, transaction_id)
- trade.prepare/accept/commit/cancel，双方物品和资产在 commit 前处于 escrow
- reward.grant(recipient, entries, reward_tx)，重复 reward_tx 返回原 commit 结果
- listing.create/release/buy/expire，listing 本身持有 escrow，不引用在线 object pointer

所有接口必须：
1. 先验证权限、所有权、容量、revision 和资产类型。
2. 写 durable intent/journal。
3. 锁定或 reservation。
4. 同事务提交资产、物品 location、revision、audit。
5. 失败时恢复 intent 状态并可重试，不依靠 call_out。
6. 由启动恢复器扫描 pending/reserved/committing，按幂等规则完成或补偿。

### 9.3 迁移顺序

1. 只读扫描每个角色 save、autoload、DBASE_D、saled 和物品模板，生成 source hash 与 raw blob。
2. 为每个 legacy file_name/owner path 创建 instance_id/stack_id 映射；同一模板不同 state 不合并。
3. 解析环境、equipped、quantity、owner、consistence、money_id，无法确定位置的放入 quarantine ledger，不删除。
4. 分离四种普通面额、bank balance、yuanbao、yuanbao_2 和 zjvip 统计；以铜钱为单位的 balance 只进入 ordinary bank currency。
5. 把 saled 中每个 data/* listing 导入 listing escrow；保留原 key、seller alias、file、dbase blob、创建时间和税率。
6. 拍卖 auction mapping 没有 durable source；在切换窗口冻结上架/出价，人工核对在线对象和日志，逐项取消或托管，不能把进程中的 object pointer 直接当迁移数据。
7. 先 shadow-read/双写审计，不改变发奖/支付结果；对数量、状态 hash、资产余额、listing 和装备关系做差异报告。
8. 通过全量回放、重启、失败注入和人工抽样后，再切换命令和 AI 到同一 domain service；保留 legacy read-only fallback，直到对账完成。

### 9.4 兼容规则

- legacy_base_name 是模板映射输入；模板删除/改名要有 versioned alias。
- legacy_file_name 中的 # 后缀仅作来源证据，不能作为可重放 ID。
- autoload 的 base_name:param 需要 versioned decoder；无法恢复装备时保留物品在背包并写 migration event。
- itemmake raw dbase 必须可回读；如果字段未被新系统理解，保存在 opaque state_blob。
- 老角色 query("id") 是登录 alias；character_id 改变时必须保持旧 id 映射、交易历史和支付历史。
- 显示名修改不改变 character_id、seller_id、owner_id 或 listing key。
- 任何 unknown/duplicate/negative quantity/negative balance 进入隔离队列，不静默修正或删除。


## 10. 隔离验收矩阵

所有项标记 [未知-需隔离运行]，须在 TANGMEN 的副本和合成角色上执行；不连接正式服，不使用真实 token/password/存档值。

| 场景 | 故障点/操作 | 必须观察的结果 |
|---|---|---|
| 模板生成 | new 成功、move 失败、目标超重 | 无幽灵实例；数量、位置、重量和账本不变或有可回放 intent |
| 堆叠拆分 | 带 consistence/owner/magic/enhance 的 amount=10 拆 3 | 7+3 数量守恒；state policy 明确，不能回到模板默认 |
| 堆叠合并 | 同模板不同绑定/强化/耐久 | 不兼容不合并；兼容合并后 state hash 可解释 |
| 自动加载 | 重启/重复 restore_autoload、缺失模板、旧 param | 不重复、不丢失；失败物品进入 quarantine/背包补偿并有事件 |
| 负重 | 同时移动/边界容量/移动异常 | 环境负重可重算；from/to 位置单一；不出现负数 |
| 装备 | wear/wield 双手/副手/耐久归零/重启 | 槽引用和属性一致；失败恢复到背包；不重复加属性 |
| 修理 | 扣款后模拟 save/更新失败 | 钱和 durability 一起回滚或进入可恢复 pending |
| 面额付款 | cash/gold/silver/coin 混用、找零、单个堆不存在 | 每类 currency 独立守恒；finance 不再漏算 cash |
| 银行存取 | deposit/withdraw/convert 失败、重启 | balance 与物品总额一致；没有先扣后丢 |
| 普通商店 | NPC stock、模板商品、普通货币；发物 move 失败 | 价格、库存、交付统一 commit；失败退款 |
| 元宝商店 | yuanbao/yuanbao_2、一次性物品、超重 | 资产域不串；扣款与交付同 transaction |
| give | 玩家满背包、NPC accept_object destruct、部分堆 | 玩家/NPC 语义可审计；失败不丢数量和状态 |
| purchase | 接受后双方断线/重启/容量变化 | pending durable；只有一次 commit；双方无单边扣款 |
| 拍卖 | 上架后卖主 give/drop；出价后花钱；结束时 move 失败 | 物品先 escrow；出价锁定资金；失败不发卖主钱 |
| 寄售 | fee 扣后 destruct 失败、卖主离线过期、低价税费 | fee/listing/物品状态可补偿；过期离线可处理；税费精确 |
| 任务奖励 | accept/reward 回调重复、call_out 重放、物品 move 失败 | reward_tx 幂等；claimed 与 ledger 同步；补发可重试 |
| 节日/签到 | daemon 重启、标记先写、随机物品 move 失败 | 每日 claim 不重复；发放失败不吞标记 |
| 战斗/副本 | die 重入、宝箱重复 open、NPC 奖励 move 失败 | killer/reward event 去重；宝箱状态与奖励一致 |
| 充值 webhook | result_code 失败、相同 order 重放、离线账户 | 失败不发；重放不重复；provider event 和金额可审计 |
| 存档迁移 | raw dbase/负数/未知字段/同名改名 | 不删除未知数据；位置/资产差异可人工对账 |
| AI/真人同规则 | 同一交易由命令、AI gateway、NPC 触发 | 相同 domain validation、价格、容量、日志和幂等结果 |

## 11. 关键文件与调用链索引

| source | 作用 | 关键行 |
|---|---|---:|
| inherit/item/item.c | item name/short 基础 | 20-29 |
| feature/name.c | aliases、real_id、显示名 | 31-77,90-127 |
| feature/itemmake.c | itemmake owner、保存字段、autoload | 63-83,418-484,585-612 |
| inherit/item/combined.c、combined2.c | amount、合并、autoload | 20-119 |
| feature/move.c | weight、encumb、move、destruct save | 11-29,50-225,228-307 |
| feature/equip.c | wear/wield/unequip | 41-224 |
| adm/daemons/itemd.c | stable/consistence | 975-1092 |
| feature/dbase.c、obsave.c、save.c | dbase、对象/角色保存 | dbase 20-174；obsave 3-15；save 3-23 |
| feature/autoload.c | 角色物品恢复 | 7-95 |
| clone/user/user.c、adm/daemons/logind.c | save/restore/setup/login | user 112-196,263-279,937-950；logind 150-226 |
| adm/daemons/dbased.c | 按 base_name 保存对象 | 39-46,139-205 |
| adm/daemons/moneyd.c、feature/finance.c | 面额和支付 | moneyd 53-186；finance 9-79 |
| feature/banker.c、inherit/room/bank.c | bank balance、存取、兑换 | banker 6-251；bank 11-59 |
| clone/money/*.c | cash/gold/silver/coin | 各 create/base_value |
| feature/dealer.c | vendor goods、普通商店交易 | 95-196,199-437 |
| cmds/usr/myshop*.c | VIP/元宝商店 | myshop 82-141；myshop2 102-140；myshop3 102-140 |
| cmds/std/get.c、drop.c、give.c | 拾取/丢弃/给予 | get 63-101；drop 21-50；give 68-235 |
| cmds/std/purchase.c | 玩家间购买 | 84-177,194-338 |
| cmds/usr/paimai.c | 内存拍卖 | 4-17,59-238,319-511,595-672 |
| adm/daemons/saled.c | 持久化寄售 | 6-37,39-220,265-310,362-450 |
| clone/misc/corpse.c、adm/daemons/chard.c | 尸体和死亡物品 | corpse 117-248；chard 66-89 |
| adm/daemons/questd.c、clone/questob/letter.c | 任务奖励/任务物件 | questd 123-327,623-758,904-906；letter 173-260 |
| adm/daemons/giftd.c、storyd.c、cmds/usr/getreward.c | 节日/故事/签到 | giftd 111-166；storyd 188-235；getreward 23-85 |
| adm/daemons/combatd.c、fuben/* | 战斗/副本奖励 | combatd 1466-1504,1535-1770；fuben reward NPC |
| adm/daemons/payd.c、vipd.c、cmds/adm/paym.c | 充值/元宝持久化 | payd 260-357；vipd 16-45,209-230；paym 19-110 |

## 12. 当前完成边界

[已证实-静态] 已完成物品、装备、库存、交易、商店、银行、普通货币、元宝、任务/战斗/活动奖励的核心静态调用链与保存字段盘点，并给出 source:line、资产分域、经济不变量、迁移模型和隔离验收矩阵。

[未知-需隔离运行] 尚未启动 FluffOS，尚未连接真实服务器，尚未执行角色登录、真实交易、重启、故障注入、对象析构时序或存档回放；因此没有动态成功/失败输出，也不宣称兼容性已验证。

[已证实-静态] 主代理正在修改的 AI/MCP 和 aistated 路径没有被本报告修改；本次只新增报告和本地验证材料，不修改 TANGMEN 源码、配置或存档。

