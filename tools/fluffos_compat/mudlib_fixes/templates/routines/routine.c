// /cmds/usr/routine.c
//
// Routine 通道：多路、可条件、有每拍预算、可审计的自动动作。
// 设计与上限见 kernel/evidence/ai_bridge/ROUTINE_CHANNEL.md。
//
// 本文件同时承担两个角色：
//   1) 玩家命令入口（routine list/add/set/del/on/off/show）——CRUD 只改玩家
//      存档里的 routines 字段，不直接执行任何动作；
//   2) routine 引擎（条件表达式编译/求值、审计日志）——由
//      clone/user/user.c 的 auto_routines() 每拍调用。
//
// 裁决一致性：动作执行永远走 clone/user/user.c 的 me->force_me()，与
// auto_cmd() 和真人输入同一条 command_hook/find_command 管线。本文件只做
// 数据与条件，不执行命令；也没有任何 AI 专属白名单。
//
// 条件表达式自己解析，只认白名单里的变量/谓词/运算符，绝不 evaluate 任意
// 字符串。压缩后的 AST 存在 routines 里，求值阶段不再解析字符串。

#include <ansi.h>
inherit F_CLEAN_UP;

#define ROUTINE_LOG_FILE  "/log/ai_routine.log"
#define ROUTINE_MAX       32      // 每人最多 routine 路数（与 user.c 一致）
#define ROUTINE_ACTS_MAX  64      // 每路最多动作数（与 user.c 一致）
#define ROUTINE_ID_MAX    16

void create() { seteuid(getuid()); }

// ------------------------------------------------------------------ 小工具

string routine_trim(string s)
{
	int i, j;

	if (! stringp(s)) return "";
	i = 0;
	j = strlen(s) - 1;
	while (i <= j && (s[i] == ' ' || s[i] == '\t' || s[i] == '\n' || s[i] == '\r')) i++;
	while (j >= i && (s[j] == ' ' || s[j] == '\t' || s[j] == '\n' || s[j] == '\r')) j--;
	if (j < i) return "";
	return s[i..j];
}

int routine_is_id(string s)
{
	int i, n, c;

	if (! stringp(s)) return 0;
	n = strlen(s);
	if (n < 1 || n > ROUTINE_ID_MAX) return 0;
	for (i = 0; i < n; i++)
	{
		c = s[i];
		if (c >= 'a' && c <= 'z') continue;
		if (c >= '0' && c <= '9') continue;
		if (c == '_') continue;
		return 0;   // 只允许小写字母/数字/下划线，避免大小写与空格歧义
	}
	return 1;
}

int routine_is_cmp(string op)
{
	return op == "<" || op == "<=" || op == ">" || op == ">=" ||
	       op == "==" || op == "!=";
}

int routine_is_numvar(string name)
{
	switch (name)
	{
	case "qi": case "jing": case "neili":
	case "qi_pct": case "jing_pct": case "neili_pct":
	case "idle_ticks": case "enemy_count":
		return 1;
	}
	return 0;
}

int routine_is_pred(string name)
{
	switch (name)
	{
	case "enemy_present": case "in_fight":
	case "busy": case "inv_full":
		return 1;
	}
	return 0;
}

// ------------------------------------------------------------------ 条件解析
// 文法（有限、确定、可静态校验）：
//   expr   := and ('||' and)*
//   and    := unary ('&&' unary)*
//   unary  := '!' unary | '(' expr ')' | atom
//   atom   := numvar op number | pred
//   numvar := qi|jing|neili|qi_pct|jing_pct|neili_pct|idle_ticks|enemy_count
//   pred   := enemy_present|in_fight|busy|inv_full
//   op     := < | <= | > | >= | == | !=

