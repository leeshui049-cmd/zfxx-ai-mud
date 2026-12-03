侦察完成。以下结论均基于逐文件读取（GB18030 经 gbk.py 解码），行号可直接复核。

```json
{
  "entry": {
    "signature": "mapping query_ai_snapshot(object me);  // varargs mapping query_ai_snapshot(object me, mapping opts)",
    "where": "新建 /adm/daemons/ai_snapshotd.c（AI_D），由它统一取数；char 侧只留一层薄封装 query_ai_snapshot() 转调 AI_D",
    "why_daemon": "char.c 同时被玩家/NPC 继承，user.c 只管玩家；放 daemon 可避免给每个对象加状态，也便于做调用者白名单与限流",
    "helpers": [
      "private mixed ai_scalar(mixed v)",
      "private string ai_sid(object ob, mapping ctx)",
      "private mapping ai_vitals(object me)",
      "private mapping ai_skills(object me)",
      "private mapping ai_conditions(object me)",
      "private mapping ai_room(object me)",
      "private mapping ai_money(object me)"
    ],
    "underlying_calls": [
      "me->query(\"qi\"/\"eff_qi\"/\"max_qi\"/\"jing\"/\"eff_jing\"/\"max_jing\"/\"neili\"/\"max_neili\"/\"jingli\"/\"max_jingli\"/\"food\"/\"water\")",
      "me->query_gain_qi()  // 仅 user.c:428 定义，NPC 需 function_exists 保护",
      "me->query_current_neili_limit(); me->query_current_jingli_limit()  // user.c:460,500",
      "me->query_potential_limit(); me->query_experience_limit()  // user.c:505,518",
      "me->query_skill(name,1) 与 me->query_skill(name)  // skill.c:148",
      "keys(me->query_skills())  // 只取 keys，不返回 mapping",
      "me->query_skill_mapped(name) / query_skill_prepared(name) / query_wprepare()",
      "me->is_busy(); me->query_busy()  // action.c:47-48",
      "me->is_fighting(); me->query_enemy()  // attack.c:21,29",
      "living(me); me->is_ghost(); me->is_net_dead(); interactive(me); in_input(); in_edit(); query_idle(me)",
      "environment(me); all_inventory(env); me->visible(ob)",
      "keys(me->query_condition()); me->query_condition(k); me->query_last_applyer(k)",
      "F_LEVEL->level_max_exp(me)  // level.c:7"
    ]
  },
  "fields": [
    {"g":"identity","f":"sid","e":"快照内分配","t":"string","u":"-","s":"本次快照临时 ID","p":"禁止用 file_name/对象指针；仅本次有效","src":"name.c:52-77"},
    {"g":"identity","f":"name","e":"me->name(1)","t":"string","u":"-","s":"原始姓名","p":"name() 可被 apply/name 覆盖，快照用 raw=1","src":"name.c:90-103"},
    {"g":"identity","f":"id","e":"me->query(\"id\")","t":"string","u":"-","s":"对象/登录 id","p":"set_name 只把 id[0] 写进 dbase，别名在 my_id","src":"name.c:31-36"},
    {"g":"identity","f":"short","e":"me->short(1)","t":"string","u":"-","s":"显示名","p":"short() 会拼 title/鬼气/断线/发呆并带 ANSI，建议 raw=1","src":"char.c:283-348"},
    {"g":"identity","f":"is_player","e":"playerp(me)","t":"int 0/1","u":"-","s":"是否玩家","p":"playerp 与 userp 不等价","src":"user.c:42"},
    {"g":"identity","f":"net_dead","e":"me->is_net_dead()","t":"int 0/1","u":"-","s":"断线标志","p":"内部 static net_dead，外部不可直接读","src":"user.c:46,330-363"},
    {"g":"identity","f":"interactive","e":"interactive(me)","t":"int 0/1","u":"-","s":"是否在线","p":"断线后可能仍为 1，需配合 net_dead","src":"user.c:46,334"},
    {"g":"identity","f":"in_input,in_edit","e":"in_input(); in_edit()","t":"int 0/1","u":"-","s":"输入/编辑态","p":"驱动 efun，AI 不应在 true 时强插命令","src":"char.c:335,341"},
    {"g":"identity","f":"idle_sec","e":"query_idle(me)","t":"int","u":"秒","s":"发呆时长","p":"仅 interactive 有意义","src":"char.c:344"},
    {"g":"demo","f":"age,gender,race,class","e":"query(...)","t":"int/string","u":"岁/-","s":"年龄与出身","p":"age 由 mud_age/259200+14 推出，不一定等于存档值","src":"user.c:251-256"},
    {"g":"demo","f":"family,master","e":"query(\"family/family_name\")/query(\"family/master_name\")","t":"string","u":"-","s":"门派/师父","p":"family 是 mapping，必须逐键取","src":"user.c:420,481"},
    {"g":"demo","f":"shen","e":"query(\"shen\")","t":"int","u":"点","s":"正邪值","p":"±500 才是 good/bad 阈值","src":"char.c:50-53"},
    {"g":"level","f":"level","e":"query(\"level\")","t":"int","u":"级","s":"等级","p":"升级不扣 combat_exp（level.c:67 的 set 0 实际走不到）","src":"level.c:40-76"},
    {"g":"level","f":"level_max_exp","e":"F_LEVEL->level_max_exp(me)","t":"int","u":"exp","s":"下一级门槛","p":"分段函数，5/59/109 级处跳变；升级判定只用 combat_exp","src":"level.c:7-38"},
    {"g":"level","f":"combat_exp","e":"query(\"combat_exp\")","t":"int","u":"exp","s":"实战经验","p":"与 experience 完全不同的货币","src":"hp1.c:30; score.c:36"},
    {"g":"level","f":"potential_total","e":"query(\"potential\")","t":"int","u":"点","s":"潜能累计获得","p":"不是可用量","src":"user.c:85,547"},
    {"g":"level","f":"potential_spent","e":"query(\"learned_points\")","t":"int","u":"点","s":"已消耗潜能","p":"可用=total-spent","src":"user.c:85; animaout.c:103"},
    {"g":"level","f":"potential_available","e":"query(\"potential\")-query(\"learned_points\")","t":"int","u":"点","s":"可用潜能","p":"hp1 用该差值显示","src":"hp1.c:31"},
    {"g":"level","f":"potential_limit,potential_room","e":"me->query_potential_limit(); limit-query(\"potential\")","t":"int","u":"点","s":"上限/还可涨","p":"limit=learned_points+int*25000(宗师 30000)","src":"user.c:505-516"},
    {"g":"level","f":"experience_total,learned_experience","e":"query(\"experience\")/query(\"learned_experience\")","t":"int","u":"点","s":"实战体会累计/已用","p":"derive 消耗；与 combat_exp 无关","src":"derive.c:34,49,112-127"},
    {"g":"level","f":"experience_available,experience_limit","e":"experience-learned_experience; me->query_experience_limit()","t":"int","u":"点","s":"可用体会/上限","p":"improve_experience 误用 potential_limit 比较，见 user.c:562","src":"user.c:518-541,558-567"},
    {"g":"level","f":"skill_point,tianfu_point","e":"query(\"skill_point\")/query(\"tianfu_point\")","t":"int","u":"点","s":"技能点/天赋点","p":"每 3 级 +1 技能点，每 10 级 +1 天赋点，升级时才发","src":"level.c:54-63"},
    {"g":"attr","f":"str/int/con/dex/per_base","e":"query(\"str\") 等","t":"int","u":"点","s":"先天属性","p":"score 里称「先天」","src":"score.c:91-96"},
    {"g":"attr","f":"str_eff 等","e":"query_str()/query_int()/query_con()/query_dex()/query_per()","t":"int","u":"点","s":"后天有效属性","p":"叠加技能/30、suit_skill、suit_eff、apply；base 与 eff 必须分开给","src":"attribute.c:9-113"},
    {"g":"vital","f":"qi","e":"query(\"qi\")","t":"int","u":"点","s":"当前气血","p":"可为 -1（超杀哨兵），不要当 0","src":"damage.c:43-46"},
    {"g":"vital","f":"eff_qi","e":"query(\"eff_qi\")","t":"int","u":"点","s":"有效气血/伤口上限","p":"可为 -1；治疗以 eff 封顶","src":"damage.c:70-79,96-97"},
    {"g":"vital","f":"max_qi,gain_qi,qi_max_eff","e":"query(\"max_qi\"); me->query_gain_qi(); max_qi+gain_qi","t":"int","u":"点","s":"基础上限/增益/有效上限","p":"query_gain_qi 只在 user.c:428 定义，NPC 调用会取不到；用 function_exists 保护","src":"user.c:428-437; chard.c:46-47; char.c:123"},
    {"g":"vital","f":"qi_pct","e":"qi*100/qi_max_eff","t":"int","u":"%","s":"气血百分比","p":"必须防 0 与负值","src":"char.c:123-124"},
    {"g":"vital","f":"jing,eff_jing,max_jing","e":"query(...)","t":"int","u":"点","s":"精神三值","p":"与 qi 同构，但 eff_jing 不受 gain_qi 加成","src":"chard.c:39-45; hp1.c:25"},
    {"g":"vital","f":"neili,max_neili,neili_limit","e":"query(\"neili\"); query(\"max_neili\"); me->query_current_neili_limit()","t":"int","u":"点","s":"当前/基础上限/有效上限","p":"有效上限由 force、mapped force、经脉、breakup 决定","src":"user.c:460-487; hp1.c:24"},
    {"g":"vital","f":"jingli,max_jingli,jingli_limit","e":"query(...); me->query_current_jingli_limit()","t":"int","u":"点","s":"精力三值","p":"limit 由 magic_points/int/improve/jingli 决定","src":"user.c:489-503; hp1.c:26"},
    {"g":"vital","f":"craze,max_craze","e":"me->query_craze(); me->query_max_craze()","t":"int","u":"点","s":"怒气","p":"受击/攻击增长，快照只读","src":"damage.c:41,68; hp1.c:27"},
    {"g":"vital","f":"food,water","e":"query(\"food\"); query(\"water\")","t":"int","u":"点","s":"饥饿/口渴","p":"<=0 会 apply hunger condition，heart_beat 每拍递减","src":"char.c:225-231; damage.c:541-542"},
    {"g":"vital","f":"food_max,water_max","e":"me->max_food_capacity(); me->max_water_capacity()","t":"int","u":"点","s":"饮食上限","p":"=str*10+100","src":"damage.c:509-511"},
    {"g":"state","f":"busy","e":"me->is_busy()","t":"int 0/1","u":"-","s":"是否忙","p":"busy 是 static mixed（int 或闭包），不能直接读字段","src":"action.c:3,48"},
    {"g":"state","f":"busy_kind,busy_ticks","e":"intp(me->query_busy())?\"int\":\"function\"; intp(...)?me->query_busy():-1","t":"string/int","u":"tick","s":"忙碌类型/剩余拍","p":"query_busy 返回内部 mixed，闭包不可外泄","src":"action.c:47,19-45"},
    {"g":"state","f":"fighting,enemy_count","e":"me->is_fighting(); sizeof(me->query_enemy()||({}))","t":"int","u":"- / 个","s":"战斗状态/敌人数","p":"query_enemy 是 static object*，只能内部用完即弃","src":"attack.c:13,21,29-48"},
    {"g":"state","f":"killer_ids,want_ids","e":"me->query_killer(); me->query_want()","t":"string[]","u":"-","s":"仇杀/想杀 id","p":"返回内部数组引用，必须 copy 元素","src":"attack.c:22-23,51-62"},
    {"g":"state","f":"combat.MKS/PKS/dietimes/last_die","e":"query(\"combat/MKS\") 等","t":"int/string","u":"次/-","s":"击杀/被杀统计","p":"combat 是 mapping，必须逐键取，不能整体给","src":"score.c:54,166-178"},
    {"g":"state","f":"living","e":"living(me)","t":"int 0/1","u":"-","s":"是否活着","p":"驱动 efun；昏迷/死亡为 0，和 is_ghost 不等价","src":"char.c:96; damage.c:390"},
    {"g":"state","f":"is_ghost,disable_type,not_living","e":"me->is_ghost(); query(\"disable_type\"); query(\"not_living\")","t":"int/string","u":"-","s":"鬼魂/昏迷/非生灵","p":"昏迷时 disable_type=\" <昏迷不醒>\"，复活删除；三标记语义不同","src":"damage.c:20-24,258,298; char.c:185"},
    {"g":"skill","f":"skill_names","e":"keys(me->query_skills())","t":"string[]","u":"-","s":"已学技能名","p":"query_skills() 返回内部 mapping 引用，绝不能整体外泄","src":"skill.c:5,11"},
    {"g":"skill","f":"skills[].raw","e":"me->query_skill(name,1)","t":"int","u":"级","s":"原始等级","p":"未定义返回 0","src":"skill.c:148,168-170"},
    {"g":"skill","f":"skills[].eff","e":"me->query_skill(name)","t":"int","u":"级","s":"有效等级","p":"含 apply/suit/经脉/mapped；且 num/2 只折半套装加成（优先级），见 skill.c:162","src":"skill.c:148-171"},
    {"g":"skill","f":"skills[].learned","e":"me->query_learned()[name]","t":"int","u":"熟练点","s":"距下一级的进度","p":"阈值 (lvl+1)^2，升级后清零而非扣减","src":"skill.c:331-339"},
    {"g":"skill","f":"skills[].mapped/prepared/wprepared","e":"query_skill_mapped(name); query_skill_prepared(name); query_wprepare()[name]","t":"string","u":"-","s":"激发/准备/武器准备","p":"skill_map 等为内部 mapping，逐键取","src":"skill.c:127-146,173-186"},
    {"g":"skill","f":"skill_type","e":"SKILL_D(name)->type()","t":"string","u":"-","s":"martial/knowledge/technic","p":"会加载技能 daemon，注意首次 load 开销","src":"skill.c:267-287"},
    {"g":"cond","f":"cond_keys","e":"keys(me->query_condition())","t":"string[]","u":"-","s":"状态名","p":"query_condition() 无参返回整个 conditions mapping","src":"condition.c:184-191"},
    {"g":"cond","f":"cond_kind","e":"typeof(me->query_condition(k))","t":"string","u":"-","s":"值结构类型","p":"不同 daemon 分别是 int/mapping/array，结构不统一","src":"db_exp.c:6; poison.c:49-70; condition.c:172-174"},
    {"g":"cond","f":"cond_duration/level/remain","e":"intp(v)?v:v[\"duration\"]/v[\"level\"]/v[\"remain\"]","t":"int","u":"tick","s":"剩余/强度","p":"db_exp 用 /6 当分钟显示（quest.c:14），别当秒","src":"db_exp.c:11,19; poison.c:60-70"},
    {"g":"cond","f":"cond_applyer","e":"me->query_last_applyer(k)","t":"array {id,name}","u":"-","s":"施加者","p":"只含玩家施加者，NPC/环境施加常为空","src":"condition.c:168-175,197-205"},
    {"g":"room","f":"env_path,env_short,env_is_room","e":"file_name(environment(me)); environment(me)->query(\"short\"); environment(me)->is_room()","t":"string/int","u":"-","s":"所在房间","p":"env_path 可被 find_object 反查，外部只给 basename 或哈希","src":"room.c:20,304-327"},
    {"g":"room","f":"exits","e":"keys(environment(me)->query(\"exits\"))","t":"string[]","u":"-","s":"出口方向","p":"只取 keys；exits 是内部 mapping，值可被 find_object","src":"look.c:147-150"},
    {"g":"room","f":"no_fight,outdoors,chat_room","e":"query(...)","t":"int/string","u":"-","s":"房间规则","p":"chat_room 会强制 no_fight；快照据此判断能否开战","src":"room.c:243-248; char.c:227"},
    {"g":"room","f":"room_objects[]","e":"all_inventory(env) 经 me->visible 过滤","t":"array","u":"-","s":"可见对象","p":"必须过滤 me/ghost/invisible；物品不查 visible","src":"look.c:257-284; char.c:256-276"},
    {"g":"inv","f":"inv_items[]","e":"all_inventory(me)","t":"array","u":"-","s":"身上物品","p":"每项给 sid/short/id/amount/equipped，不给对象","src":"move.c:100-110"},
    {"g":"money","f":"carried_cash/gold/silver/coin","e":"present(\"cash_money\",me)->query_amount() 等","t":"mapping","u":"张/两/枚","s":"现金","p":"是独立对象，不在 dbase；单位不同","src":"moneyd.c:98-118; gold.c:14; silver.c:14; coin.c:14; cash.c:14"},
    {"g":"money","f":"carried_copper","e":"Σ amount*base_value","t":"int","u":"铜","s":"现金折铜","p":"1 金=10000，1 银=100，1 银票=100000，1 金票=10000000；player_pay 不认金票","src":"moneyd.c:118; thousand-gold.c:16"},
    {"g":"money","f":"bank_balance","e":"query(\"balance\")","t":"int","u":"铜","s":"银行存款","p":"上限 1e9；do_check 在负值时会把 balance 置 0","src":"banker.c:9-12,156,164"},
    {"g":"money","f":"yuanbao","e":"query(\"yuanbao\")","t":"int","u":"个","s":"元宝","p":"与 balance 独立，不要并入铜钱","src":"score.c:126-127"},
    {"g":"quest","f":"quest.type/id/name/master_id/master_name/family/place/time/limit/level/info","e":"query(\"quest/...\")","t":"mixed","u":"-","s":"当前任务","p":"quest 是内部 mapping；只覆盖 kill/letter","src":"questd.c:452-453,558-613"},
    {"g":"quest","f":"quest_count","e":"query(\"quest_count\")","t":"int","u":"个","s":"连续完成任务数","p":"与 quest/total_count(temp) 不是同一字段","src":"cmds/usr/quest.c:57; questd.c:767-770"},
    {"g":"quest","f":"quest_covered","e":"固定声明 \"kill|letter\"","t":"string","u":"-","s":"字段覆盖范围","p":"capture/deliver/explore/judge/search/shen/supply 是独立任务对象，不写玩家 quest/*","src":"adm/daemons/quest/*.c; cmds/usr/quest.c:73-84"}
  ],
  "distinctions": [
    "combat_exp 是主经验，驱动等级与技能上限（level.c:7-44, skill.c:279-282）；experience 是「实战体会」，由 derive 消耗（derive.c:34,112-127）。两者都叫 exp，绝不可互换。",
    "potential 是累计值，learned_points 是已消耗；可用=potential-learned_points（hp1.c:31）。potential_limit 返回 learned_points+int*25000/30000，所以「还可涨」=limit-potential（user.c:505-516）。",
    "experience 同样是 experience-learned_experience 才是可用（derive.c:34,49）。注意 improve_experience 用 query_potential_limit() 作比较（user.c:562），是既有不一致，快照不要模仿。",
    "气血四值：qi 当前、eff_qi 伤口上限、max_qi 基础上限、max_qi+query_gain_qi() 有效上限（hp1.c:23; chard.c:46-47）。qi/eff_qi 可为 -1；昏迷时被置 0（damage.c:270-271）。",
    "技能 raw 与 eff：raw=skills[name]；eff=apply[name]+skills[name]+meridian+套装/2+skills[mapped]（skill.c:148-171）。eff 不是纯等级，含装备与激发；且 num/2 的运算优先级只作用于套装项。",
    "busy 不是 int 字段：busy 是 static mixed，可为 int 倒计时或闭包（action.c:3,19-45）。对外只能用 is_busy() 取布尔，用 query_busy() 取原始值后再 intp 判断。",
    "状态效果结构不统一：conditions[k] 可能是 int（db_exp/hunger 的 duration）、mapping（poison 的 level/id/name/remain）、或数组（cond_applyer 的 {id,name}）。快照必须逐项归一化，不能假设统一 schema。",
    "money 与 bank 分离：身上的钱是 clone/money/* 对象，bank 是 dbase 的 balance（铜为单位）。MONEY_D->player_carry 返回「两黄金」近似值，且忽略千两金票，不能用于精确对账（moneyd.c:168-187）。",
    "quest 字段只覆盖部分任务：玩家 quest/* 主要由 questd 写入 kill/letter；其余任务子系统是独立 quest 对象（adm/daemons/quest/*.c），quest 命令也只渲染 kill/letter（cmds/usr/quest.c:73-84）。"
  ],
  "security": {
    "never_return_directly": [
      "query_entire_dbase() / query_entire_temp_dbase()  // dbase.c:99-102,156-163；源码里调用者校验被注释掉了（dbase.c:158-160）",
      "query_skills() / query_learned() / query_skill_map() / query_skill_prepare() / query_wprepare()  // skill.c:11-12,173-186",
      "query_condition() 无参  // condition.c:186 返回整个 conditions mapping",
      "query_enemy() / query_killer() / query_want()  // attack.c:21-23 返回 static 数组引用",
      "query(\"exits\") / query_doors()  // room.c:223；exits 是 dbase 里的 mapping",
      "query(\"quest\") / query(\"combat\") / query(\"family\") / query(\"special_skill\") / query(\"objects\")  // query 对 mapping/array 直接返回内部引用（dbase.c:43-60）",
      "query(\"resetroom\")  // room.c:30 把 object 存进 dbase，query 会原样返回对象",
      "query_temp(\"link_ob\") / query_temp(\"is_riding\") / query_temp(\"guardfor\") / query_temp(\"guarded\")  // 均为对象或对象数组"
    ],
    "why": "LPC 的 mapping/array 是引用值，返回即等于把内部状态交给调用方。现成反例：level.c:129-134 直接拿 me->query_skills() 的返回 mapping 做 skills[...]++，绕过 set_skill 就改了技能。dbase.c:59 的 query() 还会 evaluate 函数值属性，query_temp 同理（dbase.c:125-126），因此「读」也可能执行闭包。",
    "copy_policy": [
      "不要用 copy() 做通用深拷贝（本 mudlib 未使用且无法从源码确认驱动暴露），改用显式白名单重建 mapping。",
      "只允许 int/string/float 标量；object 一律转 sid；function 一律丢弃；mapping 只按固定子键重建；array 只保留标量并限长（建议 <=64）。",
      "递归深度上限 3，总字段数上限 256，遇环或超限返回 null 并记录，不抛错给外部。",
      "固定 key 白名单是硬编码常量，绝不接受调用方传入的属性名，避免 query(用户可控 key) 触发 dbase.c:59 的闭包求值或 default_ob 回退。",
      "入口做调用者校验：仿 move.c:231-233 与 command.c:181-183，只允许 this_object()、ROOT、或 AI_D 调用；并限流（如每对象每 2 秒最多 1 次）。",
      "快照函数内禁止 set/add/delete/apply_condition/force_me/command/move，禁止调用 look_room/hp1/score/quest。"
    ]
  },
  "temp_ids": {
    "principle": "快照返回的 objects 表中只出现字符串 sid 与展示字段，绝不出现 object；sid 只在单次快照内有效。",
    "algorithm": [
      "ctx = ([ \"n\": 0, \"self\": \"self\", \"objs\": ([]) ])；",
      "string ai_sid(object ob, mapping ctx)：若 ob==ctx 的宿主返回 \"self\"；若 ctx[\"objs\"][ob] 已存在则复用；否则 n++，生成 \"e\"+n（敌人）/\"o\"+n（物品）/\"n\"+n（其他 NPC），写入 ctx[\"objs\"][ob]=sid。",
      "返回前遍历 ctx[\"objs\"]，对每个 ob 校验 objectp(ob) && environment(ob)==env，已 destruct 的丢弃；objects 表项为 ({ sid, kind, name, id, short })。",
      "敌人：先 me->is_fighting() 判定，再取 query_enemy() 的副本，过滤 !objectp、已 destruct、不在同房间者；只暴露 sid/name/id/short/是否玩家/是否在战斗。",
      "展示用重名消歧可借 real_id()（name.c:52-77，返回 id 或 id n），但 sid 仍用计数器，避免 file_name 被 find_object 反查。"
    ],
    "lifetime": "跨回合若需记忆，把 (player_id, sid)->{kind,id,name} 存 AI daemon 的带 TTL 表，不要写回角色对象；角色对象上不新增任何临时状态。"
  },
  "side_effects": [
    {"cmd":"quest","risk":"高","detail":"当 query(\"auto_kill_quest_npc\") 为真且任务 NPC 在同房间，quest 命令直接 force_me(\"kill \"+quest/id)，即「查看任务」变成开战。","src":"cmds/usr/quest.c:18-23"},
    {"cmd":"quest <npc>","risk":"高","detail":"会调用 ob->ask_quest(me) 或 cancel_quest(me)，改变任务状态；不是只读。","src":"cmds/usr/quest.c:25-55; quester.c:12-27"},
    {"cmd":"look","risk":"中高","detail":"列举出口时对每个 exits[dir] 执行 find_object/load_object，加载房间会触发 create/setup->reset()，reset 会 make_inventory 刷 NPC。","src":"cmds/std/look.c:189-194; room.c:22-34,46-113,241-252"},
    {"cmd":"look <人物> 的物品","risk":"中","detail":"会向被看者与房间其他人发 message，产生社交可见副作用。","src":"cmds/std/look.c:105-107"},
    {"cmd":"look 房间物品","risk":"低中","detail":"物品不过 visible() 过滤（look.c:277），可能暴露本应隐藏的物品；且 short()/long() 可能 evaluate dbase 闭包。","src":"cmds/std/look.c:257-284; dbase.c:59"},
    {"cmd":"hp / hp1","risk":"中","detail":"tell_object 直接写玩家输出；且 hp1 已被 heart_beat 每拍调用，AI 再调会重复刷屏。","src":"char.c:103; hp1.c:33"},
    {"cmd":"score","risk":"中","detail":"仅巫师可看他人；内部 find_player/find_living 并 seteuid，输出含大量隐私字段，不适合作为快照实现。","src":"cmds/usr/score.c:39-53,91-130"},
    {"cmd":"banker check","risk":"中","detail":"do_check 在 balance<=0 时会 set(\"balance\",0)，是读命令里的写操作。","src":"feature/banker.c:6-18"},
    {"cmd":"任意 query(外部 key)","risk":"中","detail":"dbase query 会对函数值属性 evaluate，并回退 default_ob；属性名必须白名单。","src":"dbase.c:43-60"}
  ],
  "open_risks": [
    "query_gain_qi 只定义在 user.c:428；NPC 走 char.c 时调用点（damage.c:113,506,592）没有该函数，快照必须 function_exists 回退到 query(\"gain/max_qi\")。",
    "questd.c:1137 出现 who->delete_temp(\"quest/next_level\",) 尾逗号，疑似语法问题；若该文件可编译则说明驱动容忍，但不应作为快照依赖。",
    "level.c:67 的 set(\"combat_exp\",0) 在逻辑上不可达（第二次判定时 level 未变），因此升级确实不消耗 combat_exp，快照不要自行扣减。",
    "improve_experience 用 potential_limit 比较 experience（user.c:562），导致 experience 可能超过 query_experience_limit()；快照应同时给 total/limit 并标注不一致。",
    "千两金票 base_value=10000000，但 player_pay/player_carry 未计入（moneyd.c:98-118,176-186），现金总额需自行遍历 present 的 money 对象。"
  ]
}
```

要点复述：快照的唯一安全做法是“固定白名单 + 标量重建 + 对象转临时 ID”，不要复用 `query_entire_dbase()`、`query_skills()`、`query_condition()`、`query_enemy()` 这些返回内部引用的接口；`level.c:129-134` 已经证明外部代码可以直接改写 `query_skills()` 返回的 mapping。现有查看命令里 `quest` 的自动击杀（`cmds/usr/quest.c:18-23`）和 `look` 的 `load_object` 刷房间（`cmds/std/look.c:191`）是两个必须避开的副作用源。
