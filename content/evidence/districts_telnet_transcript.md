# telnet 16011（合并世界）：3 条片区路线 + 5 个随机房间 look

- 世界房间数：908（新片区 691）
- 随机种子：20261121

## 路线

### 北门 → 少林大驿道

- 目标：`d/shaolin/yidao`
- 命令：go north → go north → go north → go north
- 到达：True；目标 short/long 出现在输出：True

```
繁忙。东边是一座两层的楼阁，正是“醉仙楼”。西边就是天下学武之人所共同敬仰的武庙了。

east:醉仙楼$zj#north:北门$zj#south:北大街$zj#west:武庙
你来到了 北门 。

北门
这是北城门，因为曾经失火，到现在城墙还是黑乎乎的，因此白纸黑字的官府告示就显得特别现眼。北方是一片崇山峻岭，一条黄土小径在山里蜿蜒而上。

east:扬州驿站$zj#north:大驿道$zj#south:北大街$zj#west:草地

马超兴:look /kungfu/class/yunlong/ma$zj#武将:look /d/city/npc/wujiang$zj#官兵:look /d/city/npc/bing$zj#官兵:look /d/city/npc/bing

【告示】:look 【告示】
你来到了 大驿道 。

大驿道
一条尘土飞扬的大驿道。四周人来人往。挑担子的行商，赶着大车的马夫，上京赶考的书生，熙熙攘攘，非常热闹。不时还有两三骑快马从身边飞驰而过，扬起一路尘埃，看来扬州快到了。

north:大驿道$zj#south:北门
```

### 西门大道 → 长安关洛道

- 目标：`d/changan/road1`
- 命令：go west → go west → go west → go west → go west
- 到达：True；目标 short/long 出现在输出：True

```
道向东西两边延伸。西边是郊外，东边是城里。

east:西大街$zj#west:西门大道

武将:look /d/city/npc/wujiang$zj#官兵:look /d/city/npc/bing$zj#官兵:look /d/city/npc/bing$zj#封弓影:look /d/mingjiao/npc/fenggongying

【告示】:look 【告示】
你来到了 西门大道 。

西门大道
这里是扬州西城门外大道。西通长安城，向东就是西门了。南边，新开了个武道大会场，每到比武之期，人声鼎沸，你不禁想去见识一下当今的成名人物。

east:西门$zj#south:武道场$zj#west:关洛道

男孩:look /d/village/npc/boy$zj#男孩:look /d/village/npc/boy$zj#男孩:look /d/village/npc/boy
你来到了 关洛道 。

关洛道
这是一条宽阔笔直的官道，足可容得下十马并驰。往东通向脂粉之都的扬州，往西则直达长安城。

east:西门大道$zj#west:函谷关
```

### 北大街 → 帮派之巅

- 目标：`cmds/bz/zhong`
- 命令：go north → go northeast
- 到达：True；目标 short/long 出现在输出：True

```
你来到了 北大街 。

北大街
你走在一条繁忙的街道上，看着操着南腔北调的人们行色匆匆，许多人都往南边走去，那里有一个热闹的广场。东边是一家生意兴隆的客栈。西边是一家钱庄。

east:宝昌客栈$zj#north:北大街$zj#northeast:帮派之巅$zj#northwest:名人堂$zj#south:中央广场$zj#southeast:谷物加工厂$zj#southwest:谷物加工厂$zj#west:钱庄

欧阳克:look /kungfu/class/ouyang/ouyangke
你来到了 帮派之巅 。

帮派之巅
这里是帮战之巅，每当晚上9点25-29分各个帮派成员均会聚集于此，只为争夺帮派之首。

east:东部资源$zj#north:北部资源$zj#south:南部资源$zj#southwest:北大街$zj#west:西部资源
```

## 随机房间 look 核对

| 房间 | short | long | 出口行 | 路径长度 |
| --- | --- | --- | --- | ---: |
| `d/huanghe/yongdeng` | True | True（源码子串 True） | True | 18 |
| `d/wudang/sanbuguan` | True | True（源码子串 True） | True | 30 |
| `d/changan/nanan-dadao` | True | True（源码子串 True） | True | 31 |
| `d/huanghe/tiandi4` | True | True（源码子串 True） | True | 29 |
| `d/changan/mianguan` | True | True（源码子串 True） | True | 32 |

### `d/huanghe/yongdeng`（永登）

- 路径：go southwest → go north → go north → go west → go west → go west → go north → go north → go east → go northeast → go north → go north → go north → go west → go southwest → go southwest → go west → go west
- 出口行期望：`east:黄河$zj#north:古浪$zj#southup:土路$zj#west:客店`

```

永登
这里就是西北的军事重镇永登。一座孤城耸立在茫茫荒野之上。此城建于汉光武年间，据闻大将军霍去病曾在此练兵三年，后一举平定大西北。历代而来，这里都有军队长驻。

east:黄河$zj#north:古浪$zj#southup:土路$zj#west:客店
```

### `d/wudang/sanbuguan`（三不管）

- 路径：go east → go east → go northeast → go northeast → go east → go south → go south → go south → go southwest → go west → go south → go south → go east → go east → go east → go south → go south → go south → go south → go south → go south → go south → go south → go south → go south → go west → go northwest → go west → go southwest → go west
- 出口行期望：`east:小路$zj#southeast:黄土路$zj#southwest:大道`

```

三不管
这里是四川、湖北与陕西的交界，俗称三不管。小土路的两旁有疏疏落落的农舍耕田，几只牛羊正在吃草。路上行人很少，都匆匆赶路。

east:小路$zj#southeast:黄土路$zj#southwest:大道
```

### `d/changan/nanan-dadao`（南安大道）

- 路径：go east → go northeast → go east → go southeast → go east → go north → go north → go north → go north → go north → go north → go north → go west → go west → go west → go west → go west → go west → go west → go west → go west → go west → go west → go west → go west → go west → go south → go south → go west → go west → go south
- 出口行期望：`east:工部$zj#north:青龙街$zj#south:南安道口`

```

南安大道
长安城的主街南安大道颇为热闹，除了本城的居民外，还有不少外来的旅客和商人。南安大道再向南就是长安城的南城门，往北是故皇宫的青龙街。

east:工部$zj#north:青龙街$zj#south:南安道口
```

### `d/huanghe/tiandi4`（田地）

- 路径：go north → go east → go east → go north → go north → go east → go east → go east → go east → go east → go east → go east → go east → go east → go east → go east → go east → go east → go east → go north → go north → go north → go west → go west → go west → go north → go north → go east → go northeast
- 出口行期望：`north:黄河岸边$zj#southwest:田地`

```

田地
这里是一大片农田。不远处有一些村庄，炊烟袅袅升起。村庄周围是一块块的田地，田里有一些正在耕作的农人。村里不时传出一声声的犬吠。

north:黄河岸边$zj#southwest:田地
```

### `d/changan/mianguan`（面馆）

- 路径：go southwest → go west → go south → go south → go east → go east → go east → go south → go south → go south → go west → go west → go west → go west → go west → go west → go west → go west → go west → go west → go west → go west → go south → go south → go south → go west → go west → go west → go west → go west → go west → go north
- 出口行期望：`south:华瑞街`

```

面馆
据说这面馆十几年前就在这里了，而且不论刮风下雨，不论过年过节，这面馆从未休息过一天。所以城里的夜游神都放心得很，因为就算回家老婆不开门，至少还可以在老张的面馆里吃上一碗热气腾腾的牛肉面。

south:华瑞街
```

## 逐步命令记录（去控制码）

### greeting（raw_len=42）

```

ver1.0:byz0rmpISExtQ
```

### version-gate（raw_len=20）

```
版本验证成功
```

### login（raw_len=12）

```

0008
```

### create（raw_len=12）

```
0007
> 
```

### look initial（raw_len=604）

```

中央广场
这里是城市的正中心，一个很宽阔的广场。中央有一棵大榕树，据传已有千年的树龄，是这座城市的历史见证。树干底部有一个很大的树洞。

east:东大街$zj#north:北大街$zj#northeast:圣贤堂$zj#northwest:聚义厅$zj#south:南大街$zj#southeast:黑市$zj#southwest:垃圾场$zj#west:西大街

李阿婆:look /d/city/npc/liapo$zj#挑战使:look /adm/npc/tiaoz

【树洞】:look 【树洞】$zj#武林楷模:look 武林楷模$zj#悬赏栏:look 悬赏栏
```

### go north -> d/city/beidajie1（raw_len=537）

```
你来到了 北大街 。

北大街
你走在一条繁忙的街道上，看着操着南腔北调的人们行色匆匆，许多人都往南边走去，那里有一个热闹的广场。东边是一家生意兴隆的客栈。西边是一家钱庄。

east:宝昌客栈$zj#north:北大街$zj#northeast:帮派之巅$zj#northwest:名人堂$zj#south:中央广场$zj#southeast:谷物加工厂$zj#southwest:谷物加工厂$zj#west:钱庄

欧阳克:look /kungfu/class/ouyang/ouyangke
```

### go north -> d/city/beidajie2（raw_len=710）

```
你来到了 北大街 。

北大街
这是一条宽阔的青石街道。北边是北城门通向城外，南边显得很繁忙。东边是一座两层的楼阁，正是“醉仙楼”。西边就是天下学武之人所共同敬仰的武庙了。

east:醉仙楼$zj#north:北门$zj#south:北大街$zj#west:武庙

北大街
这是一条宽阔的青石街道。北边是北城门通向城外，南边显得很繁忙。东边是一座两层的楼阁，正是“醉仙楼”。西边就是天下学武之人所共同敬仰的武庙了。

east:醉仙楼$zj#north:北门$zj#south:北大街$zj#west:武庙
```

### go north -> d/city/beimen（raw_len=547）

