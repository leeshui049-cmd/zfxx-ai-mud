// 
inherit ROOM;

varargs void create(int x, int y, int z)
{
    if (x > -3 && x < 3 && y > -3 && y < 3)
    {
        set("short", "秘境入口");
        set("long", @LONG
    这里是琅嬛秘境入口，此处很安全但地面上依然有三三两两的骨骸，周围也只有不变的黑夜。
LONG);
    }
 	else if (y >= 70 && y <= 100)
    {
        set("short", HIR"琅嬛Ω圈"NOR);
        set("long", @LONG
    这里是琅嬛秘境Ω圈地段，一层浓浓的雾气弥漫周围，隐藏着不可预见的危险的同时似乎也有着莫大的机遇。
LONG);
        set("objects", ([
		__DIR__ "/npc/mob" : random(3),
		__DIR__"obj/lhmd" : random(2),
		]));
       // setup();
    }    
    else if (y >= 30 && y < 70)
    {
        set("short", HIY"琅嬛β圈"NOR);
        set("long", @LONG
    这里是琅嬛秘境β圈地段，这里的天空三三两两密集着黄色星星，一切都很安静。
LONG);
        set("objects", ([
		__DIR__ "/npc/mob" : random(3),
		__DIR__"obj/lhmd" : random(2),
		]));
       // setup();
    }	 
	else  if(y >= 3 && y < 30)
    {
        set("short", HIC"琅嬛α圈"NOR);
        set("long", @LONG
    这里是琅嬛秘境α圈地段，这里的天空没有太阳，没有月亮，没有星星，只有不变的黑夜和撕裂着一切的闪电。
LONG);
        set("objects", ([
		__DIR__ "/npc/mob" : random(3),
		__DIR__"obj/lhmd" : random(2),
		]));
        setup();
    }


    set("exits", ([
        "north":__DIR__ "langhuan7/" + x + "," + (y + 1) + "," + z,
        "south":__DIR__ "langhuan7/" + x + "," + (y - 1) + "," + z,
        "west":__DIR__ "langhuan7/" + (x - 1) + "," + y + "," + z,
        "east":__DIR__ "langhuan7/" + (x + 1) + "," + y + "," + z,
    ]));
	z=y*108+random(100);
	if(z<0)
	z=-z;	
		
	set("sllv",z);
	if ( x <= -100 )
	{	
		   //delete("exits/north");
		  // delete("exits/south");
		   delete("exits/west");
		   //delete("exits/east");
	}
	if ( x >= 100 )
	{	
		   //delete("exits/north");
		  // delete("exits/south");
		   //delete("exits/west");
		   delete("exits/east");
	}

}