string *routine_tokenize(string s)
{
	string *out = ({});
	int i, j, n;

	n = strlen(s);
	i = 0;
	while (i < n)
	{
		if (s[i] == ' ' || s[i] == '\t') { i++; continue; }

		if (s[i] == '(' || s[i] == ')') { out += ({ s[i..i] }); i++; continue; }

		if (s[i] == '&' || s[i] == '|')
		{
			if (i + 1 < n && s[i + 1] == s[i])
			{
				out += ({ s[i..i + 1] });
				i += 2;
				continue;
			}
			return 0;   // 单个 & / | 不是合法运算符
		}

		if (s[i] == '<' || s[i] == '>' || s[i] == '=' || s[i] == '!')
		{
			if (i + 1 < n && s[i + 1] == '=')
			{
				out += ({ s[i..i + 1] });
				i += 2;
				continue;
			}
			if (s[i] == '=') return 0;   // 必须写 ==
			out += ({ s[i..i] });
			i++;
			continue;
		}

		if (s[i] >= '0' && s[i] <= '9')
		{
			j = i;
			while (j < n && s[j] >= '0' && s[j] <= '9') j++;
			out += ({ s[i..j - 1] });
			i = j;
			continue;
		}

		if ((s[i] >= 'a' && s[i] <= 'z') || s[i] == '_')
		{
			j = i;
			while (j < n && ((s[j] >= 'a' && s[j] <= 'z') ||
			       (s[j] >= '0' && s[j] <= '9') || s[j] == '_')) j++;
			out += ({ s[i..j - 1] });
			i = j;
			continue;
		}

		return 0;   // 白名单之外一律拒绝
	}
	return out;
}

static string *when_tokens;
static int when_pos;

mixed when_parse_or();
mixed when_parse_and();
mixed when_parse_unary();
mixed when_parse_atom();

mixed when_parse_atom()
{
	string name, op, num_s;
	int num;

	if (when_pos >= sizeof(when_tokens)) return 0;
	name = when_tokens[when_pos];
	if (! routine_is_numvar(name) && ! routine_is_pred(name)) return 0;
	when_pos++;

	if (routine_is_pred(name))
	{
		// 谓词本身是完整布尔项，后面不能再接比较
		if (when_pos < sizeof(when_tokens) && routine_is_cmp(when_tokens[when_pos]))
			return 0;
		return ({ "pred", name });
	}

	if (when_pos >= sizeof(when_tokens)) return 0;
	op = when_tokens[when_pos];
	if (! routine_is_cmp(op)) return 0;
	when_pos++;

	if (when_pos >= sizeof(when_tokens)) return 0;
	num_s = when_tokens[when_pos];
	num = atoi(num_s);
	if (sprintf("%d", num) != num_s) return 0;   // 只接受非负十进制整数
	when_pos++;
	return ({ "cmp", name, op, num });
}

mixed when_parse_unary()
{
	mixed node;

	if (when_pos >= sizeof(when_tokens)) return 0;
	if (when_tokens[when_pos] == "!")
	{
		when_pos++;
		node = when_parse_unary();
		if (! node) return 0;
		return ({ "not", node });
	}
	if (when_tokens[when_pos] == "(")
	{
		when_pos++;
		node = when_parse_or();
		if (! node) return 0;
		if (when_pos >= sizeof(when_tokens) || when_tokens[when_pos] != ")")
			return 0;
		when_pos++;
		return node;
	}
	return when_parse_atom();
}

mixed when_parse_and()
{
	mixed left, right;

	left = when_parse_unary();
	if (! left) return 0;
	while (when_pos < sizeof(when_tokens) && when_tokens[when_pos] == "&&")
	{
		when_pos++;
		right = when_parse_unary();
		if (! right) return 0;
		left = ({ "and", left, right });
	}
	return left;
}

mixed when_parse_or()
{
	mixed left, right;

	left = when_parse_and();
	if (! left) return 0;
	while (when_pos < sizeof(when_tokens) && when_tokens[when_pos] == "||")
	{
		when_pos++;
		right = when_parse_and();
		if (! right) return 0;
		left = ({ "or", left, right });
	}
	return left;
}

// 返回 ({ 1, ast }) 或 ({ 0, 原因 })。空表达式 / "*" 表示恒真，ast 为空数组。
mixed when_compile(string expr)
{
	mixed ast;

	expr = routine_trim(expr);
	if (! sizeof(expr) || expr == "*")
		return ({ 1, ({}) });

	when_tokens = routine_tokenize(expr);
	if (! arrayp(when_tokens) || ! sizeof(when_tokens))
		return ({ 0, "条件里有不支持的字符" });
	when_pos = 0;
	ast = when_parse_or();
	if (! ast)
		return ({ 0, "语法错误（只支持 num_var 比较、谓词、! && || 和括号）" });
	if (when_pos != sizeof(when_tokens))
		return ({ 0, "在 " + when_tokens[when_pos] + " 附近有多余内容" });
	return ({ 1, ast });
}