```
你来到了 北门 。

北门
这是北城门，因为曾经失火，到现在城墙还是黑乎乎的，因此白纸黑字的官府告示就显得特别现眼。北方是一片崇山峻岭，一条黄土小径在山里蜿蜒而上。

east:扬州驿站$zj#north:大驿道$zj#south:北大街$zj#west:草地

马超兴:look /kungfu/class/yunlong/ma$zj#武将:look /d/city/npc/wujiang$zj#官兵:look /d/city/npc/bing$zj#官兵:look /d/city/npc/bing

【告示】:look 【告示】
```

### go north -> d/shaolin/yidao（raw_len=375）

```
你来到了 大驿道 。

大驿道
一条尘土飞扬的大驿道。四周人来人往。挑担子的行商，赶着大车的马夫，上京赶考的书生，熙熙攘攘，非常热闹。不时还有两三骑快马从身边飞驰而过，扬起一路尘埃，看来扬州快到了。

north:大驿道$zj#south:北门
```

### go south -> d/city/beimen（raw_len=547）

```
你来到了 北门 。

北门
这是北城门，因为曾经失火，到现在城墙还是黑乎乎的，因此白纸黑字的官府告示就显得特别现眼。北方是一片崇山峻岭，一条黄土小径在山里蜿蜒而上。

east:扬州驿站$zj#north:大驿道$zj#south:北大街$zj#west:草地

马超兴:look /kungfu/class/yunlong/ma$zj#武将:look /d/city/npc/wujiang$zj#官兵:look /d/city/npc/bing$zj#官兵:look /d/city/npc/bing

【告示】:look 【告示】
```

### go south -> d/city/beidajie2（raw_len=369）

```
你来到了 北大街 。

北大街
这是一条宽阔的青石街道。北边是北城门通向城外，南边显得很繁忙。东边是一座两层的楼阁，正是“醉仙楼”。西边就是天下学武之人所共同敬仰的武庙了。

east:醉仙楼$zj#north:北门$zj#south:北大街$zj#west:武庙
```

### go south -> d/city/beidajie1（raw_len=537）

```
你来到了 北大街 。

北大街
你走在一条繁忙的街道上，看着操着南腔北调的人们行色匆匆，许多人都往南边走去，那里有一个热闹的广场。东边是一家生意兴隆的客栈。西边是一家钱庄。

east:宝昌客栈$zj#north:北大街$zj#northeast:帮派之巅$zj#northwest:名人堂$zj#south:中央广场$zj#southeast:谷物加工厂$zj#southwest:谷物加工厂$zj#west:钱庄

欧阳克:look /kungfu/class/ouyang/ouyangke
```

### go south -> d/city/guangchang（raw_len=635）

```
你来到了 中央广场 。

中央广场
这里是城市的正中心，一个很宽阔的广场。中央有一棵大榕树，据传已有千年的树龄，是这座城市的历史见证。树干底部有一个很大的树洞。

east:东大街$zj#north:北大街$zj#northeast:圣贤堂$zj#northwest:聚义厅$zj#south:南大街$zj#southeast:黑市$zj#southwest:垃圾场$zj#west:西大街

李阿婆:look /d/city/npc/liapo$zj#挑战使:look /adm/npc/tiaoz

【树洞】:look 【树洞】$zj#武林楷模:look 武林楷模$zj#悬赏栏:look 悬赏栏
```

### go west -> d/city/xidajie1（raw_len=381）

```
你来到了 西大街 。

西大街
这是一条宽阔的青石板街道，向东西两头延伸。西大街是衙门所在，行人稀少，静悄悄地很是冷清。东边是一个热闹的广场。南边是兵营。北边就是衙门了。

east:中央广场$zj#north:衙门大门$zj#south:兵营大门$zj#west:西大街
```

### go west -> d/city/xidajie2（raw_len=451）

```
你来到了 西大街 。

西大街
你走在西大街上，感到这里的街面要比别处的干净、整洁。大概因为靠近衙门、兵营可受保护的缘故，富人们都喜欢住在这里。南边是一座武馆，北边是一所富丽堂皇的大宅院。

east:西大街$zj#north:武馆大门$zj#south:财主大门$zj#west:西门

游方道人:look /d/quanzhen/npc/youfang
```

### go west -> d/city/ximen（raw_len=588）

```
你来到了 西门 。

西门
这是西城门，几年前曾经遭到土匪的攻打，因此显得有些破败。城门正上方勉勉强强可以认出“西门”两个大字，城墙上贴着几张通缉告示。一条笔直的青石板大道向东西两边延伸。西边是郊外，东边是城里。

east:西大街$zj#west:西门大道

武将:look /d/city/npc/wujiang$zj#官兵:look /d/city/npc/bing$zj#官兵:look /d/city/npc/bing$zj#封弓影:look /d/mingjiao/npc/fenggongying

【告示】:look 【告示】
```

### go west -> d/city/ximenroad（raw_len=459）

```
你来到了 西门大道 。

西门大道
这里是扬州西城门外大道。西通长安城，向东就是西门了。南边，新开了个武道大会场，每到比武之期，人声鼎沸，你不禁想去见识一下当今的成名人物。

east:西门$zj#south:武道场$zj#west:关洛道

男孩:look /d/village/npc/boy$zj#男孩:look /d/village/npc/boy$zj#男孩:look /d/village/npc/boy
```

### go west -> d/changan/road1（raw_len=259）

```
你来到了 关洛道 。

关洛道
这是一条宽阔笔直的官道，足可容得下十马并驰。往东通向脂粉之都的扬州，往西则直达长安城。

east:西门大道$zj#west:函谷关
```

### go east -> d/city/ximenroad（raw_len=459）

```
你来到了 西门大道 。

西门大道
这里是扬州西城门外大道。西通长安城，向东就是西门了。南边，新开了个武道大会场，每到比武之期，人声鼎沸，你不禁想去见识一下当今的成名人物。

east:西门$zj#south:武道场$zj#west:关洛道

男孩:look /d/village/npc/boy$zj#男孩:look /d/village/npc/boy$zj#男孩:look /d/village/npc/boy
```

### go east -> d/city/ximen（raw_len=588）

```
你来到了 西门 。

西门
这是西城门，几年前曾经遭到土匪的攻打，因此显得有些破败。城门正上方勉勉强强可以认出“西门”两个大字，城墙上贴着几张通缉告示。一条笔直的青石板大道向东西两边延伸。西边是郊外，东边是城里。

east:西大街$zj#west:西门大道

武将:look /d/city/npc/wujiang$zj#官兵:look /d/city/npc/bing$zj#官兵:look /d/city/npc/bing$zj#封弓影:look /d/mingjiao/npc/fenggongying

【告示】:look 【告示】
```

### go east -> d/city/xidajie2（raw_len=451）

```
你来到了 西大街 。

西大街
你走在西大街上，感到这里的街面要比别处的干净、整洁。大概因为靠近衙门、兵营可受保护的缘故，富人们都喜欢住在这里。南边是一座武馆，北边是一所富丽堂皇的大宅院。

east:西大街$zj#north:武馆大门$zj#south:财主大门$zj#west:西门

游方道人:look /d/quanzhen/npc/youfang
```

### go east -> d/city/xidajie1（raw_len=381）

```
你来到了 西大街 。

西大街
这是一条宽阔的青石板街道，向东西两头延伸。西大街是衙门所在，行人稀少，静悄悄地很是冷清。东边是一个热闹的广场。南边是兵营。北边就是衙门了。

east:中央广场$zj#north:衙门大门$zj#south:兵营大门$zj#west:西大街
```

### go east -> d/city/guangchang（raw_len=635）

```
你来到了 中央广场 。

中央广场
这里是城市的正中心，一个很宽阔的广场。中央有一棵大榕树，据传已有千年的树龄，是这座城市的历史见证。树干底部有一个很大的树洞。

east:东大街$zj#north:北大街$zj#northeast:圣贤堂$zj#northwest:聚义厅$zj#south:南大街$zj#southeast:黑市$zj#southwest:垃圾场$zj#west:西大街

李阿婆:look /d/city/npc/liapo$zj#挑战使:look /adm/npc/tiaoz

【树洞】:look 【树洞】$zj#武林楷模:look 武林楷模$zj#悬赏栏:look 悬赏栏
```

### go north -> d/city/beidajie1（raw_len=537）

```
你来到了 北大街 。

北大街
你走在一条繁忙的街道上，看着操着南腔北调的人们行色匆匆，许多人都往南边走去，那里有一个热闹的广场。东边是一家生意兴隆的客栈。西边是一家钱庄。

east:宝昌客栈$zj#north:北大街$zj#northeast:帮派之巅$zj#northwest:名人堂$zj#south:中央广场$zj#southeast:谷物加工厂$zj#southwest:谷物加工厂$zj#west:钱庄

欧阳克:look /kungfu/class/ouyang/ouyangke
```

### go northeast -> cmds/bz/zhong（raw_len=320）

```
你来到了 帮派之巅 。

帮派之巅
这里是帮战之巅，每当晚上9点25-29分各个帮派成员均会聚集于此，只为争夺帮派之首。

east:东部资源$zj#north:北部资源$zj#south:南部资源$zj#southwest:北大街$zj#west:西部资源
```

### go southwest -> d/city/beidajie1（raw_len=537）

```
你来到了 北大街 。

北大街
你走在一条繁忙的街道上，看着操着南腔北调的人们行色匆匆，许多人都往南边走去，那里有一个热闹的广场。东边是一家生意兴隆的客栈。西边是一家钱庄。

east:宝昌客栈$zj#north:北大街$zj#northeast:帮派之巅$zj#northwest:名人堂$zj#south:中央广场$zj#southeast:谷物加工厂$zj#southwest:谷物加工厂$zj#west:钱庄

欧阳克:look /kungfu/class/ouyang/ouyangke
```

### go north -> d/city/beidajie2（raw_len=369）

