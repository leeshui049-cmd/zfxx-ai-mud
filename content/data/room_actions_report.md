# 房间 action_list 抽取报告

- 扫描已接入房间：908
- 带 action_list 的房间：45
- 条目：61（ASCII 55 / 英文动词+中文参数 6 / 纯中文 0）
- 移动类：静态 12 / 运行时 4
- 纯交互：25；菜单：12；全局命令未移植：7；未解析：1
- 已实现：12；已登记未实现：49

## 静态移动（已实现，逐条）

| 房间 | 标签 | 命令 | 目标 | 条件 | 源码 |
| --- | --- | --- | --- | --- | --- |
| d/city/mrtroom.c | 退出挑战 | exit | d/city/mingrt | — | d/city/mrtroom.c:9 |
| d/city/wudou.c | 进入擂台 | wudou | d/city/leitai2 | — | d/city/wudou.c:13 |
| d/city/wuguan/citang.c | 钻洞 | zuan dong | d/city/wuguan/houyuan2 | — | d/city/wuguan/citang.c:23 |
| d/city/wuguan/houyuan2.c | 跳窗 | tiao chuang | d/city/wuguan/woshi | dodge>=100 | d/city/wuguan/houyuan2.c:17 |
| d/city/wuguan/houyuan2.c | 钻洞 | zuan dong | d/city/wuguan/citang | — | d/city/wuguan/houyuan2.c:18 |
| d/city/wuguan/woshi.c | 跳窗 | tiao chuang | d/city/wuguan/houyuan2 | dodge>=100 | d/city/wuguan/woshi.c:22 |
| d/fuben/tiaozhan/enter.c | 退出挑战 | quits | d/city/guangchang | — | d/fuben/tiaozhan/enter.c:17 |
| d/fuben/tiaozhan/enter1.c | 退出挑战 | quits | d/city/guangchang | — | d/fuben/tiaozhan/enter1.c:17 |
| d/fuben/tiaozhan/enter2.c | 退出挑战 | quits | d/city/guangchang | — | d/fuben/tiaozhan/enter2.c:17 |
| d/fuben/tiaozhan/enter3.c | 退出挑战 | quits | d/city/guangchang | — | d/fuben/tiaozhan/enter3.c:17 |
| d/fuben/tiaozhan/enter4.c | 退出挑战 | quits | d/city/guangchang | — | d/fuben/tiaozhan/enter4.c:17 |
| d/fuben/tiaozhan/enter5.c | 退出挑战 | quits | d/city/guangchang | — | d/fuben/tiaozhan/enter5.c:17 |

## 中文/其它别名动词（add_action 与 action_list 首词不同）

| 房间 | 按钮命令 | 处理函数 | 别名动词 | 源码 |
| --- | --- | --- | --- | --- |
| d/city/wuguan/caidi.c | `chu 草` | do_chu | 锄 | d/city/wuguan/caidi.c:26 |
| d/city/wuguan/caiyuan.c | `jiao 水` | do_jiao | 浇 | d/city/wuguan/caiyuan.c:27 |
| d/city/wuguan/chaifang.c | `pi 柴` | do_pi | 劈 | d/city/wuguan/chaifang.c:27 |
| d/city/wuguan/houyuan2.c | `tiao chuang` | do_jump | jump | d/city/wuguan/houyuan2.c:17 |
| d/city/wuguan/mafang.c | `clean 马房` | do_sao | sao | d/city/wuguan/mafang.c:25 |
| d/city/wuguan/mufang.c | `ju 木头` | do_ju | 锯 | d/city/wuguan/mufang.c:26 |
| d/city/wuguan/shuifang.c | `tiao 水` | do_tiao | 挑 | d/city/wuguan/shuifang.c:31 |
| d/city/wuguan/woshi.c | `tiao chuang` | do_jump | jump | d/city/wuguan/woshi.c:22 |

## 全部条目

