// /cmds/usr/ai.c
// AI 玩家面板（阶段 1：只读状态快照 + 管理日志）。
//
// 数据流方向与本仓库的 docs/EVENT_TAP_SPEC.md 相反：
//   事件 tap：LPC --写--> /log/tap.jsonl --读--> Python
//   本命令  ：Python --写--> /data/ai_panel/status.json --读--> LPC
// 两边共用一份契约版本号（schema_version），见
// zfxx_next/docs/AI_PLAYER_EXPERIENCE.md §4 与
// zfxx_next/tools/ai_bridge/ai_status.py。
//
// 本命令只读状态文件，从不回写。管理动作（start/pause/stop/takeover）只往
// /log/ai_manage.log 追加一行，由 Python 侧（阶段 2 的 AI 运行时）消费并改写
// 状态文件——阶段 1 没有 AI 运行时，所以动作"记录成功"而不是"已生效"，命令
// 文案必须对玩家诚实。
//
// 归属校验在 LPC 侧完成：只渲染 owner == 当前玩家 id 的条目。
// 所有公共可见处一律带【AI】标记，绝不伪装真人。

#include <ansi.h>
inherit F_CLEAN_UP;

#define AI_STATE_FILE   "/data/ai_panel/status.json"
#define AI_LOG_FILE     "/log/ai_manage.log"
#define AI_SCHEMA       1
#define AI_PER_PAGE     10
#define AI_BAR_MAX      4      // 012 一行最多几条进度条，再多会挤成一团

void create() { seteuid(getuid()); }

// ------------------------------------------------------------------ 数据层

// 廉价结构预检：首尾必须是 { }。目的是不让「截断」这类最常见损坏去喂
// json_decode()——本 mudlib 的 error_handler（adm/single/master.c:305-315）
// 会把被 catch 的错误连同调用栈回显给玩家，能避一次就避一次。
int json_looks_complete(string raw)
{
	int n, i;

	n = sizeof(raw);
	if (! n) return 0;
	i = 0;
	while (i < n && (raw[i] == ' ' || raw[i] == '\n' || raw[i] == '\r' || raw[i] == '\t'))
		i++;
	if (i >= n || raw[i] != '{') return 0;
	i = n - 1;
	while (i >= 0 && (raw[i] == ' ' || raw[i] == '\n' || raw[i] == '\r' || raw[i] == '\t'))
		i--;
	if (i < 0 || raw[i] != '}') return 0;
	return 1;
}

// 返回 ({ 1, mapping 状态 }) 或 ({ 0, string 原因 })。
// 文件缺失/为空/JSON 损坏/schema 不符都必须给出可读原因，绝不静默空白。
mixed load_state()
{
	string raw, cerr;
	mixed data;

	raw = read_file(AI_STATE_FILE);
	if (! stringp(raw) || ! sizeof(raw))
		return ({ 0, "状态文件不存在或为空：" + AI_STATE_FILE +
			"（Python 侧 ai_status.py 尚未写入，本命令不会凭空造数据）" });

	if (! json_looks_complete(raw))
		return ({ 0, "状态文件损坏（不是完整的 JSON 对象，可能被截断）：" + AI_STATE_FILE });

	cerr = 0;
	data = 0;
	cerr = catch(data = json_decode(raw));
	if (cerr)
		return ({ 0, "状态文件损坏（JSON 解析失败）：" + AI_STATE_FILE });
	if (! mapp(data))
		return ({ 0, "状态文件格式错误：顶层不是 JSON 对象" });
	if (! intp(data["schema_version"]))
		return ({ 0, "状态文件缺少 schema_version 字段" });
	if (data["schema_version"] != AI_SCHEMA)
		return ({ 0, sprintf("状态文件 schema_version=%d 不受支持（本命令只认 %d）",
			data["schema_version"], AI_SCHEMA) });
	if (! arrayp(data["players"]))
		return ({ 0, "状态文件缺少 players 数组" });
	return ({ 1, data });
}

