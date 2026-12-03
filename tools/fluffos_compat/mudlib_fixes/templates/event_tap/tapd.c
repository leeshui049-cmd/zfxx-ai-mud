// /adm/daemons/tapd.c
//
// 只读事件 tap（docs/EVENT_TAP_SPEC.md §8 切片 0：H1/H2 伤害损耗 + H3 挥击裁决）。
//
// 一、职责
//   emit()  —— 只做只读查询（query/environment/file_name），入队到内存数组；
//              首次入队时 call_out("flush", 0)，把写盘挪到命令/伤害栈结束之后。
//   flush() —— 驱动下一轮执行，把整批序列化成一行 JSON，追加写 /log/tap.jsonl；
//              每心跳至多一次 write_file，单批最多 TAP_MAX_BATCH 条事件（超出拆多行）。
//
// 二、失败隔离
//   所有调用点都是 catch(TAP_D->emit(...))，本文件内部也只做只读操作，不
//   set/add/message。写盘失败即 disabled=1 并只记一次错，之后 emit() 立即返回；
//   不自动恢复（避免每心跳刷错）。恢复 = 修好后重启或 update 本 daemon。
//
// 三、开关（默认关闭）
//   /log/tap.enable 存在 = 启用；不存在 = 关闭（默认）。判定发生在 daemon
//   首次加载的 create()。切换方式：touch /log/tap.enable 后 update 本 daemon
//   或重启；关闭则删掉该文件再 update/重启。
//
// 四、输出格式（EVENT_TAP_SPEC §4.1）
//   {"v":1,"batch":N,"seq_from":A,"seq_to":B,"ts":<秒>,"flush_ns":<ns>,
//    "write_us":<上一批耗时>,"err":N,"dropped":N,"events":[...]}
//   信封不含 tick（LPC 侧没有 tick 序号，Python 读缺失键即为 None），其余字段与
//   events.py 的 ENVELOPE_FIELDS 一致，另加 tap 私有的 ctx 与 fight_id。
//
// 五、两个正交的归因维度（切片 1/2）
//   ctx       —— 哪条命令触发的。只在命令同步栈内有效：command_hook / force_me
//                在同一个函数里 begin/end，命令一返回即归零（见 §六）。
//   fight_id  —— 属于哪场战斗。心跳驱动的普攻不在命令栈上，所以它由原服真实的
//                战斗状态转移驱动：fight_ob() 注册对手即开战，remove_enemy() /
//                死亡 / 离开房间即收战。与命令栈无关，两者不能互相替代。
//
// 六、为什么 ctx 不再用 call_out(0) 收口
//   实测（CTX_LATENCY.md §4）call_out(0) 要等到下一拍才执行，ctx 会残留，把
//   look 之后 94.72ms 另一个房间另一个 NPC 自己走路的 move 也归进来。切片 2 的
//   做法：command_hook / force_me 在同一个函数里 begin_command → 原体 →
//   end_command，命令一返回 ctx 立即归零——命令同步栈本身就是 ctx 的生命周期。
//
//   两个曾被考虑、最终放弃的辅助判据（都有实测反例）：
//   1. 100ms TTL：会把长命令（实测加载一个房间要 100ms+）自己产生的后续事件误判
//      成 ctx=0；已删除。
//   2. query_verb()「当前命令帧」校验：实测在 kill 路径的命令栈深处它已经变回 0
//      （BEGIN verb="kill" → fight_ob 里 verb=0），会误杀合法归因；不使用。
//   call_out 只保留为「命令抛异常、没走到 end_command」时弹栈的兜底，正常路径
//   上是 no-op；该异常路径的已知上限：泄漏的 ctx 最多残留到下一拍。

#define TAP_WIRE_VERSION 1
#define TAP_FILE         "/log/tap.jsonl"
#define TAP_ENABLE_FILE  "/log/tap.enable"
#define TAP_ERR_FILE     "/log/tap.err"
#define TAP_MAX_BUF      4096
#define TAP_MAX_BATCH    2000
// 不再有 ctx TTL：ctx 的生命周期完全由命令同步栈（begin/end 成对）确定。
// 一场战斗的兜底存活时间：正常由 remove_enemy()/死亡/逃离收战，这个 TTL 只处理
// 「异常残留」（对象被 direct destruct、战斗函数抛错等）。活跃战斗每次事件都会
// 刷新 last_ns，所以它不会截断仍在打的仗；超时后同一对再开打会拿到新的 fight_id。
#define TAP_FIGHT_TTL_NS 300000000000

