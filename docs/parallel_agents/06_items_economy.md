# TANGMEN 物品与经济工作面：事实基线、统一契约与验收建议

- **采集/整理日期：** 2026-11-20（Asia/Shanghai）。
- **目标工作面：** 物品与经济（items/economy），供全面重写的主代理及并行工作面集成使用。
- **唯一写入目标：** .\docs\parallel_agents\06_items_economy.md。本报告未改源码、配置、真实角色存档、物品数据、构建产物或其他代理报告；未启动服务、登录角色或运行故障注入。
- **证据标签：** OBSERVED = 当前文件/元数据/进程/命令观察；DERIVED = 从所引静态源码顺序或结构推导，尚非运行验证；INFERRED = 建议契约或待测假设；UNKNOWN = 当前证据不足。
- **证据时效：** 本文融合 2026-11-20 的只读工作区基线与物品/经济源码定向检查。旧 LPC 文件内容是静态代码证据，不代表此刻运行态、所有物品脚本覆盖率或线上行为。

## 可交付给主代理的结论摘要

OBSERVED 物品与经济目前由多条旧 LPC 路径共同承担：物品堆叠/移动、容器/负重、玩家自定义装备、自动存取、随身货币、银行余额、NPC 买卖、玩家私下交易、玩家市场、拍卖、奖励与尸体掉落分别落在不同文件与状态字段中。未发现覆盖这些业务的单一物品实例标识、通用所有权/位置模型或跨资产原子事务/幂等账本。

OBSERVED 本机基线记录显示：TANGMEN 用户端配置为 3300 端口；本轮未发现 TANGMEN/FluffOS 项目进程或 3300 listener。TANGMEN\data\item 当时没有文件，data\user 有 6 个 .o 文件，data\dbased.o 存在（17,287 字节）；只看元数据，未读取这些存档内容。这里的“空 item 目录”不能证明玩家 autoload、市场 daemon 数据或运行中对象不存在。

DERIVED 旧代码的主要完整性风险边界在于：若把“减币/扣款、创建或拆分物品、移动物品、保存挂单、结算卖家”当作一个交易，现有若干路径却以多个调用分步执行，部分 move 结果未检查，也没有在所查路径中看到统一事务 ID、可重试幂等记录和持久化恢复协议。它们是静态代码审查结论，不代表已在游戏中复现丢失/复制或失败。

INFERRED 建议由物品/经济、角色/存档、动作/权限、战斗/成长、内容交互、AI/真人控制与可靠性工作面共同冻结一个版本化领域契约：模板与实例分离、稳定实例 ID、所有权与所在位置分离、栈数量与不可堆叠实例分别建模、账号分币种账本、幂等交易与审计事件、明确的事务终态和恢复语义。旧 LPC 路径/字段仅作迁移来源，不作为新系统稳定身份。

## 1. 本轮与交接基线：可确认的当前边界

### 文件、运行态、编码

| 标签 | 观察/边界 |
|---|---|
| OBSERVED | TANGMEN/config.hell 配置用户端端口 3300、mudlib ./、日志目录 /log。当次进程与 listener 检查没有发现 . 下的项目进程或 tangmen/FluffOS/MUD 进程，也没有 3300 listener；因此不能把静态逻辑描述成当前在线行为。 |
| OBSERVED | TANGMEN/data/item 文件数为 0；TANGMEN/data/user 有 6 个 .o 文件；TANGMEN/data/dbased.o 大小 17,287 字节。仅检查目录/文件元数据，未解码或复制角色数据。 |
| OBSERVED | 旧物品/经济源码（包括 itemd.c、moneyd.c、purchase.c、itemmake.c）可按 GB18030 严格解码，多数不能按 UTF-8 严格解码。 |
| OBSERVED | build/lpc/ 没有 itemd.c、moneyd.c、purchase.c、itemmake.c、combined.c 的同路径镜像；现有 aistated.c overlay 不能替代上述旧经济源码，也不能当作运行事实。 |
| OBSERVED | 本文开始写入前，目标报告不存在；docs/parallel_agents/ 已有 01_inventory_runtime.md。报告在此目录新建为唯一项目写入。 |
| UNKNOWN | 没有运行服务，因而本轮没有实际对象树、活动玩家、市场挂单、当前货币守恒或真实存档恢复结果。 .o 文件名/大小不揭示其字段或内容。 |