```
你来到了 北大街 。

北大街
这是一条宽阔的青石街道。北边是北城门通向城外，南边显得很繁忙。东边是一座两层的楼阁，正是“醉仙楼”。西边就是天下学武之人所共同敬仰的武庙了。

east:醉仙楼$zj#north:北门$zj#south:北大街$zj#west:武庙
```

### go north -> d/city/beimen（raw_len=547）

```
你来到了 北门 。

北门
这是北城门，因为曾经失火，到现在城墙还是黑乎乎的，因此白纸黑字的官府告示就显得特别现眼。北方是一片崇山峻岭，一条黄土小径在山里蜿蜒而上。

east:扬州驿站$zj#north:大驿道$zj#south:北大街$zj#west:草地

马超兴:look /kungfu/class/yunlong/ma$zj#武将:look /d/city/npc/wujiang$zj#官兵:look /d/city/npc/bing$zj#官兵:look /d/city/npc/bing

【告示】:look 【告示】
```

### go west -> d/huanghe/caodi1（raw_len=352）

```
你来到了 草地 。

草地
这里是一遍绿茵茵的草地，像是一方绿色的毯子铺在地上。草丛中开着一些不知名的小花，有红的、黄的，还有紫的。花瓣上、草叶上的露珠闪着晶莹的光。东面是扬州城的北门。

east:北门$zj#west:草地
```

### go west -> d/huanghe/caodi2（raw_len=322）

```
你来到了 草地 。

草地
这里是一遍绿茵茵的草地，像是一方绿色的毯子铺在地上。草丛中开着一些不知名的小花，有红的、黄的，还有紫的。花瓣上、草叶上的露珠闪着晶莹的光。

east:草地$zj#west:树林
```

### go west -> d/huanghe/shulin1（raw_len=389）

```
你来到了 树林 。

树林
树林里光线暗淡，只能听见头顶上传来一些鸟儿的啼鸣。偶而从茂密的叶间透过的一线光伴着落叶在飞舞。朽木腐烂的气味和身後传来野兽的啸声使人不觉犹豫了前进的脚步。林中立着一块牌子。

east:草地$zj#north:树林$zj#west:树林
```

### go north -> d/huanghe/shulin3（raw_len=363）

```
你来到了 树林 。

树林
树林里光线暗淡，只能听见头顶上传来一些鸟儿的啼鸣。偶而从茂密的叶间透过的一线光伴着落叶在飞舞。朽木腐烂的气味和身後传来野兽的啸声使人不觉犹豫了前进的脚步。

north:田地$zj#south:树林$zj#west:树林
```

### go north -> d/huanghe/tiandi1（raw_len=281）

```
你来到了 田地 。

田地
这里林木渐渐稀疏，不远处有一些村庄，炊烟袅袅升起。村庄周围是一块块的田地，田里有一些正在耕作的农人。

east:田地$zj#south:树林$zj#west:田地
```

### go east -> d/huanghe/tiandi3（raw_len=270）

```
你来到了 田地 。

田地
这里是一大片农田。不远处有一些村庄，炊烟袅袅升起。村庄周围是一块块的田地，田里有一些正在耕作的农人。

northeast:田地$zj#west:田地
```

### go northeast -> d/huanghe/tiandi4（raw_len=316）

```
你来到了 田地 。

田地
这里是一大片农田。不远处有一些村庄，炊烟袅袅升起。村庄周围是一块块的田地，田里有一些正在耕作的农人。村里不时传出一声声的犬吠。

north:黄河岸边$zj#southwest:田地
```

### go north -> d/huanghe/huanghe1（raw_len=357）

```
你来到了 黄河岸边 。

黄河岸边
这里是黄河岸边。黄河流淌到这里，已经泥沙浑浊了。黄色的河水在河床里翻滚着，咆哮着，卷起一个个巨大的漩窝。西边有个寨子。

east:黄河岸边$zj#north:渭汾流域$zj#south:田地$zj#west:黄河帮寨门
```

### go north -> d/huanghe/weifen（raw_len=301）

```
你来到了 渭汾流域 。

渭汾流域
汾河和渭河汇入黄河，增大了其水势，也带来了更多的泥沙。这里河东是晋，河西是陕。

north:黄河$zj#northeast:龙门渡口$zj#south:黄河岸边$zj#southwest:黄土路
```

### go north -> d/huanghe/huanghe_1（raw_len=266）

```
你来到了 黄河 。

黄河
黄河沿蒙古高原南边向东流淌，遇太行山脉的阻拦，便转头南下，形成晋陕的分界。东北方向好象有个渡口。

south:渭汾流域$zj#west:河套
```

### go west -> d/huanghe/hetao（raw_len=261）

```
你来到了 河套 。

河套
常言到“黄河九害，富了一套”。河套地区灌溉系统发达，土地肥沃，是种庄稼的好地方。

east:黄河$zj#southwest:黄土高原$zj#west:青城
```

### go southwest -> d/huanghe/huangtu（raw_len=407）

```
你来到了 黄土高原 。

黄土高原
黄河像一把厉刃将黄土高原切开。无数条小溪流夹带着泥沙汇入黄河，形成千沟万壑。沟壑之间的一块块平地叫做台塬。黄河沿蒙古高原南边向东流淌，遇太行山脉的阻拦，便转头南下，形成晋陕的分界。

northeast:河套$zj#southwest:黄河
```

### go southwest -> d/huanghe/huanghe_2（raw_len=315）

```
你来到了 黄河 。

黄河
黄河出了青海，经甘肃之后，向东受到黄土高原的阻挡，转而向东北流去。在流经黄土高原的过程中泥沙含量猛增，水色澄黄，就被称为黄河。

northeast:黄土高原$zj#west:黄河
```

### go west -> d/huanghe/huanghe_3（raw_len=406）

```
你来到了 黄河 。

黄河
葛水过了古浪，和源于酒泉西北的洪水河于新城合流。到了这里，河水的去势逐渐加强，挟带着千万吨的高原泥沙，势不可挡地向西南奔去。由于此处水流湍急，这里的鱼大多肉厚脂丰。名扬天下的黄河大鲤鱼即产于此。

east:黄河$zj#west:永登
```

### go west -> d/huanghe/yongdeng（raw_len=380）

```
你来到了 永登 。

永登
这里就是西北的军事重镇永登。一座孤城耸立在茫茫荒野之上。此城建于汉光武年间，据闻大将军霍去病曾在此练兵三年，后一举平定大西北。历代而来，这里都有军队长驻。

east:黄河$zj#north:古浪$zj#southup:土路$zj#west:客店
```

### look d/huanghe/yongdeng（raw_len=355）

```

永登
这里就是西北的军事重镇永登。一座孤城耸立在茫茫荒野之上。此城建于汉光武年间，据闻大将军霍去病曾在此练兵三年，后一举平定大西北。历代而来，这里都有军队长驻。

east:黄河$zj#north:古浪$zj#southup:土路$zj#west:客店
```

### go east -> d/huanghe/huanghe_3（raw_len=406）

```
你来到了 黄河 。

黄河
葛水过了古浪，和源于酒泉西北的洪水河于新城合流。到了这里，河水的去势逐渐加强，挟带着千万吨的高原泥沙，势不可挡地向西南奔去。由于此处水流湍急，这里的鱼大多肉厚脂丰。名扬天下的黄河大鲤鱼即产于此。

east:黄河$zj#west:永登
```

### go east -> d/huanghe/huanghe_2（raw_len=315）

```
你来到了 黄河 。

黄河
黄河出了青海，经甘肃之后，向东受到黄土高原的阻挡，转而向东北流去。在流经黄土高原的过程中泥沙含量猛增，水色澄黄，就被称为黄河。

northeast:黄土高原$zj#west:黄河
```

### go northeast -> d/huanghe/huangtu（raw_len=407）

```
你来到了 黄土高原 。

黄土高原
黄河像一把厉刃将黄土高原切开。无数条小溪流夹带着泥沙汇入黄河，形成千沟万壑。沟壑之间的一块块平地叫做台塬。黄河沿蒙古高原南边向东流淌，遇太行山脉的阻拦，便转头南下，形成晋陕的分界。

northeast:河套$zj#southwest:黄河
```

### go northeast -> d/huanghe/hetao（raw_len=261）

```
你来到了 河套 。

河套
常言到“黄河九害，富了一套”。河套地区灌溉系统发达，土地肥沃，是种庄稼的好地方。

east:黄河$zj#southwest:黄土高原$zj#west:青城
```

### go east -> d/huanghe/huanghe_1（raw_len=266）

```
你来到了 黄河 。

黄河
黄河沿蒙古高原南边向东流淌，遇太行山脉的阻拦，便转头南下，形成晋陕的分界。东北方向好象有个渡口。

south:渭汾流域$zj#west:河套
```

### go south -> d/huanghe/weifen（raw_len=301）

```
你来到了 渭汾流域 。

渭汾流域
汾河和渭河汇入黄河，增大了其水势，也带来了更多的泥沙。这里河东是晋，河西是陕。

north:黄河$zj#northeast:龙门渡口$zj#south:黄河岸边$zj#southwest:黄土路
```

### go south -> d/huanghe/huanghe1（raw_len=357）

```
你来到了 黄河岸边 。

黄河岸边
这里是黄河岸边。黄河流淌到这里，已经泥沙浑浊了。黄色的河水在河床里翻滚着，咆哮着，卷起一个个巨大的漩窝。西边有个寨子。

east:黄河岸边$zj#north:渭汾流域$zj#south:田地$zj#west:黄河帮寨门
```

### go south -> d/huanghe/tiandi4（raw_len=316）

```
你来到了 田地 。

田地
这里是一大片农田。不远处有一些村庄，炊烟袅袅升起。村庄周围是一块块的田地，田里有一些正在耕作的农人。村里不时传出一声声的犬吠。

north:黄河岸边$zj#southwest:田地
```

### go southwest -> d/huanghe/tiandi3（raw_len=270）

