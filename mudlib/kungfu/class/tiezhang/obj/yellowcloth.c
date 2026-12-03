// yellowcloth.c
// Last Modified by winder on May. 25 2001

#include <ansi.h>
#include <armor.h>
inherit CLOTH;

void create()
{
        set_name(YEL"黄衫"NOR, ({"yellow cloth", "cloth"}));
        set_weight(3000);
        if( clonep() )
                set_default_object(__FILE__);
        else {
                set("long", YEL"黄颜色的长衫。\n"NOR);
                set("material", "cloth");
                set("unit", "件");
                set("value", 400);
                set("armor_prop/armor", 5);
                set("armor_prop/per", 1);
        }
        setup();
}