// 严格按 owner 过滤。owner 为空或条目缺 owner 的一律不显示。
mapping *owned_players(mapping data, string owner)
{
	mapping *out = ({});
	mapping p;
	int i;

	if (! stringp(owner) || ! sizeof(owner)) return out;
	for (i = 0; i < sizeof(data["players"]); i++)
	{
		p = data["players"][i];
		if (! mapp(p)) continue;
		if (! stringp(p["owner"]) || p["owner"] != owner) continue;
		if (! stringp(p["name"]) || ! sizeof(p["name"])) continue;
		out += ({ p });
	}
	return out;
}

// 名字或 ai_id 都能定位；允许省略【AI】前缀。
mapping find_ai(mapping *list, string key)
{
	mapping p;
	string bare;
	int i;

	if (! stringp(key)) return 0;
	for (i = 0; i < sizeof(list); i++)
	{
		p = list[i];
		if (p["ai_id"] == key || p["name"] == key) return p;
		bare = replace_string(p["name"], "【AI】", "");
		if (bare == key) return p;
	}
	return 0;
}

// ------------------------------------------------------------------ 小工具

string ai_label(mapping p)
{
	string name = p["name"];

	// 标记在展示层兜底：即使写入方漏了前缀，玩家看到的也一定是【AI】。
	if (strsrch(name, "【AI】") != 0) name = "【AI】" + name;
	return name;
}

string short_label(mapping p)
{
	return replace_string(ai_label(p), "【AI】", "");
}

string state_lamp(string state)
{
	switch (state)
	{
	case "online":  return HIG "●在线" NOR;
	case "paused":  return HIY "●暂停" NOR;
	case "blocked": return HIR "●受阻" NOR;
	case "offline": return WHT "○离线" NOR;
	}
	return WHT "○未知" NOR;
}

int pct_of(mapping p)
{
	int value;

	if (mapp(p["progress"]) && intp(p["progress"]["percent"]))
		value = p["progress"]["percent"];
	else if (mapp(p["goal"]) && intp(p["goal"]["target"]) && p["goal"]["target"] > 0
		&& intp(p["goal"]["current"]))
		value = p["goal"]["current"] * 100 / p["goal"]["target"];
	else
		value = 0;

	if (value < 0) value = 0;
	if (value > 100) value = 100;
	return value;
}

string bar_color(int pct)
{
	if (pct >= 100) return "#9900CC00";
	return "#99FF0000";
}

string goal_line(mapping p)
{
	mapping g = p["goal"];

	if (! mapp(g) || ! stringp(g["text"]) || ! sizeof(g["text"]))
		return "（未设定目标）";
	if (intp(g["target"]) && g["target"] > 0 && intp(g["current"]))
		return sprintf("%s（%d/%d %s）", g["text"], g["current"], g["target"],
			stringp(g["unit"]) ? g["unit"] : "");
	return g["text"];
}

string progress_line(mapping p)
{
	mapping pr = p["progress"];
	int pct = pct_of(p);

	if (mapp(pr) && stringp(pr["label"]) && sizeof(pr["label"]))
		return sprintf("%d%% · %s", pct, pr["label"]);
	return sprintf("%d%%", pct);
}

string activity_lines(mapping p, int limit)
{
	string *out = ({});
	mapping *acts = p["recent_activity"];
	mapping a;
	int i, n;

	if (! arrayp(acts)) return "";
	n = sizeof(acts);
	if (n > limit) n = limit;
	for (i = 0; i < n; i++)
	{
		a = acts[i];
		if (! mapp(a)) continue;
		out += ({ sprintf("  %s  %s",
			stringp(a["at"]) ? a["at"] : "--:--",
			stringp(a["text"]) ? a["text"] : "（无描述）") });
	}
	if (! sizeof(out)) return "  暂无活动记录";
	return implode(out, ZJBR);
}

