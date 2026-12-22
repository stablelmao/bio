#!/usr/bin/env python3
"""Private Paper 26.4.1 install. Run with Python 3.12 as the normal Ubuntu user."""
from pathlib import Path
import hashlib, os, sys, shutil, subprocess, tempfile, tarfile, re, zipfile, urllib.request, time, json
SOURCE=r"""package im.aidan;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import org.bukkit.Material;
import org.bukkit.event.*;
import org.bukkit.event.inventory.*;
import org.bukkit.event.player.*;
import org.bukkit.inventory.*;
import net.kyori.adventure.audience.Audience;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import io.papermc.paper.event.player.AsyncChatEvent;
import net.luckperms.api.LuckPermsProvider;
import org.bukkit.command.*;
import org.bukkit.entity.Player;
import org.bukkit.plugin.java.JavaPlugin;
import com.earth2me.essentials.Essentials;

public final class WarpKeys extends JavaPlugin implements Listener {
    private static final int[] CELLS={10,11,12,13,14,15,16,19,20,21,22,23,24,25,28,29,30,31,32,33,34,37,38,39,40,41,42,43};
    private static final List<Material> PALETTE=List.of(Material.BEACON,Material.GRASS_BLOCK,Material.CHERRY_LEAVES,Material.CHERRY_LOG,Material.PINK_WOOL,Material.PINK_CONCRETE,Material.AMETHYST_BLOCK,Material.DIAMOND_BLOCK,Material.EMERALD_BLOCK,Material.GOLD_BLOCK,Material.REDSTONE_BLOCK,Material.IRON_BLOCK,Material.COPPER_BLOCK,Material.LAPIS_BLOCK,Material.CHEST,Material.BOOKSHELF,Material.CRAFTING_TABLE,Material.ENCHANTING_TABLE,Material.ANVIL,Material.OBSIDIAN,Material.NETHERRACK,Material.END_STONE,Material.SANDSTONE,Material.PRISMARINE,Material.ICE,Material.SNOW_BLOCK,Material.SEA_LANTERN,Material.HONEY_BLOCK);
    private static Component label(String s,int color){return Component.text(s,TextColor.color(color)).decoration(TextDecoration.ITALIC,false);}
    private static Component pink(String s){return paint(s,0xff5bc6,0xfff3fc,0).decoration(TextDecoration.ITALIC,false);}
    static int last(int count){return Math.max(0,(count-1)/CELLS.length);}
    private final class Board implements InventoryHolder{
        final Inventory inv;
        int page;
        boolean editing;
        String target;
        List<String> entries=List.of();
        final Map<Integer,String> targets=new HashMap<>();
        final Map<Integer,Material> picks=new HashMap<>();
        Board(){inv=getServer().createInventory(this,54,pink("✦ aidan.im  /  warps"));}
        public Inventory getInventory(){return inv;}
        void put(int slot,Material type,String title,String... lines){
            var item=new ItemStack(type);
            var meta=item.getItemMeta();
            meta.displayName(pink(title));
            meta.lore(Arrays.stream(lines).map(s->label(s,0xf2d6ea)).toList());
            item.setItemMeta(meta);
            inv.setItem(slot,item);
        }
        void draw(Player p){
            targets.clear();picks.clear();inv.clear();
            if(!editor(p)){editing=false;target=null;}
            entries=visible(p);
            page=Math.min(page,last(entries.size()));
            if(target!=null&&!entries.contains(target))target=null;
            for(int i=0;i<54;i++)if(i<9||i>=45||i%9==0||i%9==8)
                put(i,i%9==0||i%9==8?Material.MAGENTA_STAINED_GLASS_PANE:Material.BLACK_STAINED_GLASS_PANE," ");
            if(target!=null){
                put(4,icon(target),"Icon for "+target,"Choose a block below");
                for(int i=0;i<PALETTE.size();i++){
                    Material m=PALETTE.get(i);
                    picks.put(CELLS[i],m);
                    put(CELLS[i],m,m.name().replace('_',' '),"Use for "+target);
                }
                put(46,Material.ARROW,"Back");
                put(49,Material.BARRIER,"Reset icon");
                Material hand=p.getInventory().getItemInMainHand().getType();
                if(valid(hand)){put(52,hand,"Use held block","Only the block type is copied");picks.put(52,hand);}
                else put(52,Material.PAPER,"Custom block","Hold a block before opening /warps");
                return;
            }
            put(4,Material.COMPASS,editing?"Edit warp icons":"Choose a destination","Page "+(page+1)+" / "+(last(entries.size())+1));
            if(entries.isEmpty())put(22,Material.MAP,"No warps available");
            for(int j=0;j<CELLS.length;j++){
                int k=page*CELLS.length+j;
                if(k>=entries.size())break;
                String name=entries.get(k);
                targets.put(CELLS[j],name);
                String key=name.toLowerCase(Locale.ROOT);
                put(CELLS[j],icon(name),name,editing?"Select to change icon":"Select to teleport",keys.containsKey(key)?"/"+key:"/warp "+name);
            }
            if(page>0)put(45,Material.ARROW,"Previous");
            if(page<last(entries.size()))put(53,Material.ARROW,"Next");
            put(47,Material.ENDER_PEARL,"Random teleport");
            put(49,Material.NETHER_STAR,"Main menu");
            if(editor(p))put(51,Material.BRUSH,editing?"Done editing":"Edit icons","Owner & Admin");
        }
    }
    static boolean valid(Material m){return m!=null && m.isBlock() && m.isItem() && !m.isAir();}
    private String path(String name){return "icons."+name.toLowerCase(Locale.ROOT).replace("%","%25").replace(".","%2E");}
    private Material icon(String name){
        Material m=Material.matchMaterial(getConfig().getString(path(name),"BEACON"));
        return valid(m)?m:Material.BEACON;
    }
    private List<String> visible(Player p){
        boolean restrict=essentials.getSettings().getPerWarpPermission();
        if(!p.hasPermission("essentials.warp"))return List.of();
        return essentials.getWarps().getList().stream().filter(n->n!=null&&!n.isBlank()&&n.chars().noneMatch(Character::isWhitespace)).sorted(String.CASE_INSENSITIVE_ORDER)
                .filter(n->!restrict||p.hasPermission("essentials.warps."+n)).toList();
    }
    private void updateBoards(boolean force){
        for(Player p:getServer().getOnlinePlayers()){
            if(p.getOpenInventory().getTopInventory().getHolder() instanceof Board b &&
              (force||!b.entries.equals(visible(p))||(b.editing&&!editor(p)))) b.draw(p);
        }
    }
    @Override public boolean onCommand(CommandSender sender,Command command,String name,String[] args){
        if(command.getName().equalsIgnoreCase("wkrole"))return change(sender,args);
        if(sender instanceof Player p && p.hasPermission("essentials.warp.list")){
            Board b=new Board(); b.draw(p);p.openInventory(b.inv);
        }else ((Audience)sender).sendMessage(pink("You need access to the warp list."));
        return true;
    }
    @EventHandler(ignoreCancelled=true,priority=EventPriority.HIGH)
    public void route(PlayerCommandPreprocessEvent e){
        if(e.getMessage().trim().equalsIgnoreCase("/warps")){
            e.setCancelled(true);e.getPlayer().performCommand("warpboard");
        }
    }
    @EventHandler public void drag(InventoryDragEvent e){
        if(e.getView().getTopInventory().getHolder() instanceof Board)e.setCancelled(true);
    }
    @EventHandler(priority=EventPriority.HIGHEST)
    public void click(InventoryClickEvent e){
        if(!(e.getView().getTopInventory().getHolder() instanceof Board b))return;
        boolean denied=e.isCancelled();
        e.setCancelled(true);
        if(denied || !(e.getWhoClicked() instanceof Player p) || e.getClick()!=ClickType.LEFT && e.getClick()!=ClickType.RIGHT)return;
        int i=e.getRawSlot();
        if(i<0||i>=54)return;
        String name=b.targets.get(i),target=b.target;
        boolean edit=b.editing;
        Material choice=b.picks.get(i);
        getServer().getScheduler().runTask(this,()->{
            if(!p.isOnline()||p.getOpenInventory().getTopInventory().getHolder()!=b||!Objects.equals(target,b.target)||edit!=b.editing)return;
            if(!p.hasPermission("essentials.warp.list")){p.closeInventory();return;}
            if(target!=null){
                if(!editor(p)||!visible(p).contains(target)){b.target=null;b.draw(p);return;}
                if(i==46){b.target=null;b.draw(p);return;}
                if(i!=49&&!valid(choice))return;
                getConfig().set(path(target),i==49?null:choice.name());
                saveConfig(); b.target=null;updateBoards(true);return;
            }
            if(name!=null && visible(p).contains(name)){
                if(edit&&editor(p)){b.target=name;b.draw(p);}
                else if(!edit){p.closeInventory();p.performCommand("essentials:warp "+name);}
                return;
            }
            if(i==49||i==47){p.closeInventory();p.performCommand(i==49?"menu":"rtp");return;}
            if(i==45&&b.page>0)b.page--;
            if(i==53&&b.page<last(b.entries.size()))b.page++;
            if(i==51&&editor(p))b.editing=!b.editing;
            b.draw(p);
        });
    }

    private enum Rank{
        OWNER("Owner",0xff43b4,0xffec9c),
        ADMIN("Admin",0xff3864,0xffb6d9),
        MODERATOR("Moderator",0x2eead5,0xb6ffbe),
        VIP("✶",0xff9f38,0xfff7a4),
        BOOSTER("✦",0x76ddff,0xe084ff),
        MEMBER("Member",0xaa94ff,0xffa6e7);
        final String title;final int a,b;
        Rank(String t,int x,int y){title=t;a=x;b=y;}
    }
    private final Map<UUID,Component> chatRanks=new ConcurrentHashMap<>();

    private double phase;
    private boolean tabError;
    private static int rgb(int a,int b,double t){
        int color=0;
        for(int shift=0;shift<=16;shift+=8){
            int x=(a>>shift)&255,y=(b>>shift)&255;
            color|=((int)Math.round(x+(y-x)*t))<<shift;
        }
        return color;
    }
    private static Component paint(String s,int a,int b,double offset){
        Component c=Component.empty();
        for(int i=0;i<s.length();i++){
            double f=.5-.5*Math.cos(offset+Math.PI*i/Math.max(1,s.length()-1));
            c=c.append(label(s.substring(i,i+1),rgb(a,b,f)));
        }
        return c;
    }
    private static final Set<String> STAFF=Set.of("owner","admin","moderator","mod");
    private static final String TOKEN="%aidan_roles%";
    private final Map<UUID,String> frames=new ConcurrentHashMap<>();
    private Object placeholders;
    private Class<?> placeholderType;
    static List<Rank> select(Set<String> groups){
        List<Rank> result=new ArrayList<>();
        if(groups.contains("owner"))result.add(Rank.OWNER);
        else if(groups.contains("admin"))result.add(Rank.ADMIN);
        else if(groups.contains("moderator")||groups.contains("mod"))result.add(Rank.MODERATOR);
        if(groups.contains("vip"))result.add(Rank.VIP);
        if(groups.contains("booster"))result.add(Rank.BOOSTER);
        return result.isEmpty()?List.of(Rank.MEMBER):result;
    }
    private List<Rank> ranks(Player p){
        var u=LuckPermsProvider.get().getUserManager().getUser(p.getUniqueId());
        if(u==null)return List.of(Rank.MEMBER);
        Set<String> groups=new HashSet<>();
        for(var g:u.getInheritedGroups(u.getQueryOptions()))groups.add(g.getName().toLowerCase(Locale.ROOT));
        return select(groups);
    }
    private boolean editor(Player p){Rank r=ranks(p).getFirst();return r==Rank.OWNER||r==Rank.ADMIN;}
    private boolean change(CommandSender sender,String[] args){
        if(!(sender instanceof ConsoleCommandSender))return true;
        if(args.length!=2){getLogger().info("wkrole <online player> owner|admin|moderator|nostaff|vip|novip|booster|nobooster|clear");return true;}
        Player p=getServer().getPlayerExact(args[0]);
        if(p==null){getLogger().warning("Player must be online.");return true;}
        String action=args[1].toLowerCase(Locale.ROOT);
        Set<String> replace=switch(action){
            case "owner","admin","moderator","nostaff"->STAFF;
            case "vip","novip"->Set.of("vip");
            case "booster","nobooster"->Set.of("booster");
            case "clear"->Set.of("owner","admin","moderator","mod","vip","booster");
            default->Set.of();
        };
        if(replace.isEmpty()){getLogger().warning("Unknown role.");return true;}
        var lp=LuckPermsProvider.get();
        boolean add=replace.contains(action);
        if(add&&lp.getGroupManager().getGroup(action)==null){getLogger().warning("Group not ready.");return true;}
        var user=lp.getUserManager().getUser(p.getUniqueId());
        if(user==null)return true;
        var data=user.data();
        data.clear(n->n instanceof net.luckperms.api.node.types.InheritanceNode g && n.getValue() && n.getContexts().isEmpty() && replace.contains(g.getGroupName()));
        if(add)data.add(net.luckperms.api.node.types.InheritanceNode.builder(action).build());
        lp.getUserManager().saveUser(user).whenComplete((v,ex)->{
            if(ex!=null)getLogger().warning("Role save failed: "+ex);
            else getLogger().info("Role change saved for "+args[0]+": "+action);
        });
        return true;
    }
    private void sidebar(){
        if(!getServer().getPluginManager().isPluginEnabled("TAB"))return;
        try{
            Class<?> api=Class.forName("me.neznamy.tab.api.TabAPI");
            var getter=api.getMethod("getPlaceholderManager");
            Object manager=getter.invoke(api.getMethod("getInstance").invoke(null));
            var uuid=Class.forName("me.neznamy.tab.api.TabPlayer").getMethod("getUniqueId");
            java.util.function.Function<Object,String> fn=player->{
                try{return frames.getOrDefault((UUID)uuid.invoke(player),"Member");}
                catch(ReflectiveOperationException ex){return "Member";}
            };
            placeholderType=getter.getReturnType();
            placeholderType.getMethod("registerPlayerPlaceholder",String.class,int.class,java.util.function.Function.class).invoke(manager,TOKEN,500,fn);
            placeholders=manager;
        }catch(ReflectiveOperationException|RuntimeException|LinkageError ex){getLogger().warning("TAB role placeholder unavailable: "+ex);}
    }
    private static int roleColor(Rank r,double phase,int index){
        return rgb(r.a,r.b,.5-.5*Math.cos(phase+.85*r.ordinal()+Math.PI*index/Math.max(1,r.title.length()-1)));
    }
    private static String animated(char glyph,int color){
        return "&#"+Integer.toHexString(0x1000000|color).substring(1)+glyph;
    }
    private boolean tab(Player p,String value){
        if(tabError||!getServer().getPluginManager().isPluginEnabled("TAB"))return false;
        try{
            Class<?> api=Class.forName("me.neznamy.tab.api.TabAPI");
            Object instance=api.getMethod("getInstance").invoke(null);
            var get=api.getMethod("getPlayer",UUID.class);
            Object player=get.invoke(instance,p.getUniqueId());
            if(player==null)return true;
            if(!(Boolean)get.getReturnType().getMethod("isLoaded").invoke(player))return true;
            boolean list=false;
            for(String method:List.of("getTabListFormatManager","getNameTagManager")){
                var m=api.getMethod(method);
                Object manager=m.invoke(instance);
                if(manager==null)continue;
                m.getReturnType().getMethod("setPrefix",get.getReturnType(),String.class).invoke(manager,player,value);
                if(method.equals("getTabListFormatManager"))list=true;
            }
            return list;
        }catch(ReflectiveOperationException|RuntimeException|LinkageError ex){
            tabError=true;
            getLogger().warning("TAB API unavailable, using Paper list names: "+ex);
            return false;
        }
    }
    private void animate(){
        phase=(phase+.36)%(2*Math.PI);
        for(Player p:getServer().getOnlinePlayers()){
            Component prefix=Component.empty();
            StringBuilder frame=new StringBuilder();
            for(Rank r:ranks(p)){
                for(int i=0;i<r.title.length();i++){
                    int color=roleColor(r,phase,i);
                    char glyph=r.title.charAt(i);
                    prefix=prefix.append(label(String.valueOf(glyph),color));
                    frame.append(animated(glyph,color));
                }
                prefix=prefix.append(Component.space());
                frame.append(" &f");
            }
            String value=frame.toString();
            frames.put(p.getUniqueId(),value);
            chatRanks.put(p.getUniqueId(),prefix);
            if(!tab(p,value))p.playerListName(prefix.append(p.displayName()));
        }
    }
    @EventHandler(priority=EventPriority.HIGH,ignoreCancelled=true)
    public void chat(AsyncChatEvent e){
        Component prefix=chatRanks.get(e.getPlayer().getUniqueId());
        if(prefix==null)return;
        var previous=e.renderer();
        e.renderer((sender,display,message,viewer)->previous.render(sender,prefix.append(display),message,viewer));
    }
    @EventHandler public void quit(PlayerQuitEvent e){frames.remove(e.getPlayer().getUniqueId());chatRanks.remove(e.getPlayer().getUniqueId());}
    private void setup(){
        sidebar();
        var groups=LuckPermsProvider.get().getGroupManager();
        for(String g:List.of("owner","admin","moderator","vip","booster")){
            if(groups.getGroup(g)==null)groups.createAndLoadGroup(g).exceptionally(ex->{getLogger().warning("Could not create "+g+": "+ex);return null;});
        }
        getServer().getPluginManager().registerEvents(this,this);
        getServer().getScheduler().runTaskTimer(this,this::animate,30L,10L);
    }
    private void cleanup(){
        for(Player p:getServer().getOnlinePlayers()){
            if(p.getOpenInventory().getTopInventory().getHolder() instanceof Board)p.closeInventory();
            if(!tab(p,null))p.playerListName(null);
        }
        if(placeholders!=null)try{placeholderType.getMethod("unregisterPlaceholder",String.class).invoke(placeholders,TOKEN);}catch(ReflectiveOperationException ignored){}
        frames.clear();
        chatRanks.clear();
    }


    private final Map<String, Shortcut> keys=new HashMap<>();
    private final Set<String> conflicts=new HashSet<>();
    private Essentials essentials;
    private CommandMap commands;
    static Map<String,String> names(Collection<String> warps) {
        Map<String,String> result=new TreeMap<>();
        for(String name:warps) {
            if(name!=null && name.matches("[A-Za-z0-9_-]+"))result.putIfAbsent(name.toLowerCase(Locale.ROOT),name);
        }
        return result;
    }
    public void onEnable(){
        essentials=(Essentials)getServer().getPluginManager().getPlugin("Essentials");
        commands=getServer().getCommandMap();
        setup();
        getServer().getScheduler().runTaskTimer(this,this::refresh,20L,60L);
    }
    private void remove(Shortcut s){
        for(String label:List.of(s.getName(),"warpkeys:"+s.getName())){
            if(commands.getCommand(label)==s)commands.getKnownCommands().remove(label);
        }
        s.unregister(commands);
    }
    public void onDisable(){
        cleanup();
        for(Shortcut s:keys.values())remove(s);
        keys.clear();
    }
    void refresh(){
        Map<String,String> desired=names(essentials.getWarps().getList());
        boolean changed=false;
        for(Shortcut s:new ArrayList<>(keys.values())){
            String key=s.getName();
            if(!s.target.equals(desired.get(key)) || commands.getCommand(key)!=s){
                remove(s);
                keys.remove(key);
                changed=true;
            }
        }
        conflicts.retainAll(desired.keySet());
        for(var pair:desired.entrySet()){
            String key=pair.getKey();
            if(keys.containsKey(key))continue;
            if(commands.getCommand(key)!=null || commands.getCommand("warpkeys:"+key)!=null){
                if(conflicts.add(key))getLogger().info("/"+key+" already exists. Use /warp "+pair.getValue());
                continue;
            }
            Shortcut s=new Shortcut(key,pair.getValue());
            if(commands.register("warpkeys",s)){
                keys.put(key,s);
                conflicts.remove(key);
                getLogger().info("/"+key+" -> /warp "+s.target);
                changed=true;
            }else remove(s);
        }
        updateBoards(changed);
        if(changed)for(Player p:getServer().getOnlinePlayers())p.updateCommands();
    }
    private final class Shortcut extends Command {
        private final String target;
        Shortcut(String label,String warp){
            super(label);
            target=warp;
            setDescription("Warp to "+warp);
            setPermission("essentials.warp");
        }
        @Override public boolean execute(CommandSender sender,String label,String[] args){
            if(!(sender instanceof Player player) || !testPermission(sender))return true;
            if(args.length!=0 || !essentials.getWarps().isWarp(target))return true;
            return player.performCommand("essentials:warp "+target);
        }
        @Override public List<String> tabComplete(CommandSender sender,String label,String[] args){return List.of();}
    }
}"""
MAVEN='maven:3.9-eclipse-temurin-25@sha256:93b8a14ea2f412782e4e842651273b4d903e35cc496284f178fbbe2d67d00976'
def require(condition,msg):
    if not condition:raise SystemExit(msg)