static int seq = 0;           // tap 自己的单调序号（非 events.next_seq）
static int batch = 0;
static int dropped = 0;       // 累计丢弃
static int batch_dropped = 0; // 本批丢弃（缓冲溢出），刷新后归零
static int err = 0;           // 累计内部错误（不逐条刷日志）
static int disabled = 0;
static int write_us = 0;      // 上一批 write_file 耗时（微秒）
static int flush_pending = 0;
static int enabled = 0;
static int current_ctx = 0;   // 当前命令上下文；0 = 无命令上下文（心跳/call_out 后续）
static int ctx_counter = 0;   // 单调 ctx 计数
static int *ctx_stack = ({ }); // 嵌套命令的 ctx 栈（force_me 内再进 command_hook）
static int write_retries = 0; // 首次写失败后重试成功的次数（观测用）

// 战斗归因：见文件头 §五。pair key 用两个参与者 file_name 排序拼接，所以
// kill_ob 双向各调一次 fight_ob 会自然落到同一个 fight_id。
static int fight_counter = 0;
static mapping fight_key_id = ([ ]); // pair key -> fight_id
static mapping fight_meta = ([ ]);   // fight_id -> 元数据（refs/names/objs/last_ns）
static mixed *pending = ({ });

void create()
{
	// 开关只看标记文件是否存在：默认关闭时 tap 完全静默。
	enabled = (file_size(TAP_ENABLE_FILE) >= 0);
	// 本 mudlib 的 master.valid_write() 在 SECURITY_D 未加载时恒返回 0（全库 LPC
	// 写盘都被拒，含 write_file / save_object；它与 valid_read 不同，没有兜底）。
	// 而全库没有任何地方加载 SECURITY_D。tap 要落盘，所以只在启用时确保它已加载；
	// 默认关闭时完全不触碰，玩家路径维持原状。
	if (enabled && !objectp(find_object(SECURITY_D)))
		catch(load_object(SECURITY_D));
}

int query_enabled()  { return enabled && !disabled; }
int query_disabled() { return disabled; }
int query_seq()      { return seq; }
int query_dropped()  { return dropped; }
int query_errors()   { return err; }
int query_ctx()          { return current_ctx; }
int query_write_retries() { return write_retries; }

// 玩家 = query("id")（与客户端文本里的名字可对）；NPC = base_name（资源路径）。
string ob_id(object ob)
{
	if (!objectp(ob)) return 0;
	return userp(ob) ? (string)ob->query("id") : base_name(ob);
}

string ob_short(object ob)
{
	if (!objectp(ob)) return 0;
	return (string)ob->name(1);
}

string ob_file(object ob)
{
	return objectp(ob) ? file_name(ob) : 0;
}

string ob_room(object ob)
{
	object env;

	if (!objectp(ob)) return 0;
	env = environment(ob);
	return objectp(env) ? file_name(env) : 0;
}

string ob_room_name(object ob)
{
	object env;

	if (!objectp(ob)) return 0;
	env = environment(ob);
	return objectp(env) ? (string)env->short() : 0;
}

// ---- ctx 归因（切片 1） -------------------------------------------------
// command_hook / force_me 入口调 begin_command() 分配 ctx，同一函数在命令返回处
// 同步调 end_command() 收口；所以 ctx 的生命周期严格等于命令同步栈，命令一返回
// 就归零（不再等 call_out 的下一拍）。ctx_stack 支持嵌套（force_me 内还会再进
// command_hook），每个 ctx 记自己的开始时刻，end 时恢复外层窗口。call_out(0)
// 只保留为兜底：命令抛异常没走到 end_command 时，下一拍把泄漏的栈顶弹掉。
// 前置声明：emit/flush 定义在本文件后半部分。
void emit(string kind, object subject, object source, mapping payload);
void flush();
void fight_end(int id, string reason);
void begin_command(object me, string cmd, string via)
{
	int ctx;

	if (!enabled || disabled) return;
	if (!objectp(me)) return;

	ctx = ++ctx_counter;
	ctx_stack += ({ ctx });
	current_ctx = ctx;

	emit("action_submitted", me, 0, ([
		"command": cmd,
		"ctx": ctx,
		"actor": ob_id(me),
		"via": via,
	]));

	// 兜底（异常路径）；正常路径由 end_command() 同步收口，这条 call_out 是 no-op。
	call_out("end_ctx", 0, ctx);
}