```
你来到了 田地 。

田地
这里是一大片农田。不远处有一些村庄，炊烟袅袅升起。村庄周围是一块块的田地，田里有一些正在耕作的农人。

northeast:田地$zj#west:田地
```

### go west -> d/huanghe/tiandi1（raw_len=281）

```
你来到了 田地 。

田地
这里林木渐渐稀疏，不远处有一些村庄，炊烟袅袅升起。村庄周围是一块块的田地，田里有一些正在耕作的农人。

east:田地$zj#south:树林$zj#west:田地
```

### go south -> d/huanghe/shulin3（raw_len=363）

```
你来到了 树林 。

树林
树林里光线暗淡，只能听见头顶上传来一些鸟儿的啼鸣。偶而从茂密的叶间透过的一线光伴着落叶在飞舞。朽木腐烂的气味和身後传来野兽的啸声使人不觉犹豫了前进的脚步。

north:田地$zj#south:树林$zj#west:树林
```

### go south -> d/huanghe/shulin1（raw_len=389）

```
你来到了 树林 。

树林
树林里光线暗淡，只能听见头顶上传来一些鸟儿的啼鸣。偶而从茂密的叶间透过的一线光伴着落叶在飞舞。朽木腐烂的气味和身後传来野兽的啸声使人不觉犹豫了前进的脚步。林中立着一块牌子。

east:草地$zj#north:树林$zj#west:树林
```

### go east -> d/huanghe/caodi2（raw_len=322）

```
你来到了 草地 。

草地
这里是一遍绿茵茵的草地，像是一方绿色的毯子铺在地上。草丛中开着一些不知名的小花，有红的、黄的，还有紫的。花瓣上、草叶上的露珠闪着晶莹的光。

east:草地$zj#west:树林
```

### go east -> d/huanghe/caodi1（raw_len=352）

```
你来到了 草地 。

草地
这里是一遍绿茵茵的草地，像是一方绿色的毯子铺在地上。草丛中开着一些不知名的小花，有红的、黄的，还有紫的。花瓣上、草叶上的露珠闪着晶莹的光。东面是扬州城的北门。

east:北门$zj#west:草地
```

### go east -> d/city/beimen（raw_len=547）

```
你来到了 北门 。

北门
这是北城门，因为曾经失火，到现在城墙还是黑乎乎的，因此白纸黑字的官府告示就显得特别现眼。北方是一片崇山峻岭，一条黄土小径在山里蜿蜒而上。

east:扬州驿站$zj#north:大驿道$zj#south:北大街$zj#west:草地

马超兴:look /kungfu/class/yunlong/ma$zj#武将:look /d/city/npc/wujiang$zj#官兵:look /d/city/npc/bing$zj#官兵:look /d/city/npc/bing

【告示】:look 【告示】
```

### go south -> d/city/beidajie2（raw_len=369）

```
你来到了 北大街 。

北大街
这是一条宽阔的青石街道。北边是北城门通向城外，南边显得很繁忙。东边是一座两层的楼阁，正是“醉仙楼”。西边就是天下学武之人所共同敬仰的武庙了。

east:醉仙楼$zj#north:北门$zj#south:北大街$zj#west:武庙
```

### go south -> d/city/beidajie1（raw_len=537）

```
你来到了 北大街 。

北大街
你走在一条繁忙的街道上，看着操着南腔北调的人们行色匆匆，许多人都往南边走去，那里有一个热闹的广场。东边是一家生意兴隆的客栈。西边是一家钱庄。

east:宝昌客栈$zj#north:北大街$zj#northeast:帮派之巅$zj#northwest:名人堂$zj#south:中央广场$zj#southeast:谷物加工厂$zj#southwest:谷物加工厂$zj#west:钱庄

欧阳克:look /kungfu/class/ouyang/ouyangke
```

### go south -> d/city/guangchang（raw_len=635）

```
你来到了 中央广场 。

中央广场
这里是城市的正中心，一个很宽阔的广场。中央有一棵大榕树，据传已有千年的树龄，是这座城市的历史见证。树干底部有一个很大的树洞。

east:东大街$zj#north:北大街$zj#northeast:圣贤堂$zj#northwest:聚义厅$zj#south:南大街$zj#southeast:黑市$zj#southwest:垃圾场$zj#west:西大街

李阿婆:look /d/city/npc/liapo$zj#挑战使:look /adm/npc/tiaoz

【树洞】:look 【树洞】$zj#武林楷模:look 武林楷模$zj#悬赏栏:look 悬赏栏
```

### go south -> d/city/nandajie1（raw_len=536）

```
你来到了 南大街 。

南大街
南大街乃是城里的繁华地段，一到晚上，一派灯红酒绿，尤为热闹。笑声、歌声、琴声、箫声，汇成一片送入了你的耳朵，你不禁心猿意马，很想就此停步享受一番。

east:当铺$zj#north:中央广场$zj#south:南大街$zj#west:大小房

小混混:look /d/city/npc/hunhun$zj#流氓:look /d/city/npc/liumang$zj#流氓:look /d/city/npc/liumang$zj#流氓头:look /d/city/npc/liumangtou
```

### go south -> d/city/nandajie2（raw_len=577）

```
你来到了 南大街 。

南大街
你走在一条繁华的街道上，向南北两头延伸。北边通往市中心，西边是一家顾客众多的茶馆，三教九流人士都在那里谈天说地。东边一座两层的楼房传来阵阵浪笑，那就是天下闻名的丽春院。

east:丽春院$zj#north:南大街$zj#south:南门$zj#west:春来茶馆

托钵僧:look /kungfu/class/shaolin/tuoboseng$zj#流氓:look /d/city/npc/liumang$zj#流氓:look /d/city/npc/liumang$zj#拾荒者:look /clone/npc/walker
```

### go south -> d/city/nanmen（raw_len=593）

```
你来到了 南门 。

南门
这是南城门，城墙被当成了广告牌，贴满了花花绿绿各行各业的广告，官府的告示因此不太显目。官兵们被近处的欢声笑语所吸引，似乎不是很认真在执勤。一条笔直的青石板大道向南北两边延伸。

east:草地$zj#north:南大街$zj#south:青石大道$zj#west:草地

武将:look /d/city/npc/wujiang$zj#官兵:look /d/city/npc/bing$zj#官兵:look /d/city/npc/bing$zj#史松:look /d/city/npc/shisong

【告示】:look 【告示】
```

### go south -> d/wudang/wdroad1（raw_len=342）

```
你来到了 青石大道 。

青石大道
你走在一条青石大道上，人来人往非常繁忙，不时地有人骑着马匆匆而过。大道两旁有一些小货摊，似乎是一处集市。北边通向扬州城。东南是一大片树林。

north:南门$zj#south:青石大道
```

### go south -> d/wudang/wdroad2（raw_len=287）

```
你来到了 青石大道 。

青石大道
你走在一条青石大道上，北边隐约可见到扬州城的城墙。此处往东南望去，可以看到一个市镇。

north:青石大道$zj#south:青石大道$zj#southeast:宜兴
```

### go south -> d/wudang/wdroad3（raw_len=195）

```
你来到了 青石大道 。

青石大道
你走在一条青石大道上，四周静悄悄的。

north:青石大道$zj#south:青石大道
```

### go south -> d/wudang/wdroad4（raw_len=341）

```
你来到了 青石大道 。

青石大道
你走在一条青石大道上，四周静悄悄的。西边是一条大道，东边是好大的一片树林。往南还有一条大道，掩映在密密的树林中。

east:树林$zj#north:青石大道$zj#southup:土路$zj#west:青石大道
```

### go west -> d/wudang/wdroad5（raw_len=409）

```
你来到了 青石大道 。

青石大道
你走在一条青石大道上，四周静悄悄的。四周是浓密的树林，阴森森的十分怕人。西北方就是陕鄂边界了。北边却是一片草地。抬头远望，隐隐约约能够看到武当山的影子，只令人想飞奔而上。

east:青石大道$zj#north:草地$zj#northwest:小路
```

### go northwest -> d/wudang/wdroad6（raw_len=295）

```
你来到了 小路 。

小路
这里是陕西境内的一条静悄悄的黄土路，两旁有些小土屋，疏疏落落的。路上行人很少，都行色匆匆地向前赶路。

south:小土屋$zj#southeast:青石大道$zj#west:小路
```

### go west -> d/wudang/wdroad7（raw_len=249）

```
你来到了 小路 。

小路
这里一条静悄悄的黄土路，两旁有些小土屋，疏疏落落的。路上行人很少，都行色匆匆向前赶路。

east:小路$zj#southwest:小路
```

### go southwest -> d/wudang/wdroad8（raw_len=273）

```
你来到了 小路 。

小路
这里是陕西境内。一条静悄悄的黄土路，两旁有些小土屋，疏疏落落的。但路上行人很少，都行色匆匆向前赶路。

northeast:小路$zj#west:三不管
```

### go west -> d/wudang/sanbuguan（raw_len=329）

```
你来到了 三不管 。

三不管
这里是四川、湖北与陕西的交界，俗称三不管。小土路的两旁有疏疏落落的农舍耕田，几只牛羊正在吃草。路上行人很少，都匆匆赶路。

east:小路$zj#southeast:黄土路$zj#southwest:大道
```

### look d/wudang/sanbuguan（raw_len=301）

```

三不管
这里是四川、湖北与陕西的交界，俗称三不管。小土路的两旁有疏疏落落的农舍耕田，几只牛羊正在吃草。路上行人很少，都匆匆赶路。

east:小路$zj#southeast:黄土路$zj#southwest:大道
```

### go east -> d/wudang/wdroad8（raw_len=273）

```
你来到了 小路 。

小路
这里是陕西境内。一条静悄悄的黄土路，两旁有些小土屋，疏疏落落的。但路上行人很少，都行色匆匆向前赶路。

northeast:小路$zj#west:三不管
```

### go northeast -> d/wudang/wdroad7（raw_len=249）