string last_activity_at(mapping p)
{
	mapping *acts = p["recent_activity"];

	if (arrayp(acts) && sizeof(acts) && mapp(acts[0]) && stringp(acts[0]["at"]))
		return acts[0]["at"];
	return "—";
}

string reward_text(mapping c)
{
	string *parts = ({});
	mapping r = c["rewards"];

	if (! mapp(r)) return "产出未记录";
	if (intp(r["exp"]) && r["exp"] > 0) parts += ({ sprintf("经验+%d", r["exp"]) });
	if (intp(r["potential"]) && r["potential"] > 0) parts += ({ sprintf("潜能+%d", r["potential"]) });
	if (intp(r["level"]) && r["level"] > 0) parts += ({ sprintf("等级+%d", r["level"]) });
	if (! sizeof(parts)) return "产出未记录";
	return implode(parts, " ");
}

int page_count(int total, int per_page)
{
	if (total <= 0) return 1;
	return (total + per_page - 1) / per_page;
}

// ------------------------------------------------------------------ 帧拼装

// 012 面板条：一条 AI 一条进度条，点击回到该 AI 的实时视图。
string bars_frame(mapping *list)
{
	string *items = ({});
	mapping p;
	int i, n;

	for (i = 0; i < sizeof(list) && n < AI_BAR_MAX; i++)
	{
		p = list[i];
		items += ({ sprintf("%s %d%%:%d/100:%s:ai %s",
			short_label(p), pct_of(p), pct_of(p), bar_color(pct_of(p)),
			(string)p["ai_id"]) });
		n++;
	}
	if (! sizeof(items)) return 0;
	return ZJHPTXT + ZJMENUF(sizeof(items), sizeof(items), 25, 40)
		+ implode(items, "║");
}

string actions_008(mapping *pairs)
{
	int i;
	string str;

	if (! sizeof(pairs)) return 0;
	str = ZJOBACTS + ZJMENUF(1, 4, 10, 32);
	for (i = 0; i < sizeof(pairs); i++)
	{
		if (i) str += ZJSEP;
		str += pairs[i]["label"] + ":" + pairs[i]["command"];
	}
	return str;
}

// 009 每项自带尾随 $zj#（cmds/std/look.c:1126 getact 的原样边界）。
string actions_009(mapping *pairs)
{
	int i, cols;
	string str;

	if (! sizeof(pairs)) return 0;
	// ZJMENUF 是未加括号的宏（$r,w,h,s#），参数里带 > ?: 会被展开成
	// "..."+n > 2 ? ... 这种 string vs int 比较，所以先算好再传。
	cols = sizeof(pairs) > 2 ? 3 : 2;
	str = ZJOBACTS2 + ZJMENUF(cols, 4, 10, 32);
	for (i = 0; i < sizeof(pairs); i++)
		str += pairs[i]["label"] + ":" + pairs[i]["command"] + ZJSEP;
	return str;
}

mapping pair(string label, string command)
{
	return ([ "label": label, "command": command ]);
}

void emit(mixed seven, mixed twelve, mixed eight, mixed nine)
{
	if (stringp(seven) && sizeof(seven)) write(seven + "\n");
	if (stringp(twelve) && sizeof(twelve)) write(twelve + "\n");
	if (stringp(eight) && sizeof(eight)) write(eight + "\n");
	if (stringp(nine) && sizeof(nine)) write(nine + "\n");
}

// ------------------------------------------------------------------ 视图

