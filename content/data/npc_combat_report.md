# d/city NPC 战斗数据抽取报告

由 `content/tools/extract_npc_combat.py` 生成。所有数值都带 `文件:行号`；
`dynamic` 表示源文件未显式设置、需运行时按 `human.c:52-55` 掷 `10+random(21)`；
`derived` 表示按 `human.c` 公式推导，不是源文件字面量。
只解析 `create()` 函数体：`accept_fight()` 等运行期改写不计入初始数据。

## 计数

| 组 | 数量 | 说明 |
|---|---|---|
| 候选（d/city 房间引用） | 115 | `city_objects.json` 的 rooms 引用 |
| 命中（显式 combat_exp） | 113 | 源文件 create() 里写了 combat_exp |
| 缺省 combat_exp=0 | 2 | 未显式设置，运行时按 0 |
| 已解析 | 115 | 至少解析出显示名 |
| 缺失 | 0 | 源文件不存在/解析失败 |
| 不可解析条目 | 5 | 表达式/缺失装备等，运行时不得猜 |
| no_fight 安全区 | 108 | 来自房间源码 `set("no_fight", 1)` / `set("no_fight", "1")` |

## 基准样本（至少 5 个真实出现在 d/city 且可战斗）

| NPC | 房间依据 | combat_exp | max_qi | 四属性 |
|---|---|---|---|---|
| `d/city/npc/hunhun` | `city_objects.json` | 200 | 100 | str=15, con=15, dex=16, int=14 |
| `d/city/npc/liumang` | `city_objects.json` | 1000 | 850(derived) | str=dynamic, con=dynamic, dex=dynamic, int=dynamic |
| `d/city/npc/liumangtou` | `city_objects.json` | 7000 | 850(derived) | str=dynamic, con=dynamic, dex=dynamic, int=dynamic |
| `d/city/npc/bing` | `city_objects.json` | 10000 | 850(derived) | str=24, con=dynamic, dex=16, int=dynamic |
| `d/city/wuguan/npc/muren` | `city_objects.json` | 2000 | 300 | str=25, con=dynamic, dex=dynamic, int=25 |
| `d/city/npc/wujiang` | `city_objects.json` | 75000 | 900(derived) | str=25, con=dynamic, dex=16, int=dynamic |

## 命中明细