```
你来到了 小路 。

小路
这里一条静悄悄的黄土路，两旁有些小土屋，疏疏落落的。路上行人很少，都行色匆匆向前赶路。

east:小路$zj#southwest:小路
```

### go east -> d/wudang/wdroad6（raw_len=295）

```
你来到了 小路 。

小路
这里是陕西境内的一条静悄悄的黄土路，两旁有些小土屋，疏疏落落的。路上行人很少，都行色匆匆地向前赶路。

south:小土屋$zj#southeast:青石大道$zj#west:小路
```

### go southeast -> d/wudang/wdroad5（raw_len=409）

```
你来到了 青石大道 。

青石大道
你走在一条青石大道上，四周静悄悄的。四周是浓密的树林，阴森森的十分怕人。西北方就是陕鄂边界了。北边却是一片草地。抬头远望，隐隐约约能够看到武当山的影子，只令人想飞奔而上。

east:青石大道$zj#north:草地$zj#northwest:小路
```

### go east -> d/wudang/wdroad4（raw_len=341）

```
你来到了 青石大道 。

青石大道
你走在一条青石大道上，四周静悄悄的。西边是一条大道，东边是好大的一片树林。往南还有一条大道，掩映在密密的树林中。

east:树林$zj#north:青石大道$zj#southup:土路$zj#west:青石大道
```

### go north -> d/wudang/wdroad3（raw_len=195）

```
你来到了 青石大道 。

青石大道
你走在一条青石大道上，四周静悄悄的。

north:青石大道$zj#south:青石大道
```

### go north -> d/wudang/wdroad2（raw_len=287）

```
你来到了 青石大道 。

青石大道
你走在一条青石大道上，北边隐约可见到扬州城的城墙。此处往东南望去，可以看到一个市镇。

north:青石大道$zj#south:青石大道$zj#southeast:宜兴
```

### go north -> d/wudang/wdroad1（raw_len=342）

```
你来到了 青石大道 。

青石大道
你走在一条青石大道上，人来人往非常繁忙，不时地有人骑着马匆匆而过。大道两旁有一些小货摊，似乎是一处集市。北边通向扬州城。东南是一大片树林。

north:南门$zj#south:青石大道
```

### go north -> d/city/nanmen（raw_len=593）

```
你来到了 南门 。

南门
这是南城门，城墙被当成了广告牌，贴满了花花绿绿各行各业的广告，官府的告示因此不太显目。官兵们被近处的欢声笑语所吸引，似乎不是很认真在执勤。一条笔直的青石板大道向南北两边延伸。

east:草地$zj#north:南大街$zj#south:青石大道$zj#west:草地

武将:look /d/city/npc/wujiang$zj#官兵:look /d/city/npc/bing$zj#官兵:look /d/city/npc/bing$zj#史松:look /d/city/npc/shisong

【告示】:look 【告示】
```

### go north -> d/city/nandajie2（raw_len=577）

```
你来到了 南大街 。

南大街
你走在一条繁华的街道上，向南北两头延伸。北边通往市中心，西边是一家顾客众多的茶馆，三教九流人士都在那里谈天说地。东边一座两层的楼房传来阵阵浪笑，那就是天下闻名的丽春院。

east:丽春院$zj#north:南大街$zj#south:南门$zj#west:春来茶馆

托钵僧:look /kungfu/class/shaolin/tuoboseng$zj#流氓:look /d/city/npc/liumang$zj#流氓:look /d/city/npc/liumang$zj#拾荒者:look /clone/npc/walker
```

### go north -> d/city/nandajie1（raw_len=536）

```
你来到了 南大街 。

南大街
南大街乃是城里的繁华地段，一到晚上，一派灯红酒绿，尤为热闹。笑声、歌声、琴声、箫声，汇成一片送入了你的耳朵，你不禁心猿意马，很想就此停步享受一番。

east:当铺$zj#north:中央广场$zj#south:南大街$zj#west:大小房

小混混:look /d/city/npc/hunhun$zj#流氓:look /d/city/npc/liumang$zj#流氓:look /d/city/npc/liumang$zj#流氓头:look /d/city/npc/liumangtou
```

### go north -> d/city/guangchang（raw_len=635）

```
你来到了 中央广场 。

中央广场
这里是城市的正中心，一个很宽阔的广场。中央有一棵大榕树，据传已有千年的树龄，是这座城市的历史见证。树干底部有一个很大的树洞。

east:东大街$zj#north:北大街$zj#northeast:圣贤堂$zj#northwest:聚义厅$zj#south:南大街$zj#southeast:黑市$zj#southwest:垃圾场$zj#west:西大街

李阿婆:look /d/city/npc/liapo$zj#挑战使:look /adm/npc/tiaoz

【树洞】:look 【树洞】$zj#武林楷模:look 武林楷模$zj#悬赏栏:look 悬赏栏
```

### go west -> d/city/xidajie1（raw_len=381）

```
你来到了 西大街 。

西大街
这是一条宽阔的青石板街道，向东西两头延伸。西大街是衙门所在，行人稀少，静悄悄地很是冷清。东边是一个热闹的广场。南边是兵营。北边就是衙门了。

east:中央广场$zj#north:衙门大门$zj#south:兵营大门$zj#west:西大街
```

### go west -> d/city/xidajie2（raw_len=451）

```
你来到了 西大街 。

西大街
你走在西大街上，感到这里的街面要比别处的干净、整洁。大概因为靠近衙门、兵营可受保护的缘故，富人们都喜欢住在这里。南边是一座武馆，北边是一所富丽堂皇的大宅院。

east:西大街$zj#north:武馆大门$zj#south:财主大门$zj#west:西门

游方道人:look /d/quanzhen/npc/youfang
```

### go west -> d/city/ximen（raw_len=588）

```
你来到了 西门 。

西门
这是西城门，几年前曾经遭到土匪的攻打，因此显得有些破败。城门正上方勉勉强强可以认出“西门”两个大字，城墙上贴着几张通缉告示。一条笔直的青石板大道向东西两边延伸。西边是郊外，东边是城里。

east:西大街$zj#west:西门大道

武将:look /d/city/npc/wujiang$zj#官兵:look /d/city/npc/bing$zj#官兵:look /d/city/npc/bing$zj#封弓影:look /d/mingjiao/npc/fenggongying

【告示】:look 【告示】
```

### go west -> d/city/ximenroad（raw_len=459）

```
你来到了 西门大道 。

西门大道
这里是扬州西城门外大道。西通长安城，向东就是西门了。南边，新开了个武道大会场，每到比武之期，人声鼎沸，你不禁想去见识一下当今的成名人物。

east:西门$zj#south:武道场$zj#west:关洛道

男孩:look /d/village/npc/boy$zj#男孩:look /d/village/npc/boy$zj#男孩:look /d/village/npc/boy
```

### go west -> d/changan/road1（raw_len=259）

```
你来到了 关洛道 。

关洛道
这是一条宽阔笔直的官道，足可容得下十马并驰。往东通向脂粉之都的扬州，往西则直达长安城。

east:西门大道$zj#west:函谷关
```

### go west -> d/changan/hanguguan（raw_len=467）

```
你来到了 函谷关 。

函谷关
这里就是古函古关。它东起崤山，西接潼津，关设谷中。当年强秦一隅之地，制关东六国而不敢稍动，最后横扫天下，就是因为它据此，进可攻，退可守，乃天下形胜之处。老子西出化胡，也是在此留下两册道德经，千载以下，后人仍研读不尽。

east:关洛道$zj#south:草地$zj#west:大官道
```

### go west -> d/changan/road2（raw_len=305）

```
你来到了 大官道 。

大官道
这是一条宽阔笔直的官道，足可容得下十马并驰。往东通向函谷关，往西则直达长安城。北边有一条小路通往山里。

east:函谷关$zj#north:青石大道$zj#west:终南山口
```

### go west -> d/changan/zhongnan（raw_len=409）

```
你来到了 终南山口 。

终南山口
终南山又称太乙山，距长安城八十多里，素有“锦秀巨屏拱长安”之说。据传老子曾在山中讲经。这条大官道穿越终南山口，两面秀峰入云，这里却没有一条路可以上山。西面是往长安的大道，东面前往中原。

east:大官道$zj#west:大官道
```

### go west -> d/changan/road3（raw_len=247）

```
你来到了 大官道 。

大官道
这是一条宽阔笔直的官道，足可容得下十马并驰。往东通向函谷关，往西则直达长安城。

east:终南山口$zj#west:大官道
```

### go west -> d/changan/road4（raw_len=250）

```
你来到了 大官道 。

大官道
这是一条宽阔笔直的官道，足可容得下十马并驰。往东通向函谷关，往西则直达长安城。

east:大官道$zj#west:长安东城门
```

### go west -> d/changan/dong-chengmen（raw_len=430）

```
你来到了 长安东城门 。

长安东城门
长安城的东城门。这里的护城河既深又阔，而且城高墙厚，有一夫当关，万夫莫开之势，城内还驻扎了两营士兵，远看军营延绵，旌期似海，颇具慑人之势，仰望城楼，只见城楼高处满布哨兵，剑拔驽张，士气昂扬。   

east:大官道$zj#west:东安道口
```

### go west -> d/changan/dongan-daokou（raw_len=462）

```
你来到了 东安道口 。

东安道口
长安城自古是繁华胜地，为数代皇朝建都之地，又为盐商大贾所聚集，殷富甲于天下。东安道口是一个四通八达的路口，西方有一条大路通往冯诩道，东面是长安东城门，南北方向是连德大道。 

east:长安东城门$zj#north:连德大道$zj#south:连德大道$zj#southwest:兵营$zj#west:东安大道
```

### go west -> d/changan/dongan-dadao（raw_len=346）