// 命令同步栈的出口调用：命令一返回 ctx 立即归零，不再留到下一拍。
void end_command()
{
	int n, ctx;

	n = sizeof(ctx_stack);
	if (!n)
	{
		current_ctx = 0;
		return;
	}
	ctx = ctx_stack[n - 1];
	ctx_stack = (n <= 1) ? ({ }) : ctx_stack[0..n - 2];
	current_ctx = sizeof(ctx_stack) ? ctx_stack[sizeof(ctx_stack) - 1] : 0;
}

// 异常兜底：命令抛异常时 end_command 不会执行，下一拍把泄漏的 ctx 弹掉。
void end_ctx(int ctx)
{
	int i;

	if ((i = member_array(ctx, ctx_stack)) == -1) return;
	ctx_stack -= ({ ctx });
	current_ctx = sizeof(ctx_stack) ? ctx_stack[sizeof(ctx_stack) - 1] : 0;
}

// ---- 战斗归因（切片 2）：fight_id ---------------------------------------
// 心跳驱动的普攻不在命令栈上，ctx 永远归不到它（实测 73/73 attack ctx=0）。
// 所以另开一个正交维度 fight_id：一场战斗一个 id，生命周期 = fight_ob() 成功
// 注册对手 到 remove_enemy()/死亡/逃离。开/关都挂在原服真实的状态转移函数上，
// 不引入任何配置开关（原服没有自动攻击开关，心跳出手是规则本身）。
// key = 两个参与者 file_name 排序拼接，所以 kill_ob 双向各调一次 fight_ob 会
// 自然归到同一场。
string pair_key(object a, object b)
{
	string ka, kb;

	if (!objectp(a) || !objectp(b) || a == b) return 0;
	ka = file_name(a);
	kb = file_name(b);
	if (!stringp(ka) || !stringp(kb) || ka == kb) return 0;
	return (ka < kb) ? ka + "|" + kb : kb + "|" + ka;
}

// 只查不建：战斗事件只在已经开打的 pair 上带 fight_id，不靠猜。
int fight_id_for(object a, object b)
{
	string key;
	int id;

	key = pair_key(a, b);
	if (!key) return 0;
	id = fight_key_id[key];
	if (!intp(id) || id <= 0) return 0;
	if (time_ns() - fight_meta[id]["last_ns"] >= TAP_FIGHT_TTL_NS)
	{
		// 兜底：长时间无战斗事件（异常残留）。这里不 emit（正在 emit 内），只清账。
		map_delete(fight_key_id, key);
		map_delete(fight_meta, id);
		return 0;
	}
	fight_meta[id]["last_ns"] = time_ns();
	return id;
}

// fight_ob() 真正注册对手时调用；同一对重复注册只刷新时间，不重复开战。
int fight_start(object a, object b)
{
	string key;
	int id;

	if (!enabled || disabled) return 0;
	key = pair_key(a, b);
	if (!key) return 0;

	id = fight_key_id[key];
	if (intp(id) && id > 0)
	{
		if (time_ns() - fight_meta[id]["last_ns"] < TAP_FIGHT_TTL_NS)
		{
			fight_meta[id]["last_ns"] = time_ns();
			return id;
		}
		fight_end(id, "timeout");
	}

	id = ++fight_counter;
	fight_key_id[key] = id;
	fight_meta[id] = ([
		"key": key,
		"a_ref": file_name(a), "b_ref": file_name(b),
		"a_name": ob_short(a), "b_name": ob_short(b),
		"a_obj": a, "b_obj": b,
		"last_ns": time_ns(),
	]);
	emit("combat_start", a, b, ([
		"fight_id": id,
		"via": "fight_ob",
		"target_ref": file_name(b),
		"target_name": ob_short(b),
	]));
	return id;
}

