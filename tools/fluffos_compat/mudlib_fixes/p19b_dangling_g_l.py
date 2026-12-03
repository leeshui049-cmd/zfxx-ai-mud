"""d/g*–d/l* 范围内 dangling 引用：本轮真正新增的 4 条（批次 P19B）。

来源：`tmp/ref_scan/refs.json` 中 file 以 d/g…d/l 开头、verdict=dangling 的条目，
扫描基准是原服只读树 `mudlib`。逐条审定见
`kernel/evidence/ref_scan/DANGLING_G_L.md`。

范围内共 120 条，真正逐条裁定 22 条，但其中 18 条已经被既有模块覆盖，**不能重复
打补丁**（apply.py 的 `old` 要求唯一匹配，重复会在先施加者改完之后失配）：

    * 98 条 `d/jfjwm/room/*` 裸出口 —— 已由 p17_jfjwm_dir_macro.py 改 __DIR__（三元组逐一比对相同）；
    * d/hainan/obj/liusha.c 的 desert1/7/8/3 四条 —— mudfix-world-exit-liusha-desert（p10）；
    * d/hainan/tohaitan.c —— mudfix-world-exit-tohaitan-zhulin（p10）；
    * d/huanggon/qihedian.c —— mudfix-world-exit-qihedian-zhengmen（p10）；
    * d/huanggon/tinglang2.c —— mudfix-world-exit-tinglang2-taihedai（p10）；
    * d/huanggon/tinglang3.c —— mudfix-p12-huanggon-tinglang3-kunning（p12）；
    * d/huashan/doctorroom.c —— mudfix-p12-huashan-doctorroom-road1（p12）；
    * d/kunlun/klshanlu.c —— mudfix-p12-kunlun-klshanlu-shenfeng（p12）；
    * d/lingxiao/yuan.c —— mudfix-p12-lingxiao-yuan-bingqiao（p12）；
    * d/lingxiao/wave1.c —— mudfix-world-lingxiao-wave1-kuangmai（p09）；
    * d/jueqing/eyutan2.c —— mudfix-world-obj-eyutan2-eyu（p08，目标同为 /d/wanmei/npc/cor）；
    * d/kunlun/npc/wzl.c —— mudfix-p15-kunlun-wzl-kick-dest（p15，目标同为 /d/kunlun/shankou）。

剩下 4 条既有模块没有处理、且房间/对象可达，才由本模块落地；另有 4 条
（liusha.c 的 quicksand4 ×4）属于全库零引用的不可达残房，按"不为扫描器变绿造无
收益内容"跳过，不补丁。

每个 old 都是该文件里唯一的字面片段；__main__ 自检会在原服树上逐条断言这一点。
"""

from __future__ import annotations

_MISHI = """\
// mishi.c 御书房暗室（P19B 补：d/huanggon/shufang.c:41 的 __DIR__"mishi" 原本无文件）

inherit ROOM;

void create()
{
\tset("short", "密室");
\tset("long", @LONG
书架后的一间窄室，四壁无窗，墙角一盏长明灯照着几只落灰的漆匣，
南边的暗门透进些许御书房的光。
LONG
\t);
\tset("exits", ([
\t\t"out" : __DIR__"shufang",
\t]));
\tset("no_clean_up", 1);
\tsetup();
}
"""

PATCHES = [
    {
        "id": "mudfix-p19b-heersu-shanshen",
        "file": "d/guanwai/npc/heersu.c",
        "why": (
            "heersu.c:94 老参客送参用 new(\"/d/guanwai/obj/shanshen\")，该文件不存在；"
            "全库 basename 唯一命中 d/city/npc/obj/shanshen.c（长白老山叁，value 10000，"
            "与「这棵参我留了很久了」台词吻合），属写错目录。不改指则 obj 为 0，"
            "紧接着 obj->move(me, 1) 报错，玩家白付 50000 两银子拿不到东西。"
        ),
        "old": 'new("/d/guanwai/obj/shanshen")',
        "new": 'new("/d/city/npc/obj/shanshen")',
    },
    {
        "id": "mudfix-p19b-yegucheng-zijin",
        "file": "d/hainan/npc/yegucheng.c",
        "why": (
            "yegucheng.c:96 叶孤城 move(\"/d/huanggong/zijin\")：d/huanggong 是拼写错目录，"
            "但 d/huanggon 内也没有 zijin.c，全库无 zijin.c。紫禁城唯一实景是 "
            "d/beijing/hg.c（皇宫大殿，long 明写「这里便是紫禁城的正门的大殿」），"
            "「紫禁之巅」即该殿，故改指它；原写法 move 返回 0，叶孤城原地不动，"
            "天外飞仙剧情无法推进。"
        ),
        "old": '/d/huanggong/zijin',
        "new": '/d/beijing/hg',
    },
    {
        "id": "mudfix-p19b-weapon1-didao",
        "file": "d/hainan/obj/weapon1.c",
        "why": (
            "weapon1.c:28 qu_didao() 把冒充丐帮的玩家 move 到 \"/d/choyin/didao8\"，"
            "d/choyin 整目录不存在（全库 didao*.c 只在 baiyun/heimuya/meizhuang）。"
            "丐帮地道实景在 d/gaibang/，泉州段入口 qzandao1.c 紧邻海南/南海一带，"
            "故改指它；原写法 move 失败，玩家原地不动、问「地道」毫无反应。"
        ),
        "old": '/d/choyin/didao8',
        "new": '/d/gaibang/qzandao1',
    },
    {
        "id": "mudfix-p19b-shufang-mishi",
        "file": "d/huanggon/mishi.c",
        "why": (
            "shufang.c:41 press desk 后 set(\"exits/enter\", __DIR__\"mishi\")，但 "
            "d/huanggon/mishi.c 不存在：玩家按桌角看到「书架列开一道暗门」，走过去却撞"
            "「目标物件无法找到」。暗室是叙事明写的既有内容（不能删出口），全库也没有"
            "可复用的同地点密室（d/hainan/mishi.c 是别的区域），故补一个 13 行极小房间，"
            "出口 out 回 shufang，不会困死。shufang.c 本身无需改动。"
        ),
        "add": _MISHI,
    },
]


if __name__ == "__main__":
    # 静态自检：每个 old 在原服树中恰好 1 次；add 类目标文件必须不存在。
    import os
    import sys

    root = sys.argv[1] if len(sys.argv) > 1 else "mudlib"
    ids = [p["id"] for p in PATCHES]
    assert len(ids) == len(set(ids)), "重复的 patch id"
    for p in PATCHES:
        path = os.path.join(root, p["file"])
        if "add" in p:
            assert p["add"].strip(), p["id"]
            assert not os.path.exists(path), (p["id"], "目标已存在", path)
            continue
        n = open(path, encoding="utf-8").read().count(p["old"])
        assert n == 1, (p["id"], path, "old 命中次数", n)
    print(f"OK: {len(PATCHES)} 条补丁定义自检通过（old 唯一 / add 目标空缺）")