| NPC | combat_exp | max_qi | max_jing | 技能数 | 备注 |
|---|---|---|---|---|---|
| `adm/daemons/task/npc/zixu` | 12000000 | 50000 | 50000 | 1 |  |
| `adm/npc/bao` | 2800000 | 6200 | 3100 | 5 |  |
| `adm/npc/beastseller` | 5 | 850(d) | 233(d) | 2 |  |
| `adm/npc/licai` | 100 | 850(d) | 233(d) | 0 |  |
| `adm/npc/qingyangzi` | 0 | 850(d) | 233(d) | 0 |  |
| `adm/npc/referee` | 60000 | 800 | 800 | 0 |  |
| `adm/npc/renou` | 888888888 | 888888888 | 888888888 | 0 |  |
| `adm/npc/shizhe` | 99999999 | 99999999 | 99999999 | 0 |  |
| `adm/npc/tiaoz` | 3000000 | 99999999 | 99999999 | 2 |  |
| `adm/npc/youxun` | 250000 | 500 | 500 | 3 |  |
| `clone/beast/dushe` | 8000 | 80 | 233(d) | 0 |  |
| `clone/fuben/wanansi/npc/kutoutuo` | 600000 | 250000 | 233(d) | 0 |  |
| `clone/horse/huangbiaoma` | 50000 | 300 | 100 | 0 |  |
| `clone/horse/zaohongma` | 50000 | 300 | 100 | 0 |  |
| `clone/horse/ziliuma` | 50000 | 300 | 100 | 0 |  |
| `clone/npc/mafu` | 400000 | 850(d) | 233(d) | 0 |  |
| `clone/npc/walker` | 0 | 850(d) | 233(d) | 0 |  |
| `d/changan/npc/biaoshi` | 50000 | 850(d) | 233(d) | 2 |  |
| `d/changan/npc/butou` | 100000 | 600 | 600 | 5 |  |
| `d/changan/npc/dashou` | 100000 | 850(d) | 233(d) | 4 |  |
| `d/changan/npc/xueshi` | 40000 | 925(d) | 233(d) | 4 |  |
| `d/changan/npc/zhifu` | 50000 | 925(d) | 233(d) | 5 |  |
| `d/city/npc/aqingsao` | 500 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/baozang` | 100 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/bing` | 10000 | 850(d) | 233(d) | 5 |  |
| `d/city/npc/chen` | 400000 | 850(d) | 233(d) | 13 |  |
| `d/city/npc/cheng` | 30000 | 925(d) | 233(d) | 5 |  |
| `d/city/npc/chuniang` | 5000 | 450 | 200 | 5 |  |
| `d/city/npc/cui` | 25000 | 500 | 233(d) | 3 |  |
| `d/city/npc/guanjia` | 7500 | 850(d) | 233(d) | 3 |  |
| `d/city/npc/guidao` | 20000 | 850(d) | 233(d) | 4 |  |
| `d/city/npc/guigong` | 30000 | 850(d) | 233(d) | 2 |  |
| `d/city/npc/hongniang` | 3000 | 850(d) | 233(d) | 3 |  |
| `d/city/npc/huanong` | 800000 | 850(d) | 233(d) | 2 |  |
| `d/city/npc/hunhun` | 200 | 100 | 100 | 3 |  |
| `d/city/npc/huoji` | 250 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/jiading` | 4000 | 850(d) | 233(d) | 2 |  |
| `d/city/npc/jieyin-shi` | 500000 | 850(d) | 233(d) | 1 |  |
| `d/city/npc/lanlan` | 500000 | 850(d) | 233(d) | 1 |  |
| `d/city/npc/liapo` | 250 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/liumang` | 1000 | 850(d) | 233(d) | 2 |  |
| `d/city/npc/liumangtou` | 7000 | 850(d) | 233(d) | 2 |  |
| `d/city/npc/mao18` | 35000 | 850(d) | 233(d) | 6 |  |
| `d/city/npc/ping` | 500000 | 1000 | 1000 | 0 |  |
| `d/city/npc/post_officer` | 800 | 850(d) | 233(d) | 3 |  |
| `d/city/npc/qi` | 800000 | 850(d) | 233(d) | 3 |  |
| `d/city/npc/qian` | 50000 | 500 | 100 | 2 |  |
| `d/city/npc/qiantaiyuan` | 100 | 8888888 | 8888888 | 0 |  |
| `d/city/npc/sell_yao` | 250 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/sell_yao1` | 250 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/sell_yao2` | 250 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/sell_yao3` | 250 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/shenyi` | 10000 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/shi` | 200000 | 700 | 233(d) | 6 |  |
| `d/city/npc/shisong` | 45000 | 850(d) | 233(d) | 6 |  |
| `d/city/npc/shiye` | 30000 | 850(d) | 233(d) | 2 |  |
| `d/city/npc/shutong` | 1000 | 850(d) | 233(d) | 1 |  |
| `d/city/npc/smith` | 400 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/tao1` | 1000000 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/tao2` | 1000000 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/tao3` | 1000000 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/tao4` | 1000000 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/tao5` | 1000000 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/tao6` | 1000000 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/wei` | 25000 | 300 | 100 | 3 |  |
| `d/city/npc/wolfdog` | 1000 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/wujiang` | 75000 | 900(d) | 233(d) | 5 |  |
| `d/city/npc/xian` | 50000 | 300 | 233(d) | 2 |  |
| `d/city/npc/xiaoer` | 100 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/xiaoer2` | 100 | 850(d) | 233(d) | 0 |  |
| `d/city/npc/yang` | 40000 | 850(d) | 233(d) | 2 |  |
| `d/city/npc/yayi` | 7500 | 850(d) | 233(d) | 2 |  |
| `d/city/npc/yingying` | 20000 | 850(d) | 233(d) | 3 |  |
| `d/city/npc/yuhuan` | 50000 | 400 | 200 | 6 |  |
| `d/city/npc/zeng` | 50000 | 850(d) | 233(d) | 2 |  |
| `d/city/npc/zhu` | 400000 | 850(d) | 233(d) | 4 |  |
| `d/city/npc/zhushou` | 4000 | 850(d) | 233(d) | 2 |  |
| `d/city/wuguan/npc/dizi1` | 10000 | 850(d) | 233(d) | 2 |  |
| `d/city/wuguan/npc/dizi2` | 8000 | 850(d) | 233(d) | 2 |  |
| `d/city/wuguan/npc/dizi3` | 4000 | 850(d) | 233(d) | 3 |  |
| `d/city/wuguan/npc/dizi4` | 5000 | 850(d) | 233(d) | 3 |  |
| `d/city/wuguan/npc/dizi5` | 4500 | 850(d) | 233(d) | 4 |  |
| `d/city/wuguan/npc/dizi6` | 4000 | 850(d) | 233(d) | 3 |  |
| `d/city/wuguan/npc/dizi8` | 3500 | 850(d) | 233(d) | 3 |  |
| `d/city/wuguan/npc/guanjia1` | 2500 | 850(d) | 233(d) | 0 |  |
| `d/city/wuguan/npc/guanjia2` | 2500 | 850(d) | 233(d) | 0 |  |
| `d/city/wuguan/npc/guanjia3` | 2500 | 850(d) | 233(d) | 0 |  |
| `d/city/wuguan/npc/guanjia4` | 2500 | 850(d) | 233(d) | 0 |  |
| `d/city/wuguan/npc/guanjia5` | 2500 | 850(d) | 233(d) | 0 |  |
| `d/city/wuguan/npc/guanjia6` | 2500 | 850(d) | 233(d) | 0 |  |
| `d/city/wuguan/npc/jiaotou` | 200000 | 850(d) | 233(d) | 16 |  |
| `d/city/wuguan/npc/muren` | 2000 | 300 | 100 | 4 |  |
| `d/guiyun/npc/xiaolu` | 150000 | 600 | 500 | 9 |  |
| `d/mingjiao/npc/fenggongying` | 50000 | 450 | 300 | 11 |  |
| `d/quanzhen/npc/youfang` | 10000 | 280 | 300 | 7 |  |
| `d/village/npc/boy` | 100 | 850(d) | 233(d) | 0 |  |
| `kungfu/class/gaibang/hong` | 2500000 | 5200 | 2700 | 19 |  |
| `kungfu/class/gaibang/jian` | 880000 | 900 | 100 | 9 |  |
| `kungfu/class/gaibang/jiang-sy` | 110000 | 300 | 200 | 9 |  |
| `kungfu/class/gaibang/kongkong` | 550000 | 2500 | 1200 | 11 |  |
| `kungfu/class/gaibang/kuai-huosan` | 80000 | 180 | 190 | 9 |  |
| `kungfu/class/gaibang/lu` | 1000000 | 2500 | 1200 | 11 |  |
| `kungfu/class/gaibang/mo-bu` | 25000 | 180 | 160 | 9 |  |
| `kungfu/class/gaibang/peng` | 850000 | 2000 | 1000 | 9 |  |
| `kungfu/class/gaibang/qiu-wanjia` | 12000 | 150 | 140 | 9 |  |
| `kungfu/class/gaibang/xi` | 1000000 | 2500 | 1200 | 12 |  |
| `kungfu/class/gaibang/zhao-gouer` | 2500 | 150 | 120 | 9 |  |
| `kungfu/class/ouyang/ouyangke` | 300000 | 1700 | 800 | 18 |  |
| `kungfu/class/shaolin/qing-fa` | 5000 | 450 | 200 | 9 |  |
| `kungfu/class/shaolin/tuoboseng` | 10000 | 280 | 300 | 7 |  |
| `kungfu/class/shaolin/xingzhe` | 20000 | 500 | 100 | 8 |  |
| `kungfu/class/shaolin/xu-ming` | 15000 | 350 | 200 | 9 |  |
| `kungfu/class/shenlong/pang` | 750000 | 4700 | 2400 | 11 |  |
| `kungfu/class/wudang/song` | 1500000 | 5000 | 3000 | 21 |  |
| `kungfu/class/yunlong/ma` | 250000 | 8500 | 500 | 13 |  |