int show_overview(object me, mapping data, mapping *list, string owner)
{
	string str, *blocks = ({});
	mapping p, *pairs;
	int i;

	if (! sizeof(list))
	{
		str = ZJOBLONG + HIW "【AI】我的 AI 名册" NOR
			+ ZJBR + "本账号（" + HIC + owner + NOR + "）名下没有 AI。"
			+ ZJBR + "归属校验在服务端完成：别人的 AI 不会出现在这里。"
			+ ZJBR + "快照生成于 " + (stringp(data["generated_at"]) ? data["generated_at"] : "未知时间");
		emit(str, 0, 0, 0);
		return 1;
	}

	blocks += ({ HIW "【AI】我的 AI 名册" NOR });
	blocks += ({ sprintf("名下 %d 个 AI · 快照生成于 %s", sizeof(list),
		stringp(data["generated_at"]) ? data["generated_at"] : "未知时间") });

	pairs = ({});
	for (i = 0; i < sizeof(list); i++)
	{
		p = list[i];
		blocks += ({ "───────────────────────" });
		blocks += ({ sprintf("%s  %s  Lv.%d", ai_label(p), state_lamp(p["state"]),
			intp(p["level"]) ? p["level"] : 0) });
		blocks += ({ "目标：" + goal_line(p) });
		blocks += ({ "进度：" + progress_line(p) });
		blocks += ({ sprintf("今日完成 %d 项 · 最近活动 %s",
			intp(p["completions_today"]) ? p["completions_today"] : 0,
			last_activity_at(p)) });
		pairs += ({ pair("查看 " + short_label(p), "ai " + (string)p["ai_id"]) });
	}

	emit(ZJOBLONG + implode(blocks, ZJBR), bars_frame(list), actions_008(pairs), 0);
	return 1;
}

int show_detail(object me, mapping p, string owner)
{
	string *blocks = ({});
	mapping *pairs = ({});

	blocks += ({ sprintf("%s  %s  Lv.%d", ai_label(p), state_lamp(p["state"]),
		intp(p["level"]) ? p["level"] : 0) });
	blocks += ({ "───────────────────────" });
	blocks += ({ "当前目标：" + goal_line(p) });
	blocks += ({ "进度：" + progress_line(p) });
	blocks += ({ "── 最近活动（倒序）──" });
	blocks += ({ activity_lines(p, 10) });
	blocks += ({ "── 下一步自述 ──" });
	blocks += ({ stringp(p["next_step"]) && sizeof(p["next_step"]) ? p["next_step"] : "（AI 尚未给出下一步自述）" });

	// 查看视图只放"看"，不放 start/pause/stop/takeover（查看与操控分离）。
	pairs += ({ pair("完成记录", "ai " + (string)p["ai_id"] + " done") });
	pairs += ({ pair("成就墙", "ai " + (string)p["ai_id"] + " ach") });
	pairs += ({ pair("管理", "ai " + (string)p["ai_id"] + " manage") });
	pairs += ({ pair("返回名册", "ai") });

	emit(ZJOBLONG + implode(blocks, ZJBR), bars_frame(({ p })),
		actions_008(pairs), 0);
	return 1;
}

int show_manage(object me, mapping p, string owner)
{
	string *blocks = ({});
	mapping *pairs = ({});
	string id = (string)p["ai_id"];

	blocks += ({ sprintf("【管理】%s  %s  Lv.%d", ai_label(p), state_lamp(p["state"]),
		intp(p["level"]) ? p["level"] : 0) });
	blocks += ({ "───────────────────────" });
	blocks += ({ "当前目标：" + goal_line(p) });
	blocks += ({ "进度：" + progress_line(p) });
	blocks += ({ HIR "管理动作只写日志，由 AI 运行时（阶段 2）生效；本阶段不会立刻改变快照。" NOR });

	pairs += ({ pair("开始", "ai " + id + " start") });
	pairs += ({ pair("暂停", "ai " + id + " pause") });
	pairs += ({ pair("停止", "ai " + id + " stop") });
	pairs += ({ pair("接管", "ai " + id + " takeover") });
	pairs += ({ pair("返回实时", "ai " + id) });

	emit(ZJOBLONG + implode(blocks, ZJBR), bars_frame(({ p })),
		actions_008(pairs), 0);
	return 1;
}