// 按 id 收口并产出 combat_end；两边都已销毁时只清账、不上报。
void fight_end(int id, string reason)
{
	mapping m;
	object a, b;

	m = fight_meta[id];
	if (!mapp(m)) return;
	map_delete(fight_meta, id);
	if (stringp(m["key"])) map_delete(fight_key_id, m["key"]);

	a = m["a_obj"];
	b = m["b_obj"];
	if (!objectp(a)) a = b;
	if (!objectp(b)) b = a;
	if (!objectp(a)) return;
	emit("combat_end", a, b, ([
		"fight_id": id,
		"reason": reason,
		"a_ref": m["a_ref"], "b_ref": m["b_ref"],
		"a_name": m["a_name"], "b_name": m["b_name"],
	]));
}

// remove_enemy()：原服唯一的「少一个对手」状态转移（死亡清理、halt 停手、
// 跨房间/停战都走到这里）。
void fight_end_pair(object a, object b, string reason)
{
	string key;
	int id;

	if (!enabled || disabled) return;
	key = pair_key(a, b);
	if (!key) return;
	id = fight_key_id[key];
	if (intp(id) && id > 0)
		fight_end(id, reason);
}

// 角色离开房间（H6 move changed=1）即逃离：关掉涉及它的所有战斗。
// ponytail: 每个 move 事件遍历现有场次（同屏最多几个人），要更省再建 ref->ids 索引。
void fight_end_by_object(object who, string reason)
{
	string who_ref;
	mapping m;
	int id;

	if (!enabled || disabled || !objectp(who)) return;
	who_ref = file_name(who);
	if (!stringp(who_ref)) return;
	foreach (id in keys(fight_meta))
	{
		m = fight_meta[id];
		if (!mapp(m)) continue;
		if (m["a_ref"] == who_ref || m["b_ref"] == who_ref)
			fight_end(id, reason);
	}
}

// ---- H10 条件结束 ------------------------------------------------------
// clear_condition 的 cnd==0 分支会整体清空，必须在清理前把当时的 keys 逐个发
// effect_end（reason="all"）；单条分支只发 cnd（reason="cleared"）。
void end_conditions(object who, string cnd, string *names)
{
	string name;

	if (!enabled || disabled) return;
	if (!arrayp(names)) return;

	foreach (name in names)
	{
		if (stringp(cnd) && name != cnd) continue;
		emit("effect_end", who, 0, ([
			"name": name,
			"reason": stringp(cnd) ? "cleared" : "all",
		]));
	}
}

// hook 侧只传事实（字段值 / 来源 / 调用者），公共字段在这里补，避免每个钩子重复算。
void emit(string kind, object subject, object source, mapping payload)
{
	mapping p;
	mapping ev;
	int ev_ctx;
	int ev_fight;

	if (!enabled || disabled) return;
	if (!stringp(kind) || kind == "") return;
	if (!objectp(subject)) return;

	p = mapp(payload) ? payload : ([ ]);

	p["actor_name"] = ob_short(subject);
	p["ref"] = ob_file(subject);
	p["room_name"] = ob_room_name(subject);
	if (objectp(source))
	{
		p["source"] = ob_id(source);
		p["source_ref"] = ob_file(source);
		p["source_name"] = ob_short(source);
	}
	// H1/H2 的 caller 在钩子里取（那里 previous_object() 才是 receive_* 的调用者）；
	// H3 不传，由这里取（previous_object() = /adm/daemons/combatd）。tapd 内部
	// 调 emit（begin_command/end_conditions）时 previous_object() 是自己，给 0。
	if (!stringp(p["caller"]))
	{
		object prev = previous_object();
		p["caller"] = (objectp(prev) && prev != this_object()) ? base_name(prev) : 0;
	}

	// 只对带 field 的数值事件算实扣/溢出；触底时 after=-1，before 由钩子在扣减前给出。
	if (stringp(p["field"]) && intp(p["amount"]) && intp(p["before"]) && intp(p["after"]))
	{
		p["applied"] = p["before"] - p["after"];
		p["overkill"] = p["amount"] - p["applied"];
	}

	// ctx 的权威是命令同步栈：command_hook/force_me 里 begin/end 成对，命令一返回
	// 栈就被弹空，之后（心跳、call_out、下一拍）的事件自然是 0。不再叠加 TTL 或
	// query_verb() 判据——前者会截断长命令，后者在 kill 路径的命令栈深处已是 0。
	ev_ctx = current_ctx;

	// fight_id：显式给（combat_start/end）就用；否则按 参与者对 查当前战局。
	// 只有 source 是对象才查（move/effect 等无对手的事件恒为 0）。
	if (intp(p["fight_id"]) && p["fight_id"] > 0)
		ev_fight = p["fight_id"];
	else
		ev_fight = fight_id_for(subject, source);

	seq++;
	ev = ([
		"seq": seq,
		"ts": time_ns() / 1000000000.0,
		"kind": kind,
		"actor": ob_id(subject),
		"room": ob_room(subject),
		"ctx": ev_ctx,
		"fight_id": ev_fight,
		"payload": p,
	]);

	// 有界缓冲：满则丢最旧（FIFO）并计数，绝不阻塞、绝不扩容。
	if (sizeof(pending) >= TAP_MAX_BUF)
	{
		pending = pending[1..];
		dropped++;
		batch_dropped++;
	}
	pending += ({ ev });

	// 逃离：move 成功且换了房间，就在离开的瞬间把涉及该角色的战斗收口（原服
	// clean_up_enemy 要到下一拍才悄悄丢掉对手，这里当场关账）。
	if (kind == "move" && intp(p["changed"]) && p["changed"])
		fight_end_by_object(subject, "escaped");

	// ctx 事件（命令同步栈内产生）同步落盘：驱动 heartbeat interval=1000ms，
	// call_out(0) 每个周期只服务一次，命令刚产生的事件会被压到 0~1s 才写盘
	// （实测 P99≈968ms），过不了「事件延迟 P99<50ms」的验收。同步写一次约
	// 0.5ms，远小于 act 往返 156ms；无 ctx 的心跳事件仍走合批。
	if (ev_ctx)
		flush();
	else if (!flush_pending)
	{
		flush_pending = 1;
		call_out("flush", 0);
	}
}

