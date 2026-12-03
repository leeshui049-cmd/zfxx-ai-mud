# 真机证据：路径别名（M5 缺陷修正）

真实 `zfxx_kernel`（telnet 16001）、一次性占位账号；只采集可见文本（已去颜色码与 ESC 通道码）。
房间路线由 `city_rooms.json` 的 BFS 计算，不传送、不改源码。

## pathprobe260291a：路线 go north → east → southeast → south

### go north #0
```
你来到了 北大街 。

北大街
你走在一条繁忙的街道上，看着操着南腔北调的人们行色匆匆，许多人都往南边走去，那里有一个热闹的广场。东边是一家生意兴隆的客栈。西边是一家钱庄。

east:宝昌客栈$zj#north:北大街$zj#northeast:帮派之巅$zj#northwest:名人堂$zj#south:中央广场$zj#southeast:谷物加工厂$zj#southwest:谷物加工厂$zj#west:钱庄

欧阳克:look /kungfu/class/ouyang/ouyangke
```

### go east #1
```
你来到了 宝昌客栈 。

宝昌客栈
这里是生意兴隆的宝昌客栈，附近的外地游客多选择在此落脚。一个年轻的店小二里里外外忙得团团转，接待着南腔北调的客人。客店的主人从不露面，他究竟是谁，江湖中流传着各种各样的猜测。

east:公共闭关室$zj#north:客店茶房$zj#south:欢乐健身房$zj#southeast:活动中心$zj#up:客店二楼$zj#west:北大街

店小二:look /d/city/npc/xiaoer$zj#五福任务:look /d/city/npc/baozang$zj#福利老头:look /adm/npc/shizhe$zj#游讯:look /adm/npc/youxun

【牌子】:look 【牌子】
```

### go southeast #2
```
你来到了 活动中心 。

活动中心
这里是扬州的活动中心，江湖中最奇妙的地方，引来各路人前来一看，其中藏着无数的秘密。

northwest:宝昌客栈$zj#south:快活温泉

〖活动〗:look 〖活动〗
```

### go south #3
```
你来到了 快活温泉 。

快活温泉
这里是快活温泉的门口，通过门口，可以看见里面金碧辉煌，雾气腾腾扑面而来的灵气，不禁让你精神一爽!\特大消息！特大消息！特大消息！重要的事情说三遍！！！本店最近提供打五折的活动。

north:活动中心$zj#up:快活温泉
```

### look
```

快活温泉
这里是快活温泉的门口，通过门口，可以看见里面金碧辉煌，雾气腾腾扑面而来的灵气，不禁让你精神一爽!\特大消息！特大消息！特大消息！重要的事情说三遍！！！本店最近提供打五折的活动。

north:活动中心$zj#up:快活温泉
```

### look
```

快活温泉
这里是快活温泉的门口，通过门口，可以看见里面金碧辉煌，雾气腾腾扑面而来的灵气，不禁让你精神一爽!\特大消息！特大消息！特大消息！重要的事情说三遍！！！本店最近提供打五折的活动。

north:活动中心$zj#up:快活温泉
```

### go up
```
你来到了 快活温泉 。
找不到房间"northeast" : __DIR__"b"+random(9)+""，请联系巫师！
找不到房间"northwest" : __DIR__"b"+random(9)+""，请联系巫师！
找不到房间"southeast" : __DIR__"b"+random(9)+""，请联系巫师！
找不到房间"east" : __DIR__"b"+random(9)+""，请联系巫师！
找不到房间"south" : __DIR__"b"+random(9)+""，请联系巫师！
找不到房间"west" : __DIR__"b"+random(9)+""，请联系巫师！
找不到房间"north" : __DIR__"b"+random(9)+""，请联系巫师！
找不到房间"southwest" : __DIR__"b"+random(9)+""，请联系巫师！

快活温泉
这里是快活澡堂，这里金碧辉煌，雾气腾腾扑面而来的灵气，不禁让你精神一爽!
```

### look
```
找不到房间"northeast" : __DIR__"b"+random(9)+""，请联系巫师！
找不到房间"northwest" : __DIR__"b"+random(9)+""，请联系巫师！
找不到房间"southeast" : __DIR__"b"+random(9)+""，请联系巫师！
找不到房间"east" : __DIR__"b"+random(9)+""，请联系巫师！
找不到房间"south" : __DIR__"b"+random(9)+""，请联系巫师！
找不到房间"west" : __DIR__"b"+random(9)+""，请联系巫师！
找不到房间"north" : __DIR__"b"+random(9)+""，请联系巫师！
找不到房间"southwest" : __DIR__"b"+random(9)+""，请联系巫师！

快活温泉
这里是快活澡堂，这里金碧辉煌，雾气腾腾扑面而来的灵气，不禁让你精神一爽!
```