def grab(url,path,sha):
    print('Downloading',path.name,flush=True)
    with urllib.request.urlopen(url,timeout=90) as src,path.open('wb') as dst:shutil.copyfileobj(src,dst)
    require(hashlib.sha256(path.read_bytes()).hexdigest()==sha,'Unexpected hash for '+path.name)
def prepare(tmp):
    build=tmp/'compile'
    build.mkdir()
    grab('https://repo.papermc.io/repository/maven-public/io/papermc/paper/paper-api/26.4.1.build.81-alpha/paper-api-26.4.1.build.81-alpha.jar',build/'paper.jar','9bbf1432be798c635eca17b52490748692eec05f345acd43471e5a565a193354')
    for lib,sha in [('api','7e52fe7190be3e87b3b3f71712cfa12315fcd27109f302a7b440c12f01fae827'),('key','0184d173200e2eef8fbc791f622d1d58fd459f8930c616b5a4fe79e83eda6c55'),('text-minimessage','e1871aba1511dbe49cff211c10f85682886014161e5d629318aa69583c31a2c0')]:
        grab(f'https://repo.maven.apache.org/maven2/net/kyori/adventure-{lib}/5.2.0/adventure-{lib}-5.2.0.jar',build/(lib+'.jar'),sha)
    grab('https://cdn.modrinth.com/data/hXiIvTyT/versions/B0EYVC8h/EssentialsX-2.22.1.jar',build/'ess.jar','0ca91cd8bdc0f05cdfa38f3d891bb51638f499ed02448259d5d677f566e0347f')
    grab('https://repo.maven.apache.org/maven2/net/luckperms/api/5.4/api-5.4.jar',build/'lp.jar','086e3971ea63c0b5ad567881b2dfd955acbbffa24fe85ceac8abf54b114ce986')
    grab('https://repo.maven.apache.org/maven2/org/jetbrains/annotations/26.0.2/annotations-26.0.2.jar',build/'ann.jar','2037be378980d3ba9333e97955f3b2cde392aa124d04ca73ce2eee6657199297')
    grab('https://repo.maven.apache.org/maven2/com/google/guava/guava/33.4.8-jre/guava-33.4.8-jre.jar',build/'guava.jar','f3d7f57f67fd622f4d468dfdd692b3a5e3909246c28017ac3263405f0fe617ed')

    (build/'WarpKeys.java').write_text(SOURCE)
    subprocess.run(['sudo','docker','run','--rm','--network=none','--user',f'{os.getuid()}:{os.getgid()}','-v',str(build)+':/build','-w','/build','--entrypoint','javac',MAVEN,'-proc:none','-cp','ann.jar:guava.jar:lp.jar:ess.jar:paper.jar:api.jar:key.jar:text-minimessage.jar','-d','.','WarpKeys.java'],check=True)
    with zipfile.ZipFile(tmp/'warpkeys.jar','w') as z:
        z.writestr('plugin.yml',"name: WarpKeys\nversion: '3.2'\nmain: im.aidan.WarpKeys\napi-version: '26.4.1'\ndepend: [Essentials, LuckPerms]\nsoftdepend: [TAB, DeluxeMenus]\ncommands:\n  wkrole:\n    description: Console role management\n    permission: warpkeys.console\n  warpboard:\n    description: View live Essentials warps\n")
        for f in (build/'im/aidan').glob('*.class'):z.write(f,f.relative_to(build))