```
你来到了 东安大道 。

东安大道
长安城的主街东安大道颇为热闹，除了本城的居民外，还有不少外来的旅客和商人。东安大道再向东就是长安城的连德道口、东城门，往西是故皇宫的冯诩道。

east:东安道口$zj#west:冯诩道
```

### go west -> d/changan/fengxu3（raw_len=348）

```
你来到了 冯诩道 。

冯诩道
冯诩道是长安城中心大街，青石板路笔直的伸展出去，一路上行人比肩，笙歌处处。景物之美，直如神仙境地。东面有一条大路通往长安城的东城门。

east:东安大道$zj#north:冯诩道$zj#south:冯诩道
```

### go south -> d/changan/fengxu4（raw_len=315）

```
你来到了 冯诩道 。

冯诩道
冯诩道是长安城中心大街，青石板路笔直的伸展出去，一路上行人比肩，笙歌处处。景物之美，直如神仙境地。东面是凌烟阁。

east:凌烟阁$zj#north:冯诩道$zj#south:冯诩道
```

### go south -> d/changan/fengxu5（raw_len=347）

```
你来到了 冯诩道 。

冯诩道
冯诩道是长安城中心大街，青石板路笔直的伸展出去，一路上行人比肩，笙歌处处。景物之美，直如神仙境地。西面是青龙街，东面是长安城的巡捕房。

east:巡捕房$zj#north:冯诩道$zj#west:青龙街
```

### go west -> d/changan/qinglong3（raw_len=443）

```
你来到了 青龙街 。

青龙街
青龙街是长安城中心大街，青石板路笔直的伸展出去，一路上行人比肩，笙歌处处。景物之美，直如神仙境地。南面就是长安府的总督衙门了。因为有它建在这里，所以这里的治安很好，大街上的行人也并不用为安全担心。

east:冯诩道$zj#south:衙门大门$zj#west:青龙街
```

### go west -> d/changan/qinglong2（raw_len=399）

```
你来到了 青龙街 。

青龙街
青龙街是长安城中心大街，青石板路笔直的伸展出去，一路上行人比肩，笙歌处处。景物之美，直如神仙境地。往北就是故皇宫的金水桥了，南面有一条大路通向长安城南门。

east:青龙街$zj#north:金水桥$zj#south:南安大道$zj#west:青龙街
```

### go south -> d/changan/nanan-dadao（raw_len=348）

```
你来到了 南安大道 。

南安大道
长安城的主街南安大道颇为热闹，除了本城的居民外，还有不少外来的旅客和商人。南安大道再向南就是长安城的南城门，往北是故皇宫的青龙街。

east:工部$zj#north:青龙街$zj#south:南安道口
```

### look d/changan/nanan-dadao（raw_len=317）

```

南安大道
长安城的主街南安大道颇为热闹，除了本城的居民外，还有不少外来的旅客和商人。南安大道再向南就是长安城的南城门，往北是故皇宫的青龙街。

east:工部$zj#north:青龙街$zj#south:南安道口
```

### go north -> d/changan/qinglong2（raw_len=399）

```
你来到了 青龙街 。

青龙街
青龙街是长安城中心大街，青石板路笔直的伸展出去，一路上行人比肩，笙歌处处。景物之美，直如神仙境地。往北就是故皇宫的金水桥了，南面有一条大路通向长安城南门。

east:青龙街$zj#north:金水桥$zj#south:南安大道$zj#west:青龙街
```

### go east -> d/changan/qinglong3（raw_len=443）

```
你来到了 青龙街 。

青龙街
青龙街是长安城中心大街，青石板路笔直的伸展出去，一路上行人比肩，笙歌处处。景物之美，直如神仙境地。南面就是长安府的总督衙门了。因为有它建在这里，所以这里的治安很好，大街上的行人也并不用为安全担心。

east:冯诩道$zj#south:衙门大门$zj#west:青龙街
```

### go east -> d/changan/fengxu5（raw_len=347）

```
你来到了 冯诩道 。

冯诩道
冯诩道是长安城中心大街，青石板路笔直的伸展出去，一路上行人比肩，笙歌处处。景物之美，直如神仙境地。西面是青龙街，东面是长安城的巡捕房。

east:巡捕房$zj#north:冯诩道$zj#west:青龙街
```

### go north -> d/changan/fengxu4（raw_len=315）

```
你来到了 冯诩道 。

冯诩道
冯诩道是长安城中心大街，青石板路笔直的伸展出去，一路上行人比肩，笙歌处处。景物之美，直如神仙境地。东面是凌烟阁。

east:凌烟阁$zj#north:冯诩道$zj#south:冯诩道
```

### go north -> d/changan/fengxu3（raw_len=348）

```
你来到了 冯诩道 。

冯诩道
冯诩道是长安城中心大街，青石板路笔直的伸展出去，一路上行人比肩，笙歌处处。景物之美，直如神仙境地。东面有一条大路通往长安城的东城门。

east:东安大道$zj#north:冯诩道$zj#south:冯诩道
```

### go east -> d/changan/dongan-dadao（raw_len=346）

```
你来到了 东安大道 。

东安大道
长安城的主街东安大道颇为热闹，除了本城的居民外，还有不少外来的旅客和商人。东安大道再向东就是长安城的连德道口、东城门，往西是故皇宫的冯诩道。

east:东安道口$zj#west:冯诩道
```

### go east -> d/changan/dongan-daokou（raw_len=462）

```
你来到了 东安道口 。

东安道口
长安城自古是繁华胜地，为数代皇朝建都之地，又为盐商大贾所聚集，殷富甲于天下。东安道口是一个四通八达的路口，西方有一条大路通往冯诩道，东面是长安东城门，南北方向是连德大道。 

east:长安东城门$zj#north:连德大道$zj#south:连德大道$zj#southwest:兵营$zj#west:东安大道
```

### go east -> d/changan/dong-chengmen（raw_len=430）

```
你来到了 长安东城门 。

长安东城门
长安城的东城门。这里的护城河既深又阔，而且城高墙厚，有一夫当关，万夫莫开之势，城内还驻扎了两营士兵，远看军营延绵，旌期似海，颇具慑人之势，仰望城楼，只见城楼高处满布哨兵，剑拔驽张，士气昂扬。   

east:大官道$zj#west:东安道口
```

### go east -> d/changan/road4（raw_len=250）

```
你来到了 大官道 。

大官道
这是一条宽阔笔直的官道，足可容得下十马并驰。往东通向函谷关，往西则直达长安城。

east:大官道$zj#west:长安东城门
```

### go east -> d/changan/road3（raw_len=247）

```
你来到了 大官道 。

大官道
这是一条宽阔笔直的官道，足可容得下十马并驰。往东通向函谷关，往西则直达长安城。

east:终南山口$zj#west:大官道
```

### go east -> d/changan/zhongnan（raw_len=409）

```
你来到了 终南山口 。

终南山口
终南山又称太乙山，距长安城八十多里，素有“锦秀巨屏拱长安”之说。据传老子曾在山中讲经。这条大官道穿越终南山口，两面秀峰入云，这里却没有一条路可以上山。西面是往长安的大道，东面前往中原。

east:大官道$zj#west:大官道
```

### go east -> d/changan/road2（raw_len=305）

```
你来到了 大官道 。

大官道
这是一条宽阔笔直的官道，足可容得下十马并驰。往东通向函谷关，往西则直达长安城。北边有一条小路通往山里。

east:函谷关$zj#north:青石大道$zj#west:终南山口
```

### go east -> d/changan/hanguguan（raw_len=467）

```
你来到了 函谷关 。

函谷关
这里就是古函古关。它东起崤山，西接潼津，关设谷中。当年强秦一隅之地，制关东六国而不敢稍动，最后横扫天下，就是因为它据此，进可攻，退可守，乃天下形胜之处。老子西出化胡，也是在此留下两册道德经，千载以下，后人仍研读不尽。

east:关洛道$zj#south:草地$zj#west:大官道
```

### go east -> d/changan/road1（raw_len=259）

```
你来到了 关洛道 。

关洛道
这是一条宽阔笔直的官道，足可容得下十马并驰。往东通向脂粉之都的扬州，往西则直达长安城。

east:西门大道$zj#west:函谷关
```

### go east -> d/city/ximenroad（raw_len=459）

```
你来到了 西门大道 。

西门大道
这里是扬州西城门外大道。西通长安城，向东就是西门了。南边，新开了个武道大会场，每到比武之期，人声鼎沸，你不禁想去见识一下当今的成名人物。

east:西门$zj#south:武道场$zj#west:关洛道

男孩:look /d/village/npc/boy$zj#男孩:look /d/village/npc/boy$zj#男孩:look /d/village/npc/boy
```

### go east -> d/city/ximen（raw_len=588）

```
你来到了 西门 。

西门
这是西城门，几年前曾经遭到土匪的攻打，因此显得有些破败。城门正上方勉勉强强可以认出“西门”两个大字，城墙上贴着几张通缉告示。一条笔直的青石板大道向东西两边延伸。西边是郊外，东边是城里。

east:西大街$zj#west:西门大道

武将:look /d/city/npc/wujiang$zj#官兵:look /d/city/npc/bing$zj#官兵:look /d/city/npc/bing$zj#封弓影:look /d/mingjiao/npc/fenggongying

【告示】:look 【告示】
```

### go east -> d/city/xidajie2（raw_len=451）

```
你来到了 西大街 。

西大街
你走在西大街上，感到这里的街面要比别处的干净、整洁。大概因为靠近衙门、兵营可受保护的缘故，富人们都喜欢住在这里。南边是一座武馆，北边是一所富丽堂皇的大宅院。

east:西大街$zj#north:武馆大门$zj#south:财主大门$zj#west:西门

游方道人:look /d/quanzhen/npc/youfang
```

### go east -> d/city/xidajie1（raw_len=381）