// ------------------------------------------------------------------ 条件求值
// 所有取值都来自玩家/环境的服务端对象状态，绝不读模型自报字段。

int when_var(object me, string name)
{
	int cur, max;

	switch (name)
	{
	case "qi": return (int) me->query("qi");
	case "jing": return (int) me->query("jing");
	case "neili": return (int) me->query("neili");
	case "qi_pct":
		cur = (int) me->query("qi");
		// 与 char.c:140 的脱战阈值同口径
		max = (int) me->query("max_qi") + (int) me->query("gain/max_qi");
		if (max <= 0) return 0;
		return cur * 100 / max;
	case "jing_pct":
		cur = (int) me->query("jing");
		max = (int) me->query("max_jing");
		if (max <= 0) return 0;
		return cur * 100 / max;
	case "neili_pct":
		cur = (int) me->query("neili");
		max = (int) me->query("max_neili");
		if (max <= 0) return 0;
		return cur * 100 / max;
	case "idle_ticks":
		// 无 socket 输入的秒数；心跳 1000ms（config）时 1 秒 = 1 拍。
		// ponytail: 直接复用驱动 efun，不自己维护拍计数；换心跳周期时口径会变。
		return query_idle(me);
	case "enemy_count":
		return sizeof(me->query_enemy());
	}
	return 0;
}

int when_pred(object me, string name)
{
	switch (name)
	{
	case "enemy_present": return sizeof(me->query_enemy()) > 0;
	case "in_fight":      return me->is_fighting();
	case "busy":          return me->is_busy();
	case "inv_full":      return me->over_encumbranced();
	}
	return 0;
}

int when_eval(object me, mixed node)
{
	int v;

	if (! arrayp(node) || ! sizeof(node)) return 1;   // 空 AST = 恒真
	switch ((string) node[0])
	{
	case "and":
		if (! when_eval(me, node[1])) return 0;
		return when_eval(me, node[2]);
	case "or":
		if (when_eval(me, node[1])) return 1;
		return when_eval(me, node[2]);
	case "not":
		return ! when_eval(me, node[1]);
	case "pred":
		return when_pred(me, (string) node[1]);
	case "cmp":
		v = when_var(me, (string) node[1]);
		if (node[2] == "<")  return v <  (int) node[3];
		if (node[2] == "<=") return v <= (int) node[3];
		if (node[2] == ">")  return v >  (int) node[3];
		if (node[2] == ">=") return v >= (int) node[3];
		if (node[2] == "==") return v == (int) node[3];
		if (node[2] == "!=") return v != (int) node[3];
		return 0;
	}
	return 0;   // 未知节点一律视为不满足；存档被手改也安全
}

// ------------------------------------------------------------------ 审计

int routine_log(string text)
{
	text = replace_string(text, "\n", " ");
	text = replace_string(text, "\r", " ");
	return write_file(ROUTINE_LOG_FILE, sprintf("%s %s\n", ctime(time()), text));
}

// ------------------------------------------------------------------ CRUD

int routine_index(mixed *list, string id)
{
	int i;

	for (i = 0; i < sizeof(list); i++)
		if (mapp(list[i]) && list[i]["id"] == id)
			return i;
	return -1;
}

mapping routine_find(mixed *list, string id)
{
	int i;

	i = routine_index(list, id);
	return i < 0 ? 0 : list[i];
}

// 配置变化后清掉运行时状态（next/cur/fail），下一拍按新配置重新开始。
void routine_reset_state(object me, string id)
{
	mapping st;

	st = me->query_temp("routine_state");
	if (mapp(st)) map_delete(st, id);
}

int routine_fail_of(object me, string id)
{
	mapping st;

	st = me->query_temp("routine_state");
	if (mapp(st) && mapp(st[id]) && intp(st[id]["fail"]))
		return st[id]["fail"];
	return 0;
}