void flush()
{
	string s, head;
	mixed *b, *chunk;
	int i, n, from, to, ns, t0;

	flush_pending = 0;
	if (disabled)
	{
		pending = ({ });
		return;
	}
	b = pending;
	pending = ({ });
	n = sizeof(b);
	if (!n) return;

	batch++;
	ns = time_ns();
	s = "";
	for (i = 0; i < n; i += TAP_MAX_BATCH)
	{
		chunk = b[i .. (i + TAP_MAX_BATCH - 1 < n - 1 ? i + TAP_MAX_BATCH - 1 : n - 1)];
		from = chunk[0]["seq"];
		to = chunk[sizeof(chunk) - 1]["seq"];
		head = sprintf("{\"v\":%d,\"batch\":%d,\"seq_from\":%d,\"seq_to\":%d,"
			"\"ts\":%.3f,\"flush_ns\":%d,\"write_us\":%d,\"err\":%d,"
			"\"dropped\":%d,\"events\":%s}\n",
			TAP_WIRE_VERSION, batch, from, to, ns / 1000000000.0, ns,
			write_us, err, batch_dropped, json_encode(chunk));
		s += head;
	}
	batch_dropped = 0;

	t0 = time_ns();
	// 本驱动上 write_file(file, str, 1) 是「覆盖」，2 参数才是「追加」
	// （mudlib 的 log_file 就用 2 参数累积日志）。所以这里不能带 flag。
	if (!write_file(TAP_FILE, s))
	{
		// 首次失败重试一次：boot 早期 SECURITY_D 未就绪时 valid_write 恒为 0
		// （实测前 3 秒内写入全返回 0），这类失败是瞬时的，不该直接永久降级。
		// 记一次日志再重试；仍失败才 disabled（连续失败），不静默。
		err++;
		write_retries++;
		catch(write_file(TAP_ERR_FILE, sprintf(
			"[%s] tapd: write_file(%s) failed, retry once (retries=%d)\n",
			ctime(time()), TAP_FILE, write_retries)));
		if (!write_file(TAP_FILE, s))
		{
			err++;
			disabled = 1;
			write_us = (time_ns() - t0) / 1000;
			catch(write_file(TAP_ERR_FILE, sprintf(
				"[%s] tapd: retry failed, tap disabled (file=%s)\n",
				ctime(time()), TAP_FILE)));
			return;
		}
	}
	write_us = (time_ns() - t0) / 1000;
}