def plugin_name(p):
    with zipfile.ZipFile(p) as z:
        for fn in ('plugin.yml','paper-plugin.yml'):
            if fn in z.namelist():
                m=re.search(r'(?mi)^name:\s*[\x22\x27]?([\w.-]+)',z.read(fn).decode('utf-8-sig'))
                if m:return m[1].lower()
    return ''
def stopped():
    procs=subprocess.check_output(['sudo','docker','top','crafty','-eo','pid,comm'],text=True)
    require(not re.search(r'(?im)^\s*\d+\s+java\S*\s*$',procs),'Stop Minecraft in Crafty first. Leave the Crafty container running.')
def install(root,tmp,backup):
    plugins=root/'plugins'
    require(plugins.is_dir() and (root/'server.properties').is_file(),'Wrong server folder.')
    require(re.search(r'\b(?:Paper version |Minecraft server version )26\.4\.1\b',(root/'logs/latest.log').read_text(errors='replace'),re.I),'Could not verify Paper 26.4.1 from latest.log. No changes made.')
    jars={plugin_name(p):p for p in tmp.glob('*.jar')}
    require(set(jars)=={'warpkeys'},'Unexpected staged jars')
    old={}
    for p in plugins.glob('*.jar'):old.setdefault(plugin_name(p),[]).append(p)
    for key in ('essentials','luckperms'):
        require(len(old.get(key,[]))==1,'Expected one installed '+key+' plugin.')
    targets=set(jars)
    for p in (plugins/'update').glob('*.jar'):
        require(plugin_name(p) not in targets,'Pending plugin update detected: '+str(p))
    owner=(root/'logs/latest.log').stat()
    if owner.st_uid==0:owner=(root/'server.properties').stat()
    import yaml,uuid
    files={}
    def read(p):
        require(p.resolve()==p and p.is_relative_to(root),'Unexpected symlink: '+str(p))
        return (yaml.safe_load(p.read_text()) or {}) if p.exists() else {}
    def dump(data):return yaml.safe_dump(data,allow_unicode=True,sort_keys=False).encode()
    cfg=plugins/'WarpKeys/config.yml'
    conf=read(cfg)
    conf.pop('owner-uuid',None)
    files[cfg]=dump(conf)
    commands=root/'commands.yml'
    data=read(commands)
    data.setdefault('aliases',{})['warps']=['warpboard']
    files[commands]=dump(data)
    menu=plugins/'DeluxeMenus/gui_menus/aidanmain.yml'
    if menu.exists():
        data=read(menu)
        for item in data['items'].values():
            for k,v in list(item.items()):
                if k.endswith('click_commands') and isinstance(v,list):
                    item[k]=[c for line in v for c in (['[close]','[player] warpboard'] if str(line).strip().lower() in ('[openguimenu] aidanwarps','[player] aidanwarps') else [line])]
        files[menu]=dump(data)
    tab=plugins/'TAB/config.yml'
    if tab.exists():
        data=read(tab)
        board=data.setdefault('scoreboard',{})
        boards=board.setdefault('scoreboards',{})
        if not boards:
            boards['aidan']={'title':'&#ff82ce&laidan.im','lines':['&f%player%','%aidan_roles%','&7mc.aidan.im']}
        board['enabled']=True
        for name,entry in boards.items():
            lines=entry.get('lines',[])
            if not isinstance(lines,list):continue
            found=False
            for j,line in enumerate(lines):
                if not isinstance(line,str):continue
                if '%aidan_roles%' in line:
                    found=True
                    continue
                pattern=r'(?i)%(?:group|rank|luckperms_(?:primary_group_name|primary_group|prefix|groups)|vault_(?:group|prefix)|tabprefix|permissionsex_prefix)%'
                if re.search(pattern,line):
                    lines[j]=re.sub(pattern,'%aidan_roles%',line)
                    found=True
                elif re.search(r'(?i)(?:role|rank|ʀᴀɴᴋ|ʀᴏʟᴇ)s?\s*[:»›]',line):
                    lines[j]='&fRoles &8› %aidan_roles%'
                    found=True
            if not found:
                require(len(lines)<15,'TAB scoreboard full. Put %aidan_roles% on the role line in '+name+' and rerun.')
                lines.insert(min(1,len(lines)),'%aidan_roles%')
            entry['lines']=lines
        files[tab]=dump(data)
    else:print('TAB config missing. Sidebar requires TAB.')
    to_move=[p for k in targets for p in old.get(k,[])]
    for k in jars:
        path=plugins/(k+'.jar')
        require(not path.exists() or path in to_move,'Filename collision: '+str(path))
    for p in [*files,*to_move,plugins/'WarpKeys']:
        require(p.resolve()==p and p.is_relative_to(root),'Unexpected symlink: '+str(p))
    backup.mkdir(mode=0o700,parents=True)
    print('Backup:',backup,flush=True)
    with tarfile.open(backup/'before.tar','w') as archive:
        for p in [*to_move,plugins/'WarpKeys',commands,menu,tab]:
            if p.exists():archive.add(p,arcname=str(p.relative_to(root)))
    if os.geteuid()==0:stopped()
    moved=backup/'disabled'
    moved.mkdir()
    def write(p,data):
        if not p.parent.exists():
            p.parent.mkdir(parents=True,exist_ok=True)
            for folder in [p.parent,p.parent.parent]:
                if folder!=plugins and folder.is_relative_to(plugins):os.chown(folder,owner.st_uid,owner.st_gid)
        with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
            f.write(data)
            prior=p.stat() if p.exists() else None
            os.fchmod(f.fileno(),prior.st_mode & 0o777 if prior else 0o644)
            os.fchown(f.fileno(),prior.st_uid if prior else owner.st_uid,prior.st_gid if prior else owner.st_gid)
        os.replace(f.name,p)
    originals={p:p.read_bytes() if p.exists() else None for p in files}
    added=[]
    try:
        for p in to_move:p.rename(moved/p.name)
        for k,src in jars.items():
            dst=plugins/(k+'.jar')
            write(dst,src.read_bytes())
            added.append(dst)
        for p,data in files.items():write(p,data)
    except BaseException:
        for p in added:p.unlink(missing_ok=True)
        for p in moved.iterdir():p.rename(plugins/p.name)
        for p,data in originals.items():
            if data is None:p.unlink(missing_ok=True)
            else:write(p,data)
        raise
    print('Replaced or disabled:',', '.join(p.name for p in to_move) or 'none')
    print('Installed:',', '.join(jars))
    print("Start Minecraft in Crafty. Existing warp shortcuts are generated automatically.")