int show_list(object me, mixed *list)
{
	string out;
	mapping r;
	int i, n;

	n = arrayp(list) ? sizeof(list) : 0;
	out = "【Routine】" + (n ? sprintf("共 %d 路（上限 %d）\n", n, ROUTINE_MAX)
		: "还没有 routine\n");
	for (i = 0; i < n && i < ROUTINE_MAX; i++)
	{
		r = list[i];
		if (! mapp(r)) continue;
		out += sprintf("  %-2d %-16s %-4s 间隔%-3d 动作%-2d 失败%d 条件=%s\n",
			i + 1,
			stringp(r["id"]) ? r["id"] : "?",
			intp(r["enabled"]) && r["enabled"] ? "on" : "off",
			intp(r["interval"]) ? r["interval"] : 0,
			arrayp(r["acts"]) ? sizeof(r["acts"]) : 0,
			routine_fail_of(me, stringp(r["id"]) ? r["id"] : ""),
			stringp(r["when"]) && sizeof(r["when"]) ? r["when"] : "*");
	}
	out += "用法：routine add <id> <间隔拍> <条件|*> -- <动作1>;<动作2>...\n"
		+ "      routine set <id> <间隔拍> <条件|*> -- <动作1>;...\n"
		+ "      routine del|on|off <id>；routine show <id>；routine list\n"
		+ "条件白名单：qi/jing/neili、qi_pct/jing_pct/neili_pct、idle_ticks、\n"
		+ "  enemy_count 与 < <= > >= == != 比较；谓词 enemy_present/in_fight/\n"
		+ "  busy/inv_full 可单独使用；整体可用 ! && || 与括号组合。\n"
		+ "  例：qi_pct<30 && enemy_present\n";
	write(out);
	return 1;
}

int show_one(object me, mapping r)
{
	string *acts;
	string rid;
	int i;

	rid = stringp(r["id"]) ? r["id"] : "?";
	write(sprintf("【Routine】%s  %s  间隔 %d 拍  失败 %d\n",
		rid,
		intp(r["enabled"]) && r["enabled"] ? "on" : "off",
		intp(r["interval"]) ? r["interval"] : 0,
		routine_fail_of(me, rid)));
	write("条件：" + (stringp(r["when"]) && sizeof(r["when"]) ? r["when"] : "*（恒真）") + "\n");
	acts = arrayp(r["acts"]) ? r["acts"] : ({});
	for (i = 0; i < sizeof(acts); i++)
		write(sprintf("  %2d. %s\n", i + 1, acts[i]));
	return 1;
}