### 证据等级约束

- 代码中出现某动作，只能证明该文件当前包含相应路径；不证明其可编译、已加载、所有调用者均走同一规则或线上使用。
- 目录中对象文件数量不能推出具体资产余额、拥有者、物品数、数据完整性或可恢复性。
- 下文风险只作为 DERIVED 的代码路径风险与验证目标；需要隔离副本、合成 fixture、明确断言后才可升级为行为结论。
- 旧源文件有 GB18030 编码；对比 UTF-8 overlay 或新系统字段时应做逐字节与语义映射，而非直接按文本外观推定同源。

## 2. 旧物品与经济路径图

| 子域 | 旧代码证据与 OBSERVED 行为 | 集成边界 / 仍待核验 |
|---|---|---|
| 堆叠与合并 | TANGMEN/inherit/item/combined.c:20-41,65-91,112-119：amount 归零会 destruct；move 成功后按 base_name 在目的环境合并数量并销毁被合并对象；autoload 参数保存 amount。combined2.c 有对应实现。 | DERIVED base_name 同时参与模板/兼容身份与合并判断；不能直接当跨版本唯一实例 ID。合并路径需要验证最大数量、weight/value 更新、装备/货币栈差异和并发/重入。 |
| 部分数量转移 | cmds/std/get.c:90-98、drop.c:42-48、give.c:91-92、put.c:52-80：常见流程先减少源栈，再 clone 新栈并移动；部分分支失败时有回补或将新物移回原环境。 | DERIVED 这是代码级补偿，不等同于跨存档原子提交；要验证失败移动、回补失败、销毁/保存交错和重复请求。 |
| 容器、负重、拾取 | feature/move.c:16-62,66-102 维护对象 weight/encumbrance 并进行移动负重判断；cmds/std/put.c:99-137 检查容器/角色、槽位数量和移动；get.c:164-198 执行拾取与槽位/守护检查。sleepbag、giftbox、corpse 等路径有容器标识。 | UNKNOWN 未找到统一、稳定的容器实例 ID / 递归容量 / 嵌套深度合同。负重、槽位、禁入、装备状态与容器嵌套需要由领域权威规则统一，不应只在命令 handler 重复实现。 |
| 自定义装备、绑定、耐久 | feature/itemmake.c:64-71 从自定义装备 base_name 路径解析 item_owner；cmds/std/wear.c:25、wield.c:22 对自制装备按 owner 身份过滤。feature/equip.c:51-56,99-104,233-245 使用 consistence 检查装备/耐久；adm/daemons/itemd.c:975-1030 扣耐久并设缺省值。自定义保存字段在 itemmake.c:419-459。 | DERIVED owner 与可穿戴人群约束局限于特定自制装备；不能概括成全局物品绑定。UNKNOWN 没有统一 item_instance_id/绑定类型/耐久修复历史契约。 |
| 自动存取与存档 | feature/autoload.c:14-25,35-85 将 base_name 和 query_autoload() 参数存成列表并恢复；失败记录并跳过。clone/user/user.c:113-158,263-275 给出玩家存档路径、save 调用及 setup 后 restore_autoload。adm/daemons/dbased.c:41-45,133-139,154-205 显示 dbased 周期保存与以 base_name 为键的对象记录。 | DERIVED autoload 以代码路径+参数表达对象，不天然保存稳定实例身份、所有权转移历史或交易幂等性。恢复错误时跳过物品属于已见代码行为；不能保证无损恢复。周期保存间隔不等于每次交易原子落盘。 |
| 货币与银行 | adm/daemons/moneyd.c:98-164 的 player_pay 汇总 cash/gold/silver/coin 四种随身对象，计算换算后扣除并拆出找零。feature/banker.c:6-17 会把零/负 balance 写回 0；存款 96-165、取款 170-248 独立修改余额和货币对象。面值定义在 clone/money/*.c。 | DERIVED player_pay 所查路径未纳入 thousand-gold 物品、银行余额或 yuanbao；不能把 AI 快照能看到某字段等同于支付函数支持该币种。银行操作需测试溢出、上限、乘法精度、重复提交、掉线时存取两腿一致性。 |
| NPC / 玩家商店 | feature/dealer.c:199-416 与 cmds/std/purchase.c:194-338 包含购买/待确认交易路径；purchase 在确认时复核商品、数量、卖方货币、重量和槽位，再执行货币与物品移动。cmds/usr/myshop.c:110-141 先扣元宝或调用 player_pay，再创建并移动商品；部分 move 返回值未检查。 | DERIVED 多个业务入口各自形成交易流程；尚未看到共享事务/幂等协议。需要检查物品创建失败、库存满、移动失败以及余额/商品先后提交。 |
| 玩家市场 | adm/daemons/saled.c:39-170 建立挂单并涉及收费/保存；174-220 下架；265-310 过期；362-449 购买时扣买方款、恢复物品、删挂单数据并保存，再向在线/离线卖家结算。 | DERIVED 这些跨账户/对象/挂单状态的步骤未见统一事务日志、幂等键或重启恢复协议。挂单键据静态代码使用卖家显示名与秒级时间，可能冲突属于 INFERRED 待测风险，不能宣称已发生。 |
| 拍卖、奖励、尸体 | cmds/usr/paimai.c:172-225 拍卖回调在买方支付成功后移动物品；失败分支可能转环境或 destruct，随后仍走结算/取消逻辑。getreward.c:32-38 加奖励并清零在线时长。clone/misc/corpse.c:106,117,223-245 启动尸体衰减并将部分携带物移入尸体/环境。 | DERIVED 拍卖结果、奖励领取、死亡掉落分别改变资产；需要对重复回调、掉线、保存时序、尸体衰减/物品不可取等做专项验收。 |
| AI 状态投影 | adm/daemons/aistated.c:642-680 为遍历到的物品赋 sid=oN，最多输出 64 项；快照字段含 id/name/short/amount/equipped。683-733 统计几种随身货币并分开给 bank、yuanbao。 | DERIVED sid 是遍历序号而非稳定实例 ID；快照缺耐久、拥有者、绑定、容器层级、负重和事务状态。投影/显示不是权威物品 API。build/lpc/adm/daemons/aistated.c 仅是 overlay 之一，应按 overlay 构建/校验流程处理。 |
| AI 动作契约 | ai/action_contract.py:717-725 中 inventory 是只读契约，列出的专用动作无 get/drop/give/put/buy/sell/equip。ai/README.md:15,79-99 明确 accepted 不代表动作完成；遇到断线/不确定性应检查 snapshot/events，不盲目重发。 | OBSERVED 当前 Python 合同尚未暴露物品经济动作闭环；未来 AI 与真人应复用同一领域命令与结果，不让客户端通过自由文本绕过验证/审计。 |

## 3. 依赖边界与并行协作

以下是基于 docs/full-game-rewrite-plan.md:40-52 与当前源码路径的 DERIVED/INFERRED 协作图；它表示契约共享，不是串行交付顺序。

- 角色/世界/房间 -> 物品所在位置、持有人、容器和角色负重。
- 动作/权限 -> 统一 get/drop/give/put/use/equip/buy/sell 的授权与前置条件。
- 战斗/成长 -> 装备属性、耐久变化、掉落、奖励与消耗。
- 内容/交互 -> 物品模板、NPC 商店、任务奖励、尸体与容器内容。
- 存档/迁移 -> 稳定 ID、版本化字段、未识别旧对象保留/隔离策略。
- AI/真人控制 -> 共用命令 DTO、结果状态、权限与权威后置条件。
- 可靠性/运维 -> 跨领域事务、事件顺序/去重、日志、恢复、故障演练。
- 兼容审计 -> 旧 LPC 模板/脚本/命令/存档字段的逐项映射和覆盖状态。

建议的责任切分：

1. **物品与经济 owner** 负责领域 schema、数量/堆叠、币种、转移/商店/市场/拍卖规则、账本事件及规则测试；不单方面修改角色存档格式、gateway DTO 或全局迁移器。
2. **存档 owner** 负责持久包络、版本号、迁移日志、原始记录保留/导入映射；物品域定义业务语义与旧字段映射，不直接触碰真实玩家 .o。
3. **动作/权限 owner** 负责 actor/target、授权、前置与结果状态；物品域提供规则函数，不在 AI adapter 重复实现物品规则。
4. **可靠性 owner** 负责事务日志、幂等、重试/补偿、崩溃恢复和审计；经济域明示一笔交易的资产参与者、守恒关系、成功后置条件和可逆/不可逆边界。
5. **公共文件单 owner**：任何公共领域 DTO、save envelope、AI snapshot 或交易事件 schema 都指定唯一编辑者；其他工作面通过接口/fixture 协作，避免并行改同一契约。

## 4. 新系统契约草案（INFERRED，尚未实现）

### 4.1 物品定义与实例

建议将内容模板与玩家持有实例分开：

- **ItemTemplate**：稳定 template_id、模板版本、显示/分类、堆叠规则、基础重量/价值、装备槽/属性、耐久模型、容器能力、允许操作策略、旧 LPC 路径别名。
- **ItemInstance**：稳定 instance_id、template_id、数量、状态修订 revision、耐久/属性实例化数据、创建来源/创建事件引用、绑定策略与绑定主体、所在位置引用。
- **Stack**：只有满足同一模板、可堆叠、可合并状态完全相同等规则时才合并；拆分产生新 instance_id 并记录 parent/split transaction。钱币是否按栈建模或资产账户化由经济 owner 决定，但不可同时把一份价值重复计入物品栈与账户。
- **Container**：容器自身也是实例；子物品用 parent_container_id/slot 或显式 containment edge 表达，容器容量规则由服务端计算槽数、重量、允许类别与嵌套深度。
- 所有数量整数必须满足正数约束；金额使用币种最小单位整数，避免浮点。模板路径、名字、显示短句、sid=oN 都不是唯一实例键。

### 4.2 所有权、持有权与位置分离

至少区分：

- **owner/account owner**：对资产有权属/收益权的主体；
- **holder/possessor**：当前携带或控制者；
- **location**：角色背包、角色装备槽、房间、容器、商店库存、市场 escrow、邮件/待领箱、尸体、系统托管等；
- **binding**：unbound、account/character-bound、trade-locked 等带规则版本的策略，而非从模板路径/名称猜测；
- **custodian/escrow**：市场/拍卖托管期间，所有权是否转移与物品由谁保管分开表达。

任何 give/drop/put/get、装备、寄售、取消/过期、拍卖成交、尸体掉落都必须在一次权威命令结果中明确所有权、持有者、位置、装备状态与 revision 前后变化。约束“同一 instance 在同一时刻最多有一个有效位置”并在事务提交时检查。

### 4.3 经济账户、交易与审计

- **账户键**：account_id + currency_id，账户余额以最小单位的有符号或非负定点整数表示；选择非负约束/信用额度须由经济规则明确。
- **币种登记表**：稳定 currency_id、最小单位、换算/显示规则、可否携带、可否存银行、可支付的交易类型；cash/gold/silver/coin/thousand-gold/yuanbao/bank balance 不因“快照能显示”自动互相兼容。
- **交易请求**：transaction_id / idempotency_key、actor_id、action_type、目标 item/account、数量与币种、期望 revision、业务原因、超时/取消策略。相同 key 与相同请求重复到达只返回已有状态；同 key 不同 payload 明确冲突拒绝。
- **原子边界**：扣款、物品转移或生成、挂单状态、手续费/税、卖家结算、对应审计事件与持久化提交统一定义。不能做到同一存储事务时，使用 durable intent + escrow/outbox + 可重放状态机；每个状态可在重启后继续、回滚或隔离，不能靠重新执行任意命令猜测。
- **结果状态**：至少 precondition_rejected / accepted / executing / completed / failed / uncertain；completed 需要 action-correlated 的权威后置条件与 commit id；传输 accepted、NPC 文本、客户端推测都不是完成证明。uncertain 必须要求先查询 transaction_id、快照与事件再决定重试。
- **账本/审计事件**：不可变事件包含 event_id、transaction_id、schema_version、sequence、actor、受影响 item/account、数量/币种、before/after revision、delta、reason、结果、时间/authority、correlation ID。明确 mint/burn/系统奖励/税费/回收作为显式来源/去向；禁止只靠散落日志拼交易。
- **不变量**：成功交易的参与资产变更相互匹配；拒绝交易无余额/数量/位置副作用；拆分/合并满足数量与实例守恒规则；失败/恢复后不可重复付款、重复奖励、重复物品；离线卖家结算也可查询并去重。

### 4.4 领域命令与 AI/真人共用接口

建议把物品和经济动作做成 domain command，不以客户端自由文本为权威：

- inspect_inventory(actor)、get_item(actor, source, item_id, quantity)、drop_item(actor, item_id, quantity)、give_item(actor, recipient, item_id, quantity)、put_item(actor, item_id, container_id, quantity)、equip_item(actor, item_id, slot)、buy_item(actor, listing_or_shop_item, quantity, currency_id)、sell_item(actor, item_id, quantity, price, currency_id)、cancel_listing(actor, listing_id)、withdraw/deposit(actor, account, amount, currency_id)。
- 每个 mutation 命令携带 request/idempotency key、期望 state/revision、目标 ID、授权上下文和执行期限；领域层回传 result_state、reason_code、实际影响 ID、before/after 状态、ledger/event 引用与 retry_policy。
- AI snapshot 提供稳定 instance/listing/container ID、位置、数量、装备/绑定/耐久等必要字段和 snapshot_version；分页/截断必须显式标注。旧 sid=oN 只作为当次 view handle，不能用于跨请求写入。
- 真人客户端、AI gateway、MCP/stdio、脚本工具都适配为同一 domain command；所有渠道的权限、前置条件、费用、容量、成功定义和审计一致。
- mud_execute.accepted 不能被映射为经济动作 completed；参考 ai/README.md:15,92-99 的断线后查状态/事件、缺口时不盲目重发约定。

## 5. 旧数据迁移核对清单

所有核对先在新建、独立、脱敏 fixture 上做；不要读取/改写当前 TANGMEN/data/user/*.o、dbased.o 或现存隔离 lab 的数据内容。

1. **对象模板映射**：逐项枚举旧 base_name、/clone 与 /data 路径、动态 clone 后缀、编码和加载依赖；生成 legacy_path -> template_id + mapping_version，未知模板进入隔离队列，禁止静默丢弃。
2. **实例与栈**：覆盖 autoload 的 file/param 格式、combined 与 combined2、amount=0 销毁行为、最大栈限制、合并条件、拆分后新 ID、货币栈、相同 base_name 但实例属性不同的装备。
3. **自定义装备**：核对 item_owner() 解析、user/owner/combat/magic/consistence 及自定义路径信息；明确绑定语义和账户 ID 映射；不把显示名当 owner 主键。
4. **位置图**：映射玩家背包/装备槽/环境/房间/容器/尸体/市场托管/商店库存，检测循环容器、悬空父 ID、同 instance 多位置与不可访问状态。
5. **属性/负重**：比较重量、槽数、装备标记、耐久、基础/实例属性、耐久归零与卸下行为；查找移除旧属性或模板变更的兼容规则。
6. **钱与账户**：区分随身五类对象、balance、yuanbao、市场收费/税、拍卖款、奖励及未识别货币；逐个验证旧面值/取整/找零、余额上限、负值处理和溢出；做总额前后对账。
7. **挂单与待处理交易**：迁移 saled 保存记录、拍卖临时状态、未完成支付/物品生成/卖家结算；每笔旧单要映射为明确 pending/settled/cancelled/quarantined 状态，不能自动猜测成功。
8. **尸体/奖励**：列出 corpse decay 时间线、物品归属/掉落规则、在线奖励和重复领取状态；把时钟/回调和存档顺序纳入迁移。
9. **字段保留与校验**：保存原始序列化来源的 hash、schema/mapping version、字段级转换报告、未识别字段与人工审核状态；fixture 上做导入→导出→再导入幂等与字段差异比较。
10. **逐角色切换条件**：只有样本覆盖、对账与回滚点均签核，才能把单个测试账户切到新读写；不得通过全局一次性转换直接覆盖旧存档。

## 6. 验证矩阵与退出条件

本文没有运行游戏服务，也没有执行以下专项行为测试；矩阵将已有静态/离线证据与必要的后续证据分开。

| 验证面 | 现有证据 / 本报告实际状态 | 必须新增的测试与通过条件 |
|---|---|---|
| 规则 / 单元 | OBSERVED 旧源码路径已按本文引用检查；ai/action_contract.py 有 inventory 只读契约。未为本报告运行规则测试。 | 栈拆分/合并、amount 与 weight/value、唯一 ID、权限/绑定、容量/嵌套、耐久、各币面值/找零、银行上限、税与奖励；property-based/边界测试断言没有负量、重复 ID 或超发。 |
| 集成 / 多资产操作 | 静态可见市场、商店、交易、拍卖分散多步处理；未启动新旧服务。 | disposable mudlib 上测 buy/sell/trade/deposit/withdraw/list/cancel/expire/auction/reward/death；每一请求后对比 item position/owner、所有账户余额、挂单、ledger/event 与存档，断言一次且仅一次完成。 |
| 当前旧服务 / 真实角色 | OBSERVED 本轮没有项目服务/3300 listener；未登录或操作真实角色。 | 在复制的旧服务/专用测试账号上记录 driver/build/config/监听地址；先证明隔离路径与测试账号，再测兼容行为；不把真实角色作为故障注入靶点。 |
| 故障注入 / 持久化 | 未运行交易期间崩溃、强制掉线或存档失败注入。 | 在 intent、扣款、物品创建/移动、挂单删除、卖家结算、ledger 写入和存档各边界重启；断言可恢复/补偿/隔离且幂等，所有 uncertain 可查询；数据库不可用时不得误报 completed。 |
| AI + 真人同规则 | OBSERVED AI 快照有物品/货币只读视图；ai/action_contract.py 专用物品 mutation contract 未见。未做 live AI + 真人 E2E。 | 同角色同房间由 AI、真人客户端及工具脚本分别尝试成功/拒绝交易；权限、价钱、重量、库存、结果状态与 ledger 必须一致。注入超时/重复请求/事件 gap；AI 必须 reconcile transaction 状态而不盲重发。 |
| 迁移 / 存档 | 本报告只记录 data 目录元数据，没有读取 .o 内容，也未迁移。 | 在合成/脱敏 fixture 逐模板导入导出；对账币种/物品/owner/location；未知字段隔离；重复导入幂等；回滚恢复原 hash 与可读状态。 |
| 审计 / 运营 | 旧代码有若干分散日志，但本文未评估全量日志路径/写入成功率。 | 交易查询按 transaction_id 可重建两侧状态、事件顺序与补偿；检测孤立 escrow、过期 listing、余额不平和重复事件；配置报警阈值与人工处置 runbook。 |

### 推荐故障注入点与精确不变量

- 货币扣减后、实例 clone 前；实例 clone 后、目标移动前；物品移动后、来源数量保存前；listing 删除后、卖家余额提交前；离线卖家保存失败；奖励余额增加后、领取标志更新前。
- 对每个点分别注入正常返回、异常/错误、进程退出、重复回调、网络响应丢失和重启恢复。
- completed 通过条件：可查到唯一 transaction_id；已提交的所有资产 revision 与 ledger event 对齐；再发相同 key 不产生额外变化。
- rejected 通过条件：余额、实例数、持有权、位置、耐久和挂单均无副作用。
- uncertain 通过条件：客户端保持不确定，先 reconciliation；不得基于命令文本或 accepted 推断完成。
- 报告任何补偿路径必须验证补偿自身幂等，且恢复结果最终落在可审计的 completed / rejected / quarantined 终态。

## 7. 主要风险与未决问题

### 静态代码风险（DERIVED，需测试）

1. **拆分/合并跨对象操作**：先改数量再 clone/move/回补；多次操作之间若被中断或结果未检查，可能出现失败残留或不一致。须以 driver 调用语义和故障注入证实影响。
2. **商店先收费后发物**：myshop.c 的扣款/发物顺序中出现未检查的 move 返回值；saled.c 也跨付款、实例恢复、挂单持久化与卖家结算。需验证每种失败分支到底保存了哪些状态。
3. **拍卖支付与物品失败分支**：paimai.c 先 player_pay，随后移动物品；移入买方失败后可能移动到环境或销毁物品，仍有后续结算语句。必须用合成 fixture 验证商品是否可能丢失或状态误报，本文不宣称已发生。
4. **货币入口/快照不一致**：AI snapshot 可展示 thousand-gold、bank、yuanbao；player_pay 的引用路径只合计四种随身钱币。调用者若假定同一支付覆盖所有可见余额可能产生规则错配。
5. **身份与实例识别**：老路径的 base_name、显示名/角色名、owner 解析、自增遍历序号各自承担不同语义；直接复用会产生 ID 碰撞、归属漂移、堆叠丢属性或 AI 用错目标的风险。
6. **持久化与恢复**：autoload 恢复失败时记录后跳过；周期保存并不天然覆盖跨对象交易原子性。需要未知对象保留与隔离而非静默丢弃。

### UNKNOWN 必须补证

- 旧服务实际启动后 driver 对 move/new/destruct/save 的错误和崩溃语义；当前服务没有运行。
- 所有物品脚本是否都采用 combined/autoload/同一重量/价值约定；本报告只抽查关键路径，不是全量内容审计。
- data/item 空目录与六个 user .o 的实际关联；角色 autoload 内包含哪些物品、dbased 中保存了什么。
- 当前 saled 挂单、拍卖回调状态、市场价格/货币字段如何与玩家存档同步；未读取任何持久数据。
- yuanbao、四种随身货币、thousand-gold、银行余额在每个命令/兑换/商店里完整的兼容规则、舍入和限额。
- 消息、事件、持久化与新交易账本之间能否保证同一事务因果序；尚未构建或实测新的领域服务。
- 针对玩家市场 key 可能碰撞、挂单过期后结算/退款、在线与离线卖家的同一性，需要合成并发/重启测试。

## 8. 下一步动作建议

1. 主代理冻结 item/economy 与 storage/action/reliability 共用 DTO 草案，并给公共 schema、迁移器和 ledger 明确单一 owner。
2. 物品域先产出旧 template/命令/字段矩阵，标注 covered / sampled / unparsed / unresolved；将模板 alias 与实例身份分开。
3. 在全新、空的 disposable mudlib 与临时账户上建最小可运行 fixture；保留当前 TANGMEN/data/ 和 tmp/isolated_lab_20261119/ 不变。
4. 实现纯领域规则与单测：栈、不变量、容量、耐久、币种精度、绑定、成交状态；由统一 command boundary 供 AI/真人适配。
5. 实现有幂等键的交易状态机与审计/outbox，再接入背包、银行、商店、市场、拍卖、奖励和尸体流程；用断线/崩溃/保存失败演练逐步扩展。
6. 只对合成/脱敏存档 fixture 执行迁移与回滚；通过字段/数量/币值/位置逐项对账后，才讨论单账户试迁移。
7. 主代理集成时同时检查源码、协议、存档包络与真实隔离运行结果；静态 grep、文档清单和 AI snapshot 都不能替代同场景 AI+真人行为一致性验证。

## 可交付给主代理的结论

当前可交付的是：一份以 2026-11-20 文件/源码/元数据基线为基础的物品与经济专项设计和验收报告。静态证据显示旧物品栈、物品转移、银行/货币、商店、玩家市场、拍卖、奖励与 AI 快照各自走多套逻辑；当前 AI 契约只含 inventory 只读物品动作，AI 显示的 sid 不稳定。可见多资产流程在源码层有分步变更与部分未检查移动结果，但未做运行复现。建议主代理以稳定实例/容器 ID、owner-holder-location 分离、版本化账本/幂等事务与共用规则动作作为集成门槛，并仅在新建 disposable runtime 和合成存档上做故障注入与 AI/真人一致性验收。真实 .o、在线服务、完整内容覆盖和交易恢复状态仍是 UNKNOWN；本报告不阻塞其他并行工作面继续开发。