## pathprobe260291b：路线 go north → southeast

### go north #0
```
你来到了 北大街 。

北大街
你走在一条繁忙的街道上，看着操着南腔北调的人们行色匆匆，许多人都往南边走去，那里有一个热闹的广场。东边是一家生意兴隆的客栈。西边是一家钱庄。

east:宝昌客栈$zj#north:北大街$zj#northeast:帮派之巅$zj#northwest:名人堂$zj#south:中央广场$zj#southeast:谷物加工厂$zj#southwest:谷物加工厂$zj#west:钱庄

欧阳克:look /kungfu/class/ouyang/ouyangke
```

### go southeast #1
```
你来到了 谷物加工厂 。

谷物加工厂
这是一间谷物加工厂，这里是谷子脱壳成米的地方。米厂老板是一个一看就知道是十分精明的干瘦的中年人，老是带着一脸奸笑。你可以看到许多人正在忙忙碌碌的工作着，门口挂著一块牌子(sign)。

east:谷物加工厂$zj#northwest:北大街

【告示】:look 【告示】
```

### look
```

谷物加工厂
这是一间谷物加工厂，这里是谷子脱壳成米的地方。米厂老板是一个一看就知道是十分精明的干瘦的中年人，老是带着一脸奸笑。你可以看到许多人正在忙忙碌碌的工作着，门口挂著一块牌子(sign)。

east:谷物加工厂$zj#northwest:北大街

【告示】:look 【告示】
```

### look
```

谷物加工厂
这是一间谷物加工厂，这里是谷子脱壳成米的地方。米厂老板是一个一看就知道是十分精明的干瘦的中年人，老是带着一脸奸笑。你可以看到许多人正在忙忙碌碌的工作着，门口挂著一块牌子(sign)。

east:谷物加工厂$zj#northwest:北大街

【告示】:look 【告示】
```

### go east
```
（M1 迁移边界）谷物加工厂 尚未接入，暂时无法前往。
```

## pathprobe260291c：路线 go north → west

### go north #0
```
你来到了 北大街 。

北大街
你走在一条繁忙的街道上，看着操着南腔北调的人们行色匆匆，许多人都往南边走去，那里有一个热闹的广场。东边是一家生意兴隆的客栈。西边是一家钱庄。

east:宝昌客栈$zj#north:北大街$zj#northeast:帮派之巅$zj#northwest:名人堂$zj#south:中央广场$zj#southeast:谷物加工厂$zj#southwest:谷物加工厂$zj#west:钱庄

欧阳克:look /kungfu/class/ouyang/ouyangke
```

### go west #1
```
你来到了 钱庄 。

钱庄
这是一家老字号的钱庄，已有几百年的历史，在全国各地都有分店。它发行的银票信誉非常好，通行全国。    在对面的墙上挂了块牌子(paizi)。

east:北大街

钱眼开:look /d/city/npc/qian$zj#理财钱老板:look /adm/npc/licai

【牌子】:look 【牌子】
```

### look
```

钱庄
这是一家老字号的钱庄，已有几百年的历史，在全国各地都有分店。它发行的银票信誉非常好，通行全国。    在对面的墙上挂了块牌子(paizi)。

east:北大街

钱眼开:look /d/city/npc/qian$zj#理财钱老板:look /adm/npc/licai

【牌子】:look 【牌子】
```

### look
```

钱庄
这是一家老字号的钱庄，已有几百年的历史，在全国各地都有分店。它发行的银票信誉非常好，通行全国。    在对面的墙上挂了块牌子(paizi)。

east:北大街

钱眼开:look /d/city/npc/qian$zj#理财钱老板:look /adm/npc/licai

【牌子】:look 【牌子】
```

## pathprobe260291d：路线 go west → west → north → north → north → east → east → east

### go west #0
```
你来到了 西大街 。

西大街
这是一条宽阔的青石板街道，向东西两头延伸。西大街是衙门所在，行人稀少，静悄悄地很是冷清。东边是一个热闹的广场。南边是兵营。北边就是衙门了。

east:中央广场$zj#north:衙门大门$zj#south:兵营大门$zj#west:西大街
```

### go west #1
```
你来到了 西大街 。

西大街
你走在西大街上，感到这里的街面要比别处的干净、整洁。大概因为靠近衙门、兵营可受保护的缘故，富人们都喜欢住在这里。南边是一座武馆，北边是一所富丽堂皇的大宅院。

east:西大街$zj#north:武馆大门$zj#south:财主大门$zj#west:西门

游方道人:look /d/quanzhen/npc/youfang
```

