"""缺失的中毒/影响类条件程序，以及 xuanming_poison 的接口错配。

来源：kernel/evidence/gap_closure/03_damage_hooks.md 的 B1–B8（9 条 B 类里的 8 条；
B9 qingmang-jian 的随机死分支按任务书要求不动）。静态事实来自原始源码，
未运行驱动，参数取值全部对照同类条件程序与调用方技能，逐条写在 why 与
templates/*.c 的注释里。
"""

from __future__ import annotations

from pathlib import Path

_TEMPLATES = Path(__file__).resolve().parent / "templates"


def _t(name: str) -> str:
    return (_TEMPLATES / name).read_text(encoding="utf-8")


PATCHES = [
    {
        "id": "mudfix-poison-qzhu",
        "file": "kungfu/condition/qzhu_poison.c",
        "why": (
            "kungfu/skill/qianzhu-wandushou.c:79 用 affect_by(\"qzhu_poison\", "
            "([level, id, duration])) 施毒；全库无 qzhu_poison.c，feature/condition.c:23-47 "
            "的 get_cnd_object() 必失败，命中后整条分支空操作（连提示文案都不出）。"
            "补写为 inherit/condition/poison.c 的映射型条件（do_effect + update_condition "
            "都由基类提供），这正符合调用方传 mapping 的用法。"
        ),
        "add": _t("qzhu_poison.c"),
    },
    {
        "id": "mudfix-poison-wudu",
        "file": "kungfu/condition/wudu_poison.c",
        "why": (
            "kungfu/skill/wudu-zhang.c:101 apply_condition(\"wudu_poison\", int)：值为 "
            "random(技能/10)+1+旧值，随命中叠加；无对应程序时心跳里 get_cnd_object() 失败，"
            "feature/condition.c:103-108 立即 clear_condition，毒永不生效。"
            "沿用本库最常见的 int 心跳型条件写法（参照 x2_poison.c / chanchu_poison.c），"
            "每拍 wound qi 20+random(20)、damage jing 15+random(15)，duration 递减 1。"
        ),
        "add": _t("wudu_poison.c"),
    },
    {
        "id": "mudfix-poison-wuduz",
        "file": "kungfu/condition/wuduz_poison.c",
        "why": (
            "kungfu/skill/wudu-shenzhang.c:79 apply_condition(\"wuduz_poison\", int)，"
            "仅在 yunu-xinfa>10 时施加，值是技能/10+1+旧值；程序缺失导致静默失效。"
            "作为五毒掌的上位掌法，强度略高于 wudu_poison：每拍 wound qi 30+random(20)、"
            "wound jing 25+random(10)、扣 50 内力（参照同库 x2_poison.c 的 25+random(10) / 20 挡位）。"
        ),
        "add": _t("wuduz_poison.c"),
    },
    {
        "id": "mudfix-poison-zmqidu",
        "file": "kungfu/condition/zmqidu_poison.c",
        "why": (
            "kungfu/skill/zimu-zhen.c:28 与 kungfu/skill/biye-wu/wandu.c:30 的 du[] 数组含 "
            "\"zmqidu_poison\"，施加值固定 25（:210 / :82 的 apply_condition(..., 25)）；"
            "其余 23 个候选名字都有程序，只有它没有，random() 选中时该次施毒失败。"
            "数值对齐同数组里最接近的 zm_poison.c（子母针之毒的既有实现）："
            "qi>200 时 wound qi 185+random(10)、jing>200 时 wound jing 180、扣 10% 内力、busy 3，"
            "duration 25 递减 1。"
        ),
        "add": _t("zmqidu_poison.c"),
    },
    {
        "id": "mudfix-poison-ninemoon",
        "file": "kungfu/condition/ninemoonpoison.c",
        "why": (
            "kungfu/skill/nine-moon-force.c:37 在 force_hit_ob 里 apply_condition(\"ninemoonpoison\", "
            "factor/2)（int 心跳数）；程序缺失导致九阴心经的阴寒附伤静默失效。"
            "参照 x2_poison.c 的档位：每拍 wound qi 25+random(10)、wound jing 20+random(10)。"
        ),
        "add": _t("ninemoonpoison.c"),
    },
    {
        "id": "mudfix-poison-x2-sandu",
        "file": "kungfu/condition/x2_sandu.c",
        "why": (
            "kungfu/skill/bingpo-blade.c:122 与 kungfu/skill/xuantian-strike.c:157 同一段复制代码"
            "依次施加 xx_poison / x2_sandu / sanpoison，各 20；xx_poison.c、sanpoison.c 都在，"
            "只缺 x2_sandu.c，执行到该分支第三行必失败。参照同分支 x2_poison.c 的档位："
            "wound qi 25+random(10)、wound jing 20、duration 20 递减 1。"
        ),
        "add": _t("x2_sandu.c"),
    },
    {
        "id": "mudfix-poison-xuanming-interface",
        "file": "kungfu/condition/xuanming_poison.c",
        "why": (
            "接口错配：kungfu/skill/xuanming-zhang.c:172 用 affect_by() 传 mapping 调本条件，"
            "但本文件只 inherit F_CLEAN_UP——没有 do_effect()（affect_by 必失败），"
            "update_condition() 又只声明 1 个形参（feature/condition.c:128 固定传 2 个实参）。"
            "这里不把它改成 inherit POISON：本条件另有 12 处 apply_condition(..., int) 调用"
            "（diwangquan.c:206,216、qingshe-sword.c:233,243、snow-zhang/*、wanmei.c、wuji.c、"
            "xueshan-sword/wanmei.c），而基类 update_condition 要求 mapp(cnd)、否则 return 0 直接"
            "清掉条件，改成映射型会把这 12 处静默废掉。所以反向对齐：补 do_effect() 把 mapping "
            "折成本文件既有的 int 契约，并把 update_condition 形参补到 2 个。"
        ),
        "old": "int update_condition(object me)\n{",
        "new": (
            "int do_effect(object ob, string cnd, mapping p)\n"
            "{\n"
            "\tif (! mapp(p) || ! intp(p[\"level\"]) || ! intp(p[\"duration\"]))\n"
            "\t\treturn 0;\n"
            "\tif (ob->query_temp(\"nopoison\")) return 0;\n"
            "\n"
            "\t// 本条件是 int 心跳型：把 affect_by 传来的 mapping 折成它认识的值，\n"
            "\t// 其余 12 处 apply_condition(..., int) 调用点不受影响。\n"
            "\tob->apply_condition(cnd, p[\"duration\"]);\n"
            "\treturn 1;\n"
            "}\n"
            "\n"
            "int update_condition(object me, int duration)\n"
            "{"
        ),
    },
]