```
你来到了 西大街 。

西大街
这是一条宽阔的青石板街道，向东西两头延伸。西大街是衙门所在，行人稀少，静悄悄地很是冷清。东边是一个热闹的广场。南边是兵营。北边就是衙门了。

east:中央广场$zj#north:衙门大门$zj#south:兵营大门$zj#west:西大街
```

### go east -> d/city/guangchang（raw_len=635）

```
你来到了 中央广场 。

中央广场
这里是城市的正中心，一个很宽阔的广场。中央有一棵大榕树，据传已有千年的树龄，是这座城市的历史见证。树干底部有一个很大的树洞。

east:东大街$zj#north:北大街$zj#northeast:圣贤堂$zj#northwest:聚义厅$zj#south:南大街$zj#southeast:黑市$zj#southwest:垃圾场$zj#west:西大街

李阿婆:look /d/city/npc/liapo$zj#挑战使:look /adm/npc/tiaoz

【树洞】:look 【树洞】$zj#武林楷模:look 武林楷模$zj#悬赏栏:look 悬赏栏
```

### go north -> d/city/beidajie1（raw_len=537）

```
你来到了 北大街 。

北大街
你走在一条繁忙的街道上，看着操着南腔北调的人们行色匆匆，许多人都往南边走去，那里有一个热闹的广场。东边是一家生意兴隆的客栈。西边是一家钱庄。

east:宝昌客栈$zj#north:北大街$zj#northeast:帮派之巅$zj#northwest:名人堂$zj#south:中央广场$zj#southeast:谷物加工厂$zj#southwest:谷物加工厂$zj#west:钱庄

欧阳克:look /kungfu/class/ouyang/ouyangke
```

### go north -> d/city/beidajie2（raw_len=369）

```
你来到了 北大街 。

北大街
这是一条宽阔的青石街道。北边是北城门通向城外，南边显得很繁忙。东边是一座两层的楼阁，正是“醉仙楼”。西边就是天下学武之人所共同敬仰的武庙了。

east:醉仙楼$zj#north:北门$zj#south:北大街$zj#west:武庙
```

### go north -> d/city/beimen（raw_len=547）

```
你来到了 北门 。

北门
这是北城门，因为曾经失火，到现在城墙还是黑乎乎的，因此白纸黑字的官府告示就显得特别现眼。北方是一片崇山峻岭，一条黄土小径在山里蜿蜒而上。

east:扬州驿站$zj#north:大驿道$zj#south:北大街$zj#west:草地

马超兴:look /kungfu/class/yunlong/ma$zj#武将:look /d/city/npc/wujiang$zj#官兵:look /d/city/npc/bing$zj#官兵:look /d/city/npc/bing

【告示】:look 【告示】
```

### go west -> d/huanghe/caodi1（raw_len=352）

```
你来到了 草地 。

草地
这里是一遍绿茵茵的草地，像是一方绿色的毯子铺在地上。草丛中开着一些不知名的小花，有红的、黄的，还有紫的。花瓣上、草叶上的露珠闪着晶莹的光。东面是扬州城的北门。

east:北门$zj#west:草地
```

### go west -> d/huanghe/caodi2（raw_len=322）

```
你来到了 草地 。

草地
这里是一遍绿茵茵的草地，像是一方绿色的毯子铺在地上。草丛中开着一些不知名的小花，有红的、黄的，还有紫的。花瓣上、草叶上的露珠闪着晶莹的光。

east:草地$zj#west:树林
```

### go west -> d/huanghe/shulin1（raw_len=389）

```
你来到了 树林 。

树林
树林里光线暗淡，只能听见头顶上传来一些鸟儿的啼鸣。偶而从茂密的叶间透过的一线光伴着落叶在飞舞。朽木腐烂的气味和身後传来野兽的啸声使人不觉犹豫了前进的脚步。林中立着一块牌子。

east:草地$zj#north:树林$zj#west:树林
```

### go north -> d/huanghe/shulin3（raw_len=363）

```
你来到了 树林 。

树林
树林里光线暗淡，只能听见头顶上传来一些鸟儿的啼鸣。偶而从茂密的叶间透过的一线光伴着落叶在飞舞。朽木腐烂的气味和身後传来野兽的啸声使人不觉犹豫了前进的脚步。

north:田地$zj#south:树林$zj#west:树林
```

### go north -> d/huanghe/tiandi1（raw_len=281）

```
你来到了 田地 。

田地
这里林木渐渐稀疏，不远处有一些村庄，炊烟袅袅升起。村庄周围是一块块的田地，田里有一些正在耕作的农人。

east:田地$zj#south:树林$zj#west:田地
```

### go east -> d/huanghe/tiandi3（raw_len=270）

```
你来到了 田地 。

田地
这里是一大片农田。不远处有一些村庄，炊烟袅袅升起。村庄周围是一块块的田地，田里有一些正在耕作的农人。

northeast:田地$zj#west:田地
```

### go northeast -> d/huanghe/tiandi4（raw_len=316）

```
你来到了 田地 。

田地
这里是一大片农田。不远处有一些村庄，炊烟袅袅升起。村庄周围是一块块的田地，田里有一些正在耕作的农人。村里不时传出一声声的犬吠。

north:黄河岸边$zj#southwest:田地
```

### look d/huanghe/tiandi4（raw_len=291）

```

田地
这里是一大片农田。不远处有一些村庄，炊烟袅袅升起。村庄周围是一块块的田地，田里有一些正在耕作的农人。村里不时传出一声声的犬吠。

north:黄河岸边$zj#southwest:田地
```

### go southwest -> d/huanghe/tiandi3（raw_len=270）

```
你来到了 田地 。

田地
这里是一大片农田。不远处有一些村庄，炊烟袅袅升起。村庄周围是一块块的田地，田里有一些正在耕作的农人。

northeast:田地$zj#west:田地
```

### go west -> d/huanghe/tiandi1（raw_len=281）

```
你来到了 田地 。

田地
这里林木渐渐稀疏，不远处有一些村庄，炊烟袅袅升起。村庄周围是一块块的田地，田里有一些正在耕作的农人。

east:田地$zj#south:树林$zj#west:田地
```

### go south -> d/huanghe/shulin3（raw_len=363）

```
你来到了 树林 。

树林
树林里光线暗淡，只能听见头顶上传来一些鸟儿的啼鸣。偶而从茂密的叶间透过的一线光伴着落叶在飞舞。朽木腐烂的气味和身後传来野兽的啸声使人不觉犹豫了前进的脚步。

north:田地$zj#south:树林$zj#west:树林
```

### go south -> d/huanghe/shulin1（raw_len=389）

```
你来到了 树林 。

树林
树林里光线暗淡，只能听见头顶上传来一些鸟儿的啼鸣。偶而从茂密的叶间透过的一线光伴着落叶在飞舞。朽木腐烂的气味和身後传来野兽的啸声使人不觉犹豫了前进的脚步。林中立着一块牌子。

east:草地$zj#north:树林$zj#west:树林
```

### go east -> d/huanghe/caodi2（raw_len=322）

```
你来到了 草地 。

草地
这里是一遍绿茵茵的草地，像是一方绿色的毯子铺在地上。草丛中开着一些不知名的小花，有红的、黄的，还有紫的。花瓣上、草叶上的露珠闪着晶莹的光。

east:草地$zj#west:树林
```

### go east -> d/huanghe/caodi1（raw_len=352）

```
你来到了 草地 。

草地
这里是一遍绿茵茵的草地，像是一方绿色的毯子铺在地上。草丛中开着一些不知名的小花，有红的、黄的，还有紫的。花瓣上、草叶上的露珠闪着晶莹的光。东面是扬州城的北门。

east:北门$zj#west:草地
```

### go east -> d/city/beimen（raw_len=547）

```
你来到了 北门 。

北门
这是北城门，因为曾经失火，到现在城墙还是黑乎乎的，因此白纸黑字的官府告示就显得特别现眼。北方是一片崇山峻岭，一条黄土小径在山里蜿蜒而上。

east:扬州驿站$zj#north:大驿道$zj#south:北大街$zj#west:草地

马超兴:look /kungfu/class/yunlong/ma$zj#武将:look /d/city/npc/wujiang$zj#官兵:look /d/city/npc/bing$zj#官兵:look /d/city/npc/bing

【告示】:look 【告示】
```

### go south -> d/city/beidajie2（raw_len=369）

```
你来到了 北大街 。

北大街
这是一条宽阔的青石街道。北边是北城门通向城外，南边显得很繁忙。东边是一座两层的楼阁，正是“醉仙楼”。西边就是天下学武之人所共同敬仰的武庙了。

east:醉仙楼$zj#north:北门$zj#south:北大街$zj#west:武庙
```

### go south -> d/city/beidajie1（raw_len=537）

```
你来到了 北大街 。

北大街
你走在一条繁忙的街道上，看着操着南腔北调的人们行色匆匆，许多人都往南边走去，那里有一个热闹的广场。东边是一家生意兴隆的客栈。西边是一家钱庄。

east:宝昌客栈$zj#north:北大街$zj#northeast:帮派之巅$zj#northwest:名人堂$zj#south:中央广场$zj#southeast:谷物加工厂$zj#southwest:谷物加工厂$zj#west:钱庄

欧阳克:look /kungfu/class/ouyang/ouyangke
```

### go south -> d/city/guangchang（raw_len=635）

```
你来到了 中央广场 。

中央广场
这里是城市的正中心，一个很宽阔的广场。中央有一棵大榕树，据传已有千年的树龄，是这座城市的历史见证。树干底部有一个很大的树洞。

east:东大街$zj#north:北大街$zj#northeast:圣贤堂$zj#northwest:聚义厅$zj#south:南大街$zj#southeast:黑市$zj#southwest:垃圾场$zj#west:西大街

李阿婆:look /d/city/npc/liapo$zj#挑战使:look /adm/npc/tiaoz

【树洞】:look 【树洞】$zj#武林楷模:look 武林楷模$zj#悬赏栏:look 悬赏栏
```