int main(object me, string arg)
{
	string *tok, sub, rest, head, acts_s, when_s, id_;
	string *acts;
	mixed *list, comp;
	mapping r;
	int i, j, interval, pos;

	if (! objectp(me)) return 0;
	list = me->query("routines");
	if (! arrayp(list)) list = ({});

	tok = explode(stringp(arg) ? arg : "", " ") - ({ "" });
	if (! sizeof(tok)) return show_list(me, list);
	sub = tok[0];

	if (sub == "list" || sub == "ls" || sub == "help")
		return show_list(me, list);

	if (sub == "add" || sub == "set")
	{
		rest = routine_trim(stringp(arg) ? arg[strlen(sub)..] : "");
		pos = strsrch(rest, "--");
		if (pos < 0)
		{
			write("【Routine】缺少分隔符 --。格式：routine " + sub +
				" <id> <间隔拍> <条件|*> -- <动作1>;<动作2>...\n");
			return 1;
		}
		head = pos > 0 ? routine_trim(rest[0..pos - 1]) : "";
		acts_s = routine_trim(rest[pos + 2..]);
		tok = explode(head, " ") - ({ "" });
		if (sizeof(tok) < 2)
		{
			write("【Routine】缺少 id 或间隔拍。\n");
			return 1;
		}
		id_ = tok[0];
		interval = atoi(tok[1]);
		when_s = sizeof(tok) > 2 ? implode(tok[2..], " ") : "";
		if (! routine_is_id(id_))
		{
			write(sprintf("【Routine】id 只能用小写字母/数字/下划线，1-%d 个字符。\n",
				ROUTINE_ID_MAX));
			return 1;
		}
		if (interval < 1 || interval > 3600)
		{
			write("【Routine】间隔必须是 1-3600 拍。\n");
			return 1;
		}

		comp = when_compile(when_s);
		if (! comp[0])
		{
			write("【Routine】条件不合法：" + comp[1] + "\n");
			return 1;
		}

		acts = explode(acts_s, ";") - ({ "" });
		for (j = 0; j < sizeof(acts); j++) acts[j] = routine_trim(acts[j]);
		acts = acts - ({ "" });
		if (! sizeof(acts))
		{
			write("【Routine】至少要有 1 个动作。\n");
			return 1;
		}
		if (sizeof(acts) > ROUTINE_ACTS_MAX)
		{
			write(sprintf("【Routine】动作最多 %d 个（给了 %d 个）。\n",
				ROUTINE_ACTS_MAX, sizeof(acts)));
			return 1;
		}

		i = routine_index(list, id_);
		if (sub == "add" && i >= 0)
		{
			write("【Routine】id 已存在：" + id_ + "（要改请用 routine set）\n");
			return 1;
		}
		if (sub == "add" && sizeof(list) >= ROUTINE_MAX)
		{
			write(sprintf("【Routine】最多 %d 路 routine。\n", ROUTINE_MAX));
			return 1;
		}
		if (sub == "set" && i < 0)
		{
			write("【Routine】没有这个 routine：" + id_ + "\n");
			return 1;
		}

		if (i < 0)
		{
			r = ([ "id": id_, "interval": interval,
			       "when": sizeof(when_s) ? when_s : "*", "ast": comp[1],
			       "acts": acts, "enabled": 1 ]);
			list += ({ r });
		}
		else
		{
			r = list[i];
			r["interval"] = interval;
			r["when"] = sizeof(when_s) ? when_s : "*";
			r["ast"] = comp[1];
			r["acts"] = acts;
			r["enabled"] = 1;   // 重新配置视为重新启用
			list[i] = r;
		}
		me->set("routines", list);
		routine_reset_state(me, id_);
		catch(me->save());
		routine_log(sprintf("actor=%s event=%s routine=%s interval=%d acts=%d when=%s",
			me->query("id"), sub, id_, interval, sizeof(acts), r["when"]));
		write(sprintf("【Routine】%s %d 条动作，间隔 %d 拍，条件：%s。已写入存档。\n",
			sub == "add" ? "已添加" : "已更新", sizeof(acts), interval, r["when"]));
		return 1;
	}

	if (sub == "del" || sub == "delete" || sub == "remove")
	{
		mixed *nl = ({});

		if (sizeof(tok) < 2)
		{
			write("【Routine】用法：routine del <id>\n");
			return 1;
		}
		id_ = tok[1];
		i = routine_index(list, id_);
		if (i < 0)
		{
			write("【Routine】没有这个 routine：" + id_ + "\n");
			return 1;
		}
		for (j = 0; j < sizeof(list); j++)
			if (j != i) nl += ({ list[j] });
		me->set("routines", nl);
		routine_reset_state(me, id_);
		catch(me->save());
		routine_log(sprintf("actor=%s event=del routine=%s", me->query("id"), id_));
		write("【Routine】已删除：" + id_ + "\n");
		return 1;
	}

	if (sub == "on" || sub == "off")
	{
		if (sizeof(tok) < 2)
		{
			write("【Routine】用法：routine " + sub + " <id>\n");
			return 1;
		}
		id_ = tok[1];
		i = routine_index(list, id_);
		if (i < 0)
		{
			write("【Routine】没有这个 routine：" + id_ + "\n");
			return 1;
		}
		r = list[i];
		r["enabled"] = (sub == "on") ? 1 : 0;
		list[i] = r;
		me->set("routines", list);
		routine_reset_state(me, id_);
		catch(me->save());
		routine_log(sprintf("actor=%s event=%s routine=%s",
			me->query("id"), sub, id_));
		write("【Routine】" + id_ + " 已" + (sub == "on" ? "启用" : "停用") + "。\n");
		return 1;
	}

	if (sub == "show")
	{
		if (sizeof(tok) < 2)
		{
			write("【Routine】用法：routine show <id>\n");
			return 1;
		}
		r = routine_find(list, tok[1]);
		if (! r)
		{
			write("【Routine】没有这个 routine：" + tok[1] + "\n");
			return 1;
		}
		return show_one(me, r);
	}

	return show_list(me, list);
}