int show_done(object me, mapping p, int page)
{
	string *blocks = ({});
	mapping *completions = p["completions"];
	mapping c, *pairs = ({});
	int i, from, to, pages, total;
	string id = (string)p["ai_id"];

	blocks += ({ sprintf("%s  ·  完成记录", ai_label(p)) });
	blocks += ({ "───────────────────────" });

	total = arrayp(completions) ? sizeof(completions) : 0;
	pages = page_count(total, AI_PER_PAGE);
	if (page < 1) page = 1;
	if (page > pages) page = pages;

	blocks += ({ sprintf("共 %d 条 · 第 %d/%d 页（每页 %d 条，时间倒序）",
		total, page, pages, AI_PER_PAGE) });

	if (! total)
	{
		blocks += ({ "暂无完成记录。" });
	}
	else
	{
		from = (page - 1) * AI_PER_PAGE;
		to = from + AI_PER_PAGE;
		if (to > total) to = total;
		for (i = from; i < to; i++)
		{
			c = completions[i];
			if (! mapp(c)) continue;
			blocks += ({ "───────────────────────" });
			blocks += ({ sprintf("%s  %s",
				stringp(c["at"]) ? c["at"] : "--:--",
				stringp(c["goal"]) ? c["goal"] : "（目标未记录）") });
			blocks += ({ sprintf("耗时 %d 分钟 · 产出：%s",
				intp(c["duration_minutes"]) ? c["duration_minutes"] : 0,
				reward_text(c)) });
			if (stringp(c["output"]) && sizeof(c["output"]))
				blocks += ({ "结果：" + c["output"] });
		}
	}

	pairs += ({ pair("返回实时", "ai " + id) });
	pairs += ({ pair("成就墙", "ai " + id + " ach") });
	if (page > 1) pairs += ({ pair("上一页", "ai " + id + " done " + (page - 1)) });
	if (page < pages) pairs += ({ pair("下一页", "ai " + id + " done " + (page + 1)) });

	emit(ZJOBLONG + implode(blocks, ZJBR), 0, 0, actions_009(pairs));
	return 1;
}

int show_ach(object me, mapping p)
{
	string *blocks = ({});
	mapping *ach = p["achievements"];
	mapping a, *pairs = ({});
	int i, n;
	string id = (string)p["ai_id"];

	blocks += ({ sprintf("%s  ·  成就墙", ai_label(p)) });
	blocks += ({ "───────────────────────" });

	n = arrayp(ach) ? sizeof(ach) : 0;
	if (! n)
	{
		blocks += ({ "还没有解锁任何成就。" });
	}
	else
	{
		blocks += ({ sprintf("已解锁 %d 项（★ = 里程碑）", n) });
		for (i = 0; i < n; i++)
		{
			a = ach[i];
			if (! mapp(a)) continue;
			blocks += ({ "───────────────────────" });
			blocks += ({ sprintf("★ %s  首次达成 %s",
				stringp(a["title"]) ? a["title"] : (stringp(a["id"]) ? a["id"] : "未命名成就"),
				stringp(a["first_at"]) ? a["first_at"] : "时间未知") });
			if (stringp(a["desc"]) && sizeof(a["desc"]))
				blocks += ({ "  " + a["desc"] });
		}
	}

	pairs += ({ pair("返回实时", "ai " + id) });
	pairs += ({ pair("完成记录", "ai " + id + " done") });
	pairs += ({ pair("返回名册", "ai") });

	emit(ZJOBLONG + implode(blocks, ZJBR), 0, 0, actions_009(pairs));
	return 1;
}

int show_usage(object me, mapping *list, string owner)
{
	string str;

	str = ZJOBLONG + HIW "【AI】命令格式" NOR
		+ ZJBR + "ai                    我的 AI 名册"
		+ ZJBR + "ai <名字>             实时：目标、进度、最近活动、下一步自述"
		+ ZJBR + "ai <名字> done [页]   完成记录（分页）"
		+ ZJBR + "ai <名字> ach         成就墙"
		+ ZJBR + "ai <名字> manage      管理视图（开始/暂停/停止/接管）"
		+ ZJBR + "ai <名字> start|pause|stop|takeover   管理动作（写日志）"
		+ ZJBR + "───────────────────────"
		+ ZJBR + sprintf("本账号（%s）名下 %d 个 AI。", owner, sizeof(list));
	write(str + "\n");
	return 1;
}

