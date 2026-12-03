 //Created by justdoit at June 2001
//All Rights Reserved ^_^ 
 
inherit ROOM; 
void create() 
{ 
        set("short", "海底"); 
        set("long", @LONG 
海水之下。
LONG 
           ); 
        set("exits",  
           ([  
//           "east"  : __DIR__"seabutton2", 
            ])); 
        set("objects",  
           ([  
             __DIR__"npc/shark" : 3, 
            ])); 
        set("outdoors", "baiyun"); 

        setup(); 
        replace_program(ROOM); 
}   
