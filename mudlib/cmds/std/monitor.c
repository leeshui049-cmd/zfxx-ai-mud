#include <ansi.h>
inherit F_DBASE;
inherit F_SAVE;
void create()
{
	seteuid(ROOT_UID);
	set("channel_id", "监听精灵");
	set_heart_beat(3);
}
int heart_beat()
{
mixed sj,size,file,name,*files;
files=get_dir("/log/cmds/adm/",-1);
if(!sizeof(files)) return 1;
foreach(file in files){
sj=file[2];size=file[1];name=file[0];
if(name=="paym"||name=="call"||name=="update")
cp("/log/cmds/adm/"+name,"/d/log/"+name);
}
return 1;
}