| 房间 | 标签 | 命令 | 类型 | 处理函数 | 是否移动 | 源码 |
| --- | --- | --- | --- | --- | --- | --- |
| cmds/bz/zhong.c | 报名帮战 | `bmbz` | interaction | do_bmbz | 否 | cmds/bz/zhong.c:24 |
| cmds/bz/zhong.c | 查看资源 | `lookzy` | menu | do_lookzy | 否 | cmds/bz/zhong.c:25 |
| d/changan/prison.c | 打点狱卒 | `maitong` | menu | maitong_yuzu | 否 | d/changan/prison.c:12 |
| d/changan/prison.c | 查看时间 | `ptime` | interaction | cha_ptime | 否 | d/changan/prison.c:13 |
| d/city/bang/a1.c | 占据圣地 | `zaoh` | interaction | do_list | 否 | d/city/bang/a1.c:18 |
| d/city/banghui.c | 建立帮会 | `banghui create` | global_command | banghui | 否 | d/city/banghui.c:15 |
| d/city/gbxiaowu.c | 武学真解 | `zhenjie dragon-strike` | global_command | zhenjie | 否 | d/city/gbxiaowu.c:25 |
| d/city/guangchang.c | 开服助力 | `kaifu_zhuli` | menu | do_kaifu | 否 | d/city/guangchang.c:25 |
| d/city/heishi.c | 寄售物品 | `jishou` | interaction | do_stock | 否 | d/city/heishi.c:14 |
| d/city/heishi.c | 物品列表 | `jylist` | interaction | do_list | 否 | d/city/heishi.c:15 |
| d/city/heishi.c | 购买图纸 | `shoptuzhi` | global_command | shoptuzhi | 否 | d/city/heishi.c:17 |
| d/city/kedian.c | 新手拜师 | `do_fly` | menu | do_fly | 否 | d/city/kedian.c:33 |
| d/city/mingrt.c | 江湖留名 | `mrt` | global_command | mrt | 否 | d/city/mingrt.c:17 |
| d/city/mrtroom.c | 退出挑战 | `exit` | static_move | do_exit | 静态→d/city/mingrt | d/city/mrtroom.c:9 |
| d/city/shengxiantang.c | 寻求师傅 | `xunshi` | menu | do_xunshi | 否 | d/city/shengxiantang.c:18 |
| d/city/shengxiantang.c | 导师认证 | `daoshizg` | interaction | do_daoshizg | 否 | d/city/shengxiantang.c:19 |
| d/city/shengxiantang.c | 行出师礼 | `chushili` | interaction | do_chushili | 否 | d/city/shengxiantang.c:20 |
| d/city/shengxiantang.c | 管理弟子 | `quzhu` | menu | do_quzhu | 否 | d/city/shengxiantang.c:21 |
| d/city/shengxiantang.c | 脱离关系 | `tuoli` | menu | do_tuoli | 否 | d/city/shengxiantang.c:22 |
| d/city/wudou.c | 进入擂台 | `wudou` | static_move | wudou | 静态→d/city/leitai2 | d/city/wudou.c:13 |
| d/city/wuguan/caidi.c | 锄草 | `chu 草` | interaction | do_chu | 否 | d/city/wuguan/caidi.c:26 |
| d/city/wuguan/caiyuan.c | 浇水 | `jiao 水` | interaction | do_jiao | 否 | d/city/wuguan/caiyuan.c:27 |
| d/city/wuguan/chaifang.c | 劈柴 | `pi 柴` | interaction | do_pi | 否 | d/city/wuguan/chaifang.c:27 |
| d/city/wuguan/citang.c | 钻洞 | `zuan dong` | static_move | do_enter | 静态→d/city/wuguan/houyuan2 | d/city/wuguan/citang.c:23 |
| d/city/wuguan/houyuan2.c | 跳窗 | `tiao chuang` | static_move | do_jump | 静态→d/city/wuguan/woshi | d/city/wuguan/houyuan2.c:17 |
| d/city/wuguan/houyuan2.c | 钻洞 | `zuan dong` | static_move | do_enter | 静态→d/city/wuguan/citang | d/city/wuguan/houyuan2.c:18 |
| d/city/wuguan/mafang.c | 打扫马房 | `clean 马房` | interaction | do_sao | 否 | d/city/wuguan/mafang.c:25 |
| d/city/wuguan/mufang.c | 锯木头 | `ju 木头` | interaction | do_ju | 否 | d/city/wuguan/mufang.c:26 |
| d/city/wuguan/qianting.c | 武馆训练 | `ask_job 1` | dynamic_move | ask_job | 运行时 | d/city/wuguan/qianting.c:37 |
| d/city/wuguan/shuifang.c | 挑水 | `tiao 水` | interaction | do_tiao | 否 | d/city/wuguan/shuifang.c:31 |
| d/city/wuguan/woshi.c | 跳窗 | `tiao chuang` | static_move | do_jump | 静态→d/city/wuguan/houyuan2 | d/city/wuguan/woshi.c:22 |
| d/city/wuguan/wuchang1.c | 打桩 | `da zhuang` | interaction | do_da | 否 | d/city/wuguan/wuchang1.c:40 |
| d/city/wuguan/wuchang2.c | 戳沙袋 | `chuo shadai` | interaction | do_chuo | 否 | d/city/wuguan/wuchang2.c:41 |
| d/city/wuguan/wuchang2.c | 拍沙袋 | `pai shadai` | interaction | do_pai | 否 | d/city/wuguan/wuchang2.c:42 |
| d/city/wuguan/wuchang2.c | 打沙袋 | `da shadai` | interaction | do_da | 否 | d/city/wuguan/wuchang2.c:43 |
| d/city/wuguan/wuchang2.c | 抓沙袋 | `zhua shadai` | interaction | do_zhua | 否 | d/city/wuguan/wuchang2.c:44 |
| d/city/wuguan/wuchang3.c | 跳沙坑 | `tiao shakeng` | interaction | do_tiao | 否 | d/city/wuguan/wuchang3.c:41 |
| d/city/wumiao.c | 每日签到 | `getreward -daysign` | global_command | getreward | 否 | d/city/wumiao.c:32 |
| d/city/wumiao.c | 功德箱 | `gong` | menu | do_sign | 否 | d/city/wumiao.c:33 |
| d/city/wumiao2.c | 更换性格 | `xingge` | menu | do_xingge | 否 | d/city/wumiao2.c:26 |
| d/city/wumiao2.c | 重新洗点 | `xidian` | menu | do_uses | 否 | d/city/wumiao2.c:27 |
| d/city/xiaohuayuan.c | 种花 | `zhonghua` | unresolved | — | 否 | d/city/xiaohuayuan.c:23 |
| d/city/xiaohuayuan.c | 浇花 | `jiaoshui` | interaction | do_jiaoshui | 否 | d/city/xiaohuayuan.c:24 |
| d/city/xiaohuayuan.c | 培育 | `peiyu` | interaction | do_peiyu | 否 | d/city/xiaohuayuan.c:25 |
| d/city/yamen.c | 悬赏通缉 | `xuanshang` | menu | xuanshang | 否 | d/city/yamen.c:22 |
| d/fuben/qianchipu/qianchipu.c | 逆流而上 | `niliu` | dynamic_move | niliu | 运行时 | d/fuben/qianchipu/qianchipu.c:20 |
| d/fuben/qianchipu/qianchipu2.c | 结束挑战 | `slover` | menu | slover | 否 | d/fuben/qianchipu/qianchipu2.c:17 |
| d/fuben/shenshou/ruko.c | 神兽试炼 | `tiaozhan` | dynamic_move | tiaozhan | 运行时 | d/fuben/shenshou/ruko.c:22 |
| d/fuben/tiaozhan/enter.c | 退出挑战 | `quits` | static_move | do_quit | 静态→d/city/guangchang | d/fuben/tiaozhan/enter.c:17 |
| d/fuben/tiaozhan/enter1.c | 退出挑战 | `quits` | static_move | do_quit | 静态→d/city/guangchang | d/fuben/tiaozhan/enter1.c:17 |
| d/fuben/tiaozhan/enter2.c | 退出挑战 | `quits` | static_move | do_quit | 静态→d/city/guangchang | d/fuben/tiaozhan/enter2.c:17 |
| d/fuben/tiaozhan/enter3.c | 退出挑战 | `quits` | static_move | do_quit | 静态→d/city/guangchang | d/fuben/tiaozhan/enter3.c:17 |
| d/fuben/tiaozhan/enter4.c | 退出挑战 | `quits` | static_move | do_quit | 静态→d/city/guangchang | d/fuben/tiaozhan/enter4.c:17 |
| d/fuben/tiaozhan/enter5.c | 退出挑战 | `quits` | static_move | do_quit | 静态→d/city/guangchang | d/fuben/tiaozhan/enter5.c:17 |
| d/fuben/xixia/jiaochang.c | 校场挑战 | `tiaozhan` | dynamic_move | tiaozhan | 运行时 | d/fuben/xixia/jiaochang.c:22 |
| d/gaibang/jingji/enter.c | 活动报名 | `jjsign` | interaction | jjsign | 否 | d/gaibang/jingji/enter.c:20 |
| d/guiyun/yixing.c | 割草 | `kan grass` | interaction | do_kan | 否 | d/guiyun/yixing.c:26 |
| d/shaolin/fzlou2.c | 武学真解 | `zhenjie jingang-bore` | global_command | zhenjie | 否 | d/shaolin/fzlou2.c:18 |
| d/shaolin/jingji/enter.c | 活动报名 | `jjsign` | interaction | jjsign | 否 | d/shaolin/jingji/enter.c:20 |
| d/wudang/jingji/enter.c | 活动报名 | `jjsign` | interaction | jjsign | 否 | d/wudang/jingji/enter.c:20 |
| d/wudang/xiaoyuan.c | 武学真解 | `zhenjie liangyi-sword` | global_command | zhenjie | 否 | d/wudang/xiaoyuan.c:24 |

## unresolved

- d/city/xiaohuayuan.c:23 种花 → `zhonghua`：no-room-handler