## 缺失

无。

## 不可解析

| NPC | 位置 | 类型 | 原文/原因 |
|---|---|---|---|
| `adm/npc/qingyangzi` | `adm/npc/qingyangzi.c:44` | equipment | carry_object("/clone/npc_item1") |
| `adm/npc/youxun` | `adm/npc/youxun.c:61` | equipment | carry_object("d/city/obj/cloth") |
| `d/changan/npc/butou` | `d/changan/npc/butou.c:29` | equipment | carry_object(__DIR__"obj/laofang-key") |
| `d/city/npc/cui` | `d/city/npc/cui.c:23` | equipment | carry_object(__DIR__"obj/yaoshi") |
| `kungfu/class/gaibang/kongkong` | `kungfu/class/gaibang/kongkong.c:75` | equipment | carry_object("/clone/food/jiudai") |

## no_fight 安全区

共 108 个房间（完整列表见 JSON 的 `no_fight_rooms`）。

| 房间 | 来源 |
|---|---|
| `d/city/bang/a1` | `d/city/bang/a1.c:40` |
| `d/city/banghui` | `d/city/banghui.c:17` |
| `d/city/bgs` | `d/city/bgs.c:11` |
| `d/city/bgss` | `d/city/bgss.c:11` |
| `d/city/bgss1` | `d/city/bgss1.c:11` |
| `d/city/bgss2` | `d/city/bgss2.c:11` |
| `d/city/bgss3` | `d/city/bgss3.c:11` |
| `d/city/bocai` | `d/city/bocai.c:14` |
| `d/city/cangku` | `d/city/cangku.c:14` |
| `d/city/chufang` | `d/city/chufang.c:18` |
| `d/city/dangpu` | `d/city/dangpu.c:12` |
| `d/city/daxiao` | `d/city/daxiao.c:26` |
| `d/city/eproom` | `d/city/eproom.c:32` |
| `d/city/fxqroom` | `d/city/fxqroom.c:13` |
| `d/city/fxqroom1` | `d/city/fxqroom1.c:13` |
| `d/city/fxqroom2` | `d/city/fxqroom2.c:13` |
| `d/city/fxqroom3` | `d/city/fxqroom3.c:13` |
| `d/city/garments` | `d/city/garments.c:21` |
| `d/city/garments2` | `d/city/garments2.c:12` |
| `d/city/heishi` | `d/city/heishi.c:23` |
| … | 其余 88 个见 JSON |
