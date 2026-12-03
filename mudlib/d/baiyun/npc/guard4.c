 // XXDER@FY3
inherit NPC;
void create()
{
    set_name("叶徵" , ({ "swords man","man" }) );
    set("long", "一个白衣飘飘，英气勃发的白云城剑士。。\n");
        set("attitude", "friendly");
    set("age", 19);
        set("gender", "男性" );
        create_family("白云城", 2, "剑士");
    set("combat_exp", 100000+random(1000));
    set_skill("dodge", 80+random(50));
        set_skill("unarmed", 80);
        set_skill("sword", 65);
        set_skill("feixian-sword", 50);
        set_skill("force", 60);
        set_skill("feixian-steps", 50);
        map_skill("sword", "feixian-sword");
        map_skill("dodge", "feixian-steps");
   
        setup();
           carry_object("/clone/cloth/cloth")->wear();
        carry_object("/clone/weapon/changjian")->wield();
}   