### go north #2
```
你来到了 武馆大门 。

武馆大门
武馆进大门后要往里走，必须穿过一个门廊。廊顶描绘着江南秀美的风景。每两根翠绿色的柱子间相隔也就两三尺的距离，朱红色的琉璃瓦，嫩黄色的地砖。门廊正中站着一个少年，看见你来了，他笑嘻嘻地迎了上来。往北走就进入武馆的前院了。

north:武馆前厅$zj#south:西大街

孙均:look /d/city/wuguan/npc/dizi4
```

### go north #3
```
你来到了 武馆前厅 。

武馆前厅
这是一间完全用花岗岩砌成的房子，两旁的墙壁上插着松油火把，把大厅照的通亮，寂静的大厅中不时响起火把噼啪的燃烧声。大厅的正中摆放着一张太师椅，两旁分列着十几把椅子，正面的墙上挂着一面缕金的横匾(bian)。再往北去就是武馆的前院了。

north:武馆前院$zj#south:武馆大门

【匾】:look 【匾】
```

### go north #4
```
你来到了 武馆前院 。

武馆前院
从前厅出来就看见这个大院子了，东西两边都是练武场，不少人在这里习武强身，这里很吵，乱烘烘的，你不时看见有扛着东西的，挑着水的匆匆而过，北面上了台阶就是武馆大厅了。

east:碎石路$zj#northup:武馆大厅$zj#south:武馆前厅$zj#west:小石路
```

### go east #5
```
你来到了 碎石路 。

碎石路
这是一条青石板铺成的小路，两边绿树成荫，不时有些仆人和丫鬟从你身边走来走去。往西走就到了前院，一大群弟子围在那里，不知道在看什么。东边过去就能到练武场了，南面是一间偏厅。

east:东练武场$zj#south:练功房$zj#west:武馆前院
```

### go east #6
```
你来到了 东练武场 。

东练武场
这里是个露天练武场，门口写着一块牌子（paizi）。好多人在这里辛苦的练着，你走在场中，可是没有人回头看你一眼，都在聚精汇神的练着自己的功夫，场子的东角有一个沙坑(shakeng)。

east:东武场$zj#south:兵器库$zj#west:碎石路

武馆教头:look /d/city/wuguan/npc/jiaotou

【牌子】:look 【牌子】$zj#沙坑:look 沙坑
```

### go east #7
```
你来到了 东武场 。

东武场
这里是个露天练武场，门口写着一块牌子（paizi）。好多人在这里辛苦的练着，你走在场中，可是没有人回头看你一眼，都在聚精汇神的练着自己的功夫，墙边放着几个练功用的木人（muren）。

west:东练武场

木人:look /d/city/wuguan/npc/muren$zj#测试人偶:look /adm/npc/renou

【牌子】:look 【牌子】
```

### look
```

东武场
这里是个露天练武场，门口写着一块牌子（paizi）。好多人在这里辛苦的练着，你走在场中，可是没有人回头看你一眼，都在聚精汇神的练着自己的功夫，墙边放着几个练功用的木人（muren）。

west:东练武场

木人:look /d/city/wuguan/npc/muren$zj#测试人偶:look /adm/npc/renou

【牌子】:look 【牌子】
```

### look
```

东武场
这里是个露天练武场，门口写着一块牌子（paizi）。好多人在这里辛苦的练着，你走在场中，可是没有人回头看你一眼，都在聚精汇神的练着自己的功夫，墙边放着几个练功用的木人（muren）。

west:东练武场

木人:look /d/city/wuguan/npc/muren$zj#测试人偶:look /adm/npc/renou

【牌子】:look 【牌子】
```

## 检查项

| 检查 | 结果 |
| --- | --- |
| `khy_look_shows_up_short_name` | PASS |
| `khy_look_has_no_missing_room` | PASS |
| `khy_go_up_enters_room` | PASS |
| `work1_look_shows_grain_mill` | PASS |
| `work1_go_east_is_migration_boundary` | PASS |
| `work1_go_east_has_no_missing_room` | PASS |
| `qianzhuang_look_shows_licai_npc` | PASS |
| `qianzhuang_look_names_licai_path` | PASS |
| `wuchang4_look_shows_renou_npc` | PASS |
| `wuchang4_look_names_renou_path` | PASS |

说明：`khy` 用 `go up` 进入 `d/city/khy/b1` 后，b1 自身的出口是
`__DIR__"b"+random(9)` 动态值（源文件设计），仍会按 unresolved 输出
原服「找不到房间…」提示；那是既有行为，不属于本次漏写前导 `/` 的缺陷。