### go west -> d/city/xidajie1（raw_len=381）

```
你来到了 西大街 。

西大街
这是一条宽阔的青石板街道，向东西两头延伸。西大街是衙门所在，行人稀少，静悄悄地很是冷清。东边是一个热闹的广场。南边是兵营。北边就是衙门了。

east:中央广场$zj#north:衙门大门$zj#south:兵营大门$zj#west:西大街
```

### go west -> d/city/xidajie2（raw_len=451）

```
你来到了 西大街 。

西大街
你走在西大街上，感到这里的街面要比别处的干净、整洁。大概因为靠近衙门、兵营可受保护的缘故，富人们都喜欢住在这里。南边是一座武馆，北边是一所富丽堂皇的大宅院。

east:西大街$zj#north:武馆大门$zj#south:财主大门$zj#west:西门

游方道人:look /d/quanzhen/npc/youfang
```

### go west -> d/city/ximen（raw_len=588）

```
你来到了 西门 。

西门
这是西城门，几年前曾经遭到土匪的攻打，因此显得有些破败。城门正上方勉勉强强可以认出“西门”两个大字，城墙上贴着几张通缉告示。一条笔直的青石板大道向东西两边延伸。西边是郊外，东边是城里。

east:西大街$zj#west:西门大道

武将:look /d/city/npc/wujiang$zj#官兵:look /d/city/npc/bing$zj#官兵:look /d/city/npc/bing$zj#封弓影:look /d/mingjiao/npc/fenggongying

【告示】:look 【告示】
```

### go west -> d/city/ximenroad（raw_len=459）

```
你来到了 西门大道 。

西门大道
这里是扬州西城门外大道。西通长安城，向东就是西门了。南边，新开了个武道大会场，每到比武之期，人声鼎沸，你不禁想去见识一下当今的成名人物。

east:西门$zj#south:武道场$zj#west:关洛道

男孩:look /d/village/npc/boy$zj#男孩:look /d/village/npc/boy$zj#男孩:look /d/village/npc/boy
```

### go west -> d/changan/road1（raw_len=259）

```
你来到了 关洛道 。

关洛道
这是一条宽阔笔直的官道，足可容得下十马并驰。往东通向脂粉之都的扬州，往西则直达长安城。

east:西门大道$zj#west:函谷关
```

### go west -> d/changan/hanguguan（raw_len=467）

```
你来到了 函谷关 。

函谷关
这里就是古函古关。它东起崤山，西接潼津，关设谷中。当年强秦一隅之地，制关东六国而不敢稍动，最后横扫天下，就是因为它据此，进可攻，退可守，乃天下形胜之处。老子西出化胡，也是在此留下两册道德经，千载以下，后人仍研读不尽。

east:关洛道$zj#south:草地$zj#west:大官道
```

### go west -> d/changan/road2（raw_len=305）

```
你来到了 大官道 。

大官道
这是一条宽阔笔直的官道，足可容得下十马并驰。往东通向函谷关，往西则直达长安城。北边有一条小路通往山里。

east:函谷关$zj#north:青石大道$zj#west:终南山口
```

### go west -> d/changan/zhongnan（raw_len=409）

```
你来到了 终南山口 。

终南山口
终南山又称太乙山，距长安城八十多里，素有“锦秀巨屏拱长安”之说。据传老子曾在山中讲经。这条大官道穿越终南山口，两面秀峰入云，这里却没有一条路可以上山。西面是往长安的大道，东面前往中原。

east:大官道$zj#west:大官道
```

### go west -> d/changan/road3（raw_len=247）

```
你来到了 大官道 。

大官道
这是一条宽阔笔直的官道，足可容得下十马并驰。往东通向函谷关，往西则直达长安城。

east:终南山口$zj#west:大官道
```

### go west -> d/changan/road4（raw_len=250）

```
你来到了 大官道 。

大官道
这是一条宽阔笔直的官道，足可容得下十马并驰。往东通向函谷关，往西则直达长安城。

east:大官道$zj#west:长安东城门
```

### go west -> d/changan/dong-chengmen（raw_len=430）

```
你来到了 长安东城门 。

长安东城门
长安城的东城门。这里的护城河既深又阔，而且城高墙厚，有一夫当关，万夫莫开之势，城内还驻扎了两营士兵，远看军营延绵，旌期似海，颇具慑人之势，仰望城楼，只见城楼高处满布哨兵，剑拔驽张，士气昂扬。   

east:大官道$zj#west:东安道口
```

### go west -> d/changan/dongan-daokou（raw_len=462）

```
你来到了 东安道口 。

东安道口
长安城自古是繁华胜地，为数代皇朝建都之地，又为盐商大贾所聚集，殷富甲于天下。东安道口是一个四通八达的路口，西方有一条大路通往冯诩道，东面是长安东城门，南北方向是连德大道。 

east:长安东城门$zj#north:连德大道$zj#south:连德大道$zj#southwest:兵营$zj#west:东安大道
```

### go south -> d/changan/liande-dadao4（raw_len=423）

```
你来到了 连德大道 。

连德大道
城内街道，以南北三条并行的大街，和东西的二条主街互相交错而成。五条大街在这清朗的夜初，却见人来车往，灯火通明，别有一番热闹。其他小街横巷，则依这些主街交错布置，井然有序。东面是一座城隍庙。

north:东安道口$zj#south:连德大道
```

### go south -> d/changan/liande-dadao5（raw_len=417）

```
你来到了 连德大道 。

连德大道
城内街道，以南北三条并行的大街，和东西的二条主街互相交错而成。五条大街在这清朗的夜初，却见人来车往，灯火通明，别有一番热闹。其他小街横巷，则依这些主街交错布置，井然有序。

east:萧家前院$zj#north:连德大道$zj#south:连德南口
```

### go south -> d/changan/liande-nankou（raw_len=387）

```
你来到了 连德南口 。

连德南口
华瑞街的东尽头，一根三丈多高的旗杆之上，挑起了四盏斗大的灯笼，每当暮色降临，这里灯火通明。南面有一家小酒馆，里面隐隐传来划拳行令的声音。北方通向连德大道。

north:连德大道$zj#south:小酒馆$zj#west:华瑞街
```

### go west -> d/changan/huarui6（raw_len=444）

```
你来到了 华瑞街 。

华瑞街
华瑞街是长安城南一条东西向的大道，也是长安城的居民区。一条碎石子铺成的街坊，南边可见一些民居住宅，街头有炊烟袅袅飘来青柴的香味。不远处传来家家户户舂米的声音，还有大户人家榨香油的醇香味。

east:连德南口$zj#north:土娼馆$zj#south:民居$zj#west:华瑞街
```

### go west -> d/changan/huarui5（raw_len=498）

```
你来到了 华瑞街 。

华瑞街
华瑞街是长安城南一条东西向的大道，也是长安城的居民区。一条碎石子铺成的街坊，南边可见一些民居住宅，街头有炊烟袅袅飘来青柴的香味。不远处传来家家户户舂米的声音，还有大户人家榨香油的醇香味。路边三五个小孩正在拍手唱歌玩耍着。　　

east:华瑞街$zj#north:杂货铺$zj#south:民居$zj#west:华瑞街
```

### go west -> d/changan/huarui4（raw_len=465）

```
你来到了 华瑞街 。

华瑞街
华瑞街是长安城南一条东西向的大道，也是长安城的居民区。一条碎石子铺成的街坊，南边可见一些民居住宅，北面是小镜湖，街头有炊烟袅袅飘来青柴的香味。不远处传来家家户户舂米的声音，还有大户人家榨香油的醇香味。

east:华瑞街$zj#north:小镜湖$zj#south:民居$zj#west:南安道口
```

### go west -> d/changan/nanan-daokou（raw_len=488）

```
你来到了 南安道口 。

南安道口
长安城自古是繁华胜地，为数代皇朝建都之地，又为盐商大贾所聚集，殷富甲于天下。南安道口是一个四通八达的路口，东西方向通往华瑞街，南面是长安南城门，北方有一条大路通到故皇宫的金水桥。 

east:华瑞街$zj#north:南安大道$zj#northeast:兵营$zj#northwest:兵营$zj#south:长安南城门$zj#west:华瑞街
```

### go west -> d/changan/huarui3（raw_len=465）

```
你来到了 华瑞街 。

华瑞街
华瑞街是长安城南一条东西向的大道，也是长安城的居民区。一条碎石子铺成的街坊，南边可见一些民居住宅，北面是一家花店，街头有炊烟袅袅飘来青柴的香味。不远处传来家家户户舂米的声音，还有大户人家榨香油的醇香味。

east:南安道口$zj#north:花店$zj#south:民居$zj#west:华瑞街
```

### go west -> d/changan/huarui2（raw_len=465）

```
你来到了 华瑞街 。

华瑞街
华瑞街是长安城南一条东西向的大道，也是长安城的居民区。一条碎石子铺成的街坊，南边可见一些民居住宅，北面是一家小面馆，街头有炊烟袅袅飘来青柴的香味。不远处传来家家户户舂米的声音，还有大户人家榨香油的醇香味。

east:华瑞街$zj#north:面馆$zj#south:民居$zj#west:华瑞街
```

### go north -> d/changan/mianguan（raw_len=383）

```
你来到了 面馆 。

面馆
据说这面馆十几年前就在这里了，而且不论刮风下雨，不论过年过节，这面馆从未休息过一天。所以城里的夜游神都放心得很，因为就算回家老婆不开门，至少还可以在老张的面馆里吃上一碗热气腾腾的牛肉面。

south:华瑞街
```

### look d/changan/mianguan（raw_len=358）

```

面馆
据说这面馆十几年前就在这里了，而且不论刮风下雨，不论过年过节，这面馆从未休息过一天。所以城里的夜游神都放心得很，因为就算回家老婆不开门，至少还可以在老张的面馆里吃上一碗热气腾腾的牛肉面。

south:华瑞街
```