def main():
    if os.geteuid()==0:
        require(len(sys.argv)==4 and sys.argv[1]=='--install','Run as your normal user.')
        root=Path(sys.argv[2]).resolve()
        tmp=Path(sys.argv[3]).resolve()
        install(root,tmp,root.parents[1]/'plugin-backups'/time.strftime('%Y%m%d-%H%M%S'))
        return
    require(sys.version_info>=(3,12),'Use Ubuntu 24.04 Python 3.12.')
    base=Path.home()/'crafty/servers'
    roots=[Path(p).parent for p in subprocess.check_output(['sudo','find',str(base),'-mindepth','2','-maxdepth','2','-name','server.properties','-type','f'],text=True).splitlines()]
    require(len(roots)==1,'Expected exactly one Crafty Minecraft instance.')
    stopped()

    if subprocess.call(['/usr/bin/python3','-I','-c','import yaml'],stderr=subprocess.DEVNULL):
        subprocess.run(['sudo','apt-get','install','-y','python3-yaml'],check=True)
    with tempfile.TemporaryDirectory() as d:
        prepare(Path(d))
        stopped()
        subprocess.run(['sudo','/usr/bin/python3','-I',str(Path(__file__).resolve()),'--install',str(roots[0]),d],check=True)
if __name__=='__main__':main()