int show_missing(object me, string key, mapping *list, string owner)
{
	string str, *names = ({});
	int i;

	for (i = 0; i < sizeof(list); i++) names += ({ short_label(list[i]) });
	str = ZJOBLONG + HIR "【AI】找不到这个 AI" NOR
		+ ZJBR + "你输入的：" + key
		+ ZJBR + "本账号（" + HIC + owner + NOR + "）名下只有："
		+ ZJBR + (sizeof(names) ? implode(names, "、") : "（一个都没有）")
		+ ZJBR + "归属校验在服务端完成，其他玩家的 AI 一律不在这里列出。";
	write(str + "\n");
	return 1;
}

// ------------------------------------------------------------------ 管理动作

int do_manage(object me, mapping p, string action, string owner)
{
	string line, *labels = ({ "start", "pause", "stop", "takeover" });

	if (member_array(action, labels) == -1) return 0;
	line = sprintf("%s action=%s ai=%s owner=%s\n",
		ctime(time()), action, (string)p["ai_id"], owner);
	if (! write_file(AI_LOG_FILE, line))
	{
		write(HIR "【AI】管理日志写入失败：" AI_LOG_FILE NOR "\n");
		return 1;
	}
	write(sprintf(HIG "【AI】已记录 %s 请求（%s）" NOR "\n", action, ai_label(p)));
	write(sprintf("  %s\n", "动作已写入 " AI_LOG_FILE "，由 AI 运行时（阶段 2）消费生效。"));
	write("  阶段 1 没有 AI 运行时，所以快照里的状态不会立刻变化——这是如实反馈，不是失败。\n");
	return show_manage(me, p, owner);
}

// ------------------------------------------------------------------ 入口

int main(object me, string arg)
{
	string k1, k2, k3, owner;
	mixed loaded;
	mapping data, *list, p;
	string *tokens;
	int page;

	if (! objectp(me)) return 0;
	owner = (string)me->query("id");

	loaded = load_state();
	if (! loaded[0])
	{
		write(HIR "【AI】" + (string)loaded[1] + NOR "\n");
		return 1;
	}
	data = loaded[1];
	list = owned_players(data, owner);

	if (! stringp(arg) || ! sizeof(arg))
		return show_overview(me, data, list, owner);

	// 不用 sscanf("%s %s %s")：本 mudlib 的 sscanf 在实参少于格式段时
	// 是「全有或全无」，单/双 token 会整段落到 0（实测 ai <名字> 退化成
	// 找不到）。explode 分词是确定的。
	tokens = explode(arg, " ") - ({ "" });
	if (! sizeof(tokens))
		return show_overview(me, data, list, owner);
	k1 = tokens[0];
	k2 = sizeof(tokens) > 1 ? tokens[1] : 0;
	k3 = sizeof(tokens) > 2 ? tokens[2] : 0;

	if (! stringp(k2) || ! sizeof(k2))
	{
		p = find_ai(list, k1);
		if (! p) return show_missing(me, k1, list, owner);
		return show_detail(me, p, owner);
	}

	if (k2 == "start" || k2 == "pause" || k2 == "stop" || k2 == "takeover")
	{
		p = find_ai(list, k1);
		if (! p) return show_missing(me, k1, list, owner);
		return do_manage(me, p, k2, owner);
	}

	p = find_ai(list, k1);
	if (! p) return show_missing(me, k1, list, owner);

	if (k2 == "manage") return show_manage(me, p, owner);
	if (k2 == "done")
	{
		page = 1;
		if (stringp(k3) && sizeof(k3)) page = atoi(k3);
		return show_done(me, p, page);
	}
	if (k2 == "ach") return show_ach(me, p);

	return show_usage(me, list, owner);
}
