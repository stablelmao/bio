#!/usr/bin/env python3
SOURCE=r'''package im.aidan;
import org.bukkit.*;
import io.papermc.paper.ban.BanListType;
import org.bukkit.block.*;
import org.bukkit.command.*;
import org.bukkit.entity.*;
import org.bukkit.event.*;
import org.bukkit.event.server.ServerCommandEvent;
import org.bukkit.event.block.*;
import org.bukkit.event.entity.*;
import org.bukkit.event.player.*;
import org.bukkit.event.inventory.*;
import org.bukkit.inventory.*;
import org.bukkit.plugin.java.JavaPlugin;
import org.bukkit.attribute.Attribute;
import org.bukkit.block.data.Ageable;
import org.bukkit.persistence.PersistentDataType;
import net.kyori.adventure.audience.Audience;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.title.Title;
import net.kyori.adventure.bossbar.BossBar;
import com.earth2me.essentials.api.Economy;
import com.google.gson.Gson;
import java.nio.file.*;
import java.util.*;
import java.time.*;
import java.math.BigDecimal;
import java.util.concurrent.*;
import java.util.stream.Collectors;

public class Bloom extends JavaPlugin implements Listener {
 static final Gson JSON=new Gson();
 static final ZoneId TZ=ZoneId.of("America/Chicago");
 static final List<String> METRICS=List.of("money","playtime","kills","mining");
 static final List<String> PERIOD=List.of("daily","weekly","monthly");
 static final List<String> JOBS=List.of("miner","farmer","hunter","angler");
 static final Random RAND=new java.security.SecureRandom();
 static LocalDate today(){return LocalDate.now(TZ);}
 static long now(){return System.currentTimeMillis()/1000;}
 static String period(int i,LocalDate d){return (i==0?d:i==1?d.minusDays(d.getDayOfWeek().getValue()-1):d.withDayOfMonth(1)).toString();}
 static class Profile{
  String name="",job="",daily="",cosmetic="off",earnedDate="",code="";
  int streak,earned,kills,playtime,mining;
  double money;
  long bounty,owed,expiry,session;
  int[] steps=new int[3];
  String[] periods={"","",""};
  boolean[] claimed=new boolean[3];
 }
 record Spot(String world,double x,double y,double z,float yaw){
  Spot(Location l){this(l.getWorld().getName(),l.getX(),l.getY(),l.getZ(),l.getYaw());}
  Location loc(){World w=Bukkit.getWorld(world);return w==null?null:new Location(w,x,y,z,yaw,0);}
 }
 static class State{
  Map<UUID,Profile> players=new LinkedHashMap<>();
  Map<String,Spot> sites=new HashMap<>(),warps=new TreeMap<>();
  Map<String,UUID> owners=new HashMap<>();
  Set<UUID> tickets=new HashSet<>();
  List<Map<String,String>> history=new ArrayList<>();
  String draw="",last="No draw yet",announcement="✦  Explore /bloom   ·   Claim /daily   ·   Join /jobs";
  long cooldown;
 }
 State st=new State();
 Path dir;
 NamespacedKey key;
 boolean dirty,bad;
 int ticks;
 LivingEntity boss;
 long ends;
 Set<UUID> fighters=new HashSet<>();
 Map<UUID,Long> locks=new HashMap<>();
 Map<String,int[]> tiles=new LinkedHashMap<>();
 ExecutorService io=Executors.newSingleThreadExecutor();
 BossBar bar=BossBar.bossBar(pink("aidan.im"),1,BossBar.Color.PINK,BossBar.Overlay.PROGRESS);
 static Component pink(String s){
  var b=Component.text();
  for(int i=0;i<s.length();i++){
   double t=Math.sin(Math.PI*i/Math.max(1,s.length()-1));
   b.append(Component.text(s.substring(i,i+1),TextColor.color(255,90+(int)(160*t),173+(int)(82*t))));
  }return b.build();
 }
 void msg(CommandSender p,String s){((Audience)p).sendMessage(pink("✦ "+s));}
 void all(String s){for(Player p:Bukkit.getOnlinePlayers())msg(p,s);}
 Profile profile(Player p){Profile u=st.players.computeIfAbsent(p.getUniqueId(),k->new Profile());u.name=p.getName();return u;}
 UUID user(String s){for(var e:st.players.entrySet())if(e.getValue().name.equalsIgnoreCase(s))return e.getKey();return null;}
 static void write(Path f,String s)throws Exception{
  Path t=f.resolveSibling(f.getFileName()+".tmp");
  Files.writeString(t,s);
  if(f.getParent().endsWith("public"))t.toFile().setReadable(true,false);
  Files.move(t,f,StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
 }
 void save(){
  try{write(dir.resolve("state.json"),JSON.toJson(st));dirty=false;}
  catch(Exception e){bad=true;getLogger().severe("Payments paused. Cannot save: "+e);}
 }
 boolean pay(UUID id,long amount){
  if(bad)return false;
  try{
   var bal=Economy.getMoneyExact(id);
   if(amount<0&&bal.compareTo(BigDecimal.valueOf(-amount))<0)return false;
   if(amount>0)Economy.add(id,BigDecimal.valueOf(amount));
   else if(amount<0)Economy.subtract(id,BigDecimal.valueOf(-amount));
   st.players.get(id).money=bal.doubleValue()+amount;
   return true;
  }catch(Exception e){getLogger().warning("Economy: "+e);return false;}
 }
 void credit(UUID id,long n,String what){
  Profile u=st.players.get(id);u.owed+=n;dirty=true;
  Player p=Bukkit.getPlayer(id);
  if(p!=null)msg(p,what+"  +$"+n);
 }
 void settle(){
  for(var e:st.players.entrySet()){
   Profile u=e.getValue();
   if(u.owed>0&&pay(e.getKey(),u.owed)){u.owed=0;dirty=true;}
  }
  if(dirty)save();
 }
 void draw(){
  String d=today().toString();
  if(d.equals(st.draw))return;
  if(!st.tickets.isEmpty()){
   UUID win=new ArrayList<>(st.tickets).get(RAND.nextInt(st.tickets.size()));
   long pot=st.tickets.size()*50L;
   credit(win,pot,"Lottery");
   st.last=st.players.get(win).name+" won $"+pot;
   all(st.last+" in the daily lottery!");
   st.tickets.clear();
  }
  st.draw=d;save();
 }
 static final int[] goals={16,45,120},reward={125,600,2000};
 static final String[] objectives={"Harvest mature crops","Defeat hostile mobs","Catch fish"};
 void reset(Profile u){
  for(int i=0;i<3;i++){
   String v=period(i,today());if(!v.equals(u.periods[i])){
    u.steps[i]=0;u.claimed[i]=false;u.periods[i]=v;
   }
  }
  if(!today().toString().equals(u.earnedDate)){u.earned=0;u.earnedDate=today().toString();}
 }
 void progress(Player p,int job){
  if(p.getGameMode()!=GameMode.SURVIVAL)return;
  Profile u=profile(p);reset(u);dirty=true;
  int i=job-1;
  if(i>=0&&u.steps[i]<goals[i]&&++u.steps[i]==goals[i])msg(p,"Quest ready! /quests claim");
  if(u.job.equals(JOBS.get(job))&&u.earned<1500){
   int n=Math.min(1500-u.earned,new int[]{2,1,5,6}[job]);u.earned+=n;u.owed+=n;
  }
 }
 @EventHandler(priority=EventPriority.MONITOR,ignoreCancelled=true)
 public void mine(BlockBreakEvent e){
  Block b=e.getBlock();if(!e.isDropItems())return;
  if(b.getType()==Material.STONE||b.getType()==Material.DEEPSLATE)progress(e.getPlayer(),0);
  if(Set.of(Material.WHEAT,Material.CARROTS,Material.POTATOES,Material.BEETROOTS).contains(b.getType())&&b.getBlockData() instanceof Ageable a&&a.getAge()==a.getMaximumAge())progress(e.getPlayer(),1);
 }
 @EventHandler(priority=EventPriority.MONITOR,ignoreCancelled=true)
 public void fish(PlayerFishEvent e){if(e.getState()==PlayerFishEvent.State.CAUGHT_FISH&&e.getCaught() instanceof Item it&&Set.of(Material.COD,Material.SALMON,Material.PUFFERFISH,Material.TROPICAL_FISH).contains(it.getItemStack().getType()))progress(e.getPlayer(),3);}
 @EventHandler(priority=EventPriority.HIGH)
 public void death(PlayerDeathEvent e){
  if(e.isCancelled())return;
  Player p=e.getEntity(),k=p.getKiller();Profile u=profile(p);
  e.deathMessage(pink("✧ "+p.getName()+(k!=null?" fell to "+k.getName():" "+List.of("became a falling petal","took the scenic route to respawn","left a ghost in the garden").get(RAND.nextInt(3)))+"."));
  if(k!=null&&!p.equals(k)&&u.bounty>0){
   profile(k);credit(k.getUniqueId(),u.bounty,"Bounty on "+p.getName());u.bounty=0;save();
  }
 }
 static boolean near(Location a,Location b,double r){return a!=null&&b!=null&&a.getWorld().equals(b.getWorld())&&a.distanceSquared(b)<=r*r;}
 Location site(String s){Spot t=st.sites.get(s);return t==null?null:t.loc();}
 boolean safe(Location l){
  if(l==null||!l.getWorld().getWorldBorder().isInside(l))return false;
  Block b=l.getBlock(),floor=b.getRelative(0,-1,0);
  return b.getType().isAir()&&b.getRelative(0,1,0).getType().isAir()&&floor.getType().isSolid()&&!Set.of(Material.MAGMA_BLOCK,Material.CACTUS,Material.CAMPFIRE,Material.SOUL_CAMPFIRE).contains(floor.getType());
 }
 void go(Player p,Location l){
  if(l==null||!safe(l)){msg(p,"Destination unavailable or obstructed.");return;}
  long t=now();if(locks.getOrDefault(p.getUniqueId(),0L)>t){msg(p,"Wait a moment.");return;}
  locks.put(p.getUniqueId(),t+10);Location start=p.getLocation();msg(p,"Stand still for 3 seconds.");
  Bukkit.getScheduler().runTaskLater(this,()->{
   if(p.isOnline()&&!p.isDead()&&near(start,p.getLocation(),.4)&&safe(l))p.teleport(l);
   else if(p.isOnline())msg(p,"Teleport cancelled.");
  },60);
 }

 List<Entity> decor=new ArrayList<>();
 String currentSeason="";
 String season(){return switch(today().getMonthValue()){case 12,1,2->"Winter";case 3,4,5->"Spring";case 6,7,8->"Summer";default->"Autumn";};}
 void clearDecor(){for(Entity e:decor)e.remove();decor.clear();}
 void decorate(){
  clearDecor();Location h=site("hub");if(h==null)return;
  currentSeason=season();
  Material mat=switch(currentSeason){case "Winter"->Material.BLUE_ICE;case "Spring"->Material.CHERRY_LEAVES;case "Summer"->Material.SUNFLOWER;default->Material.JACK_O_LANTERN;};
  for(int i=0;i<3;i++){
   String cmd=List.of("shop","warpboard","quests").get(i);
   Location l=h.clone().add((i-1)*4,0,-5);l.setYaw(0);
   Villager v=l.getWorld().spawn(l,Villager.class,q->{
    q.setAI(false);q.setGravity(false);q.setSilent(true);q.setInvulnerable(true);q.setCollidable(false);q.setPersistent(false);
    q.getPersistentDataContainer().set(key,PersistentDataType.STRING,cmd);
   });decor.add(v);
   String title=List.of("✦ Market","✦ Warps","✦ Quests").get(i);
   holo(l.clone().add(0,2.35,0),title);
  }
  holo(h.clone().add(0,3.6,-5),"✧ "+currentSeason+" at aidan.im ✧");
  for(int i=0;i<12;i++){
   double a=i*Math.PI/6;
   Location l=h.clone().add(7*Math.sin(a),2.8+.4*Math.cos(2*a),7*Math.cos(a));
   decor.add(l.getWorld().spawn(l,ItemDisplay.class,q->{q.setItemStack(new ItemStack(mat));q.setPersistent(false);q.setBillboard(Display.Billboard.VERTICAL);}));
  }
 }
 void holo(Location l,String s){
  decor.add(l.getWorld().spawn(l,TextDisplay.class,q->{q.text(pink(s));q.setShadowed(true);q.setBillboard(Display.Billboard.CENTER);q.setPersistent(false);}));
 }
 @EventHandler public void npc(PlayerInteractEntityEvent e){
  String cmd=e.getRightClicked().getPersistentDataContainer().get(key,PersistentDataType.STRING);
  if(cmd==null)return;e.setCancelled(true);
  if(e.getHand()==EquipmentSlot.HAND)Bukkit.getScheduler().runTask(this,()->e.getPlayer().performCommand(cmd));
 }
 @EventHandler public void counter(PlayerInteractEvent e){
  if(e.getHand()!=EquipmentSlot.HAND||e.getAction()!=Action.RIGHT_CLICK_BLOCK||e.getClickedBlock()==null)return;
  Location c=site("casino");if(c==null)return;
  Block b=e.getClickedBlock();
  if(!b.getWorld().equals(c.getWorld())||Math.abs(b.getX()-c.getBlockX())>4||b.getZ()!=c.getBlockZ()-5||b.getY()<c.getBlockY()||b.getY()>c.getBlockY()+1)return;
  e.setCancelled(true);
  Panel panel=new Panel();
  panel.add(11,"Buy one ticket · $50",Material.PAPER,"lottery buy");
  panel.add(15,"Current pot · $"+st.tickets.size()*50L,Material.GOLD_INGOT,"lottery");
  e.getPlayer().openInventory(panel.inv);
 }
 void fx(Player p){
  String fx=profile(p).cosmetic;
  Location l=p.getLocation();
  if(fx.equals("trail"))p.getWorld().spawnParticle(Particle.CHERRY_LEAVES,l.add(0,.4,0),2,.16,.08,.16,0);
  if(fx.equals("wings")&&!p.isSneaking()){
   double a=Math.toRadians(l.getYaw());
   for(int i=-5;i<=5;i++){
    double r=.21*i;
    p.getWorld().spawnParticle(Particle.END_ROD,l.clone().add(r*Math.cos(a)+.35*Math.sin(a),.85+Math.abs(r)+.12*Math.sin(ticks*.9),r*Math.sin(a)-.35*Math.cos(a)),1,0,0,0,0);
   }
  }
 }
 @EventHandler public void join(PlayerJoinEvent e){
  Player p=e.getPlayer();profile(p).session=System.currentTimeMillis();aud(p).showBossBar(bar);
  for(int i=0;i<3;i++){
   final int frame=i;
   Bukkit.getScheduler().runTaskLater(this,()->{
    if(p.isOnline())aud(p).showTitle(Title.title(pink(List.of("✧","✧ aidan.im ✧","✦ Welcome, "+p.getName()+" ✦").get(frame)),pink("/bloom  ·  /daily  ·  /quests"),Title.Times.times(Duration.ofMillis(120),Duration.ofMillis(frame==2?2200:500),Duration.ofMillis(300))));
   },10+i*13);
  }
 }
 Audience aud(Player p){return p;}
 void fight(Player p){
  Location l=site("arena");
  if(!near(l,p.getLocation(),12)){msg(p,"Visit /arena and use /boss fight inside.");return;}
  if(p.getGameMode()!=GameMode.SURVIVAL){msg(p,"Switch to survival.");return;}
  if(boss!=null||st.cooldown>now()){msg(p,boss!=null?"Battle in progress.":"Next battle in "+(st.cooldown-now())+"s.");return;}
  if(!safe(l)){msg(p,"Clear the arena center.");return;}
  boolean bull=RAND.nextBoolean();
  var mob=(LivingEntity)l.getWorld().spawnEntity(l,bull?EntityType.RAVAGER:EntityType.HUSK);
  if(!mob.isValid()){msg(p,"Boss spawn blocked. Check the region and difficulty.");return;}
  if(mob instanceof org.bukkit.entity.Ageable growth)growth.setAdult();
  boss=mob;ends=now()+300;fighters.clear();
  mob.setPersistent(false);mob.setRemoveWhenFarAway(false);
  mob.customName(pink(bull?"Rosehorn":"The Lantern King"));mob.setCustomNameVisible(true);
  mob.getAttribute(Attribute.MAX_HEALTH).setBaseValue(350);mob.setHealth(350);
  if(mob.getAttribute(Attribute.SCALE)!=null)mob.getAttribute(Attribute.SCALE).setBaseValue(bull?1.4:2.5);
  ((Mob)mob).setTarget(p);
  all("Boss battle at /arena! $300 per participating survivor.");
 }
 @EventHandler(priority=EventPriority.MONITOR,ignoreCancelled=true)
 public void hit(EntityDamageByEntityEvent e){
  if(boss==null||!boss.equals(e.getEntity()))return;
  Object d=e.getDamager() instanceof Projectile arrow?arrow.getShooter():e.getDamager();
  if(d instanceof Player p&&p.getGameMode()==GameMode.SURVIVAL&&near(site("arena"),p.getLocation(),16))fighters.add(p.getUniqueId());
 }
 @EventHandler(priority=EventPriority.MONITOR,ignoreCancelled=true)
 public void kill(EntityDeathEvent e){
  Player p=e.getEntity().getKiller();
  if(p!=null&&e.getEntity() instanceof Monster)progress(p,2);
  if(!e.getEntity().equals(boss))return;
  boss=null;st.cooldown=now()+900;
  for(UUID id:fighters){
   Player q=Bukkit.getPlayer(id);
   if(q!=null&&!q.isDead()&&q.getGameMode()==GameMode.SURVIVAL&&near(site("arena"),q.getLocation(),16))credit(id,300,"Boss victory");
  }
  all("Victory in the arena!");save();
 }
 void pulse(){
  ticks++;
  for(Player p:Bukkit.getOnlinePlayers())if(ticks%2==0)fx(p);
  if(ticks%5!=0)return;
  if(boss!=null){
   if(!boss.isValid()||now()>ends||!near(site("arena"),boss.getLocation(),25)){
    boss.remove();boss=null;all("The arena has reset.");
   }else{
    if(!near(site("arena"),boss.getLocation(),13))boss.teleport(site("arena"));
    bar.name(pink("✦ Arena boss  ·  "+(int)boss.getHealth()+" HP  ·  "+(ends-now())+"s"));
    bar.progress((float)Math.min(1,boss.getHealth()/350));
   }
  }
  if(boss==null){
   bar.progress(1);bar.name(pink(List.of(st.announcement,"✦ /pwarp  ·  /bounty  ·  /leaderboards","✦ /casino  ·  /lottery  ·  /arena  ·  /boss fight").get((ticks/400)%3)));
  }
  if(ticks%50==0){
   draw();settle();snapshot();
   Location h=site("hub");if(h!=null&&h.getWorld().isChunkLoaded(h.getBlockX()>>4,h.getBlockZ()>>4)&&(!season().equals(currentSeason)||decor.stream().anyMatch(q->!q.isValid())))decorate();
  }
  mapTick();
 }
 final Map<String,String> menu=new LinkedHashMap<>();
 class Panel implements InventoryHolder{
  Inventory inv=Bukkit.createInventory(this,27,pink("✦ aidan.im  /  survival"));
  Map<Integer,String> actions=new HashMap<>();
  public Inventory getInventory(){return inv;}
  void add(int i,String title,Material m,String command){
   var it=new ItemStack(m);var meta=it.getItemMeta();meta.displayName(pink(title));it.setItemMeta(meta);inv.setItem(i,it);actions.put(i,command);
  }
 }
 @EventHandler public void click(InventoryClickEvent e){
  if(!(e.getView().getTopInventory().getHolder() instanceof Panel b))return;
  e.setCancelled(true);String action=b.actions.get(e.getRawSlot());
  if(action!=null&&e.getWhoClicked() instanceof Player p)Bukkit.getScheduler().runTask(this,()->{
   if(p.getOpenInventory().getTopInventory().getHolder()==b){p.closeInventory();p.performCommand(action);}
  });
 }
 @EventHandler public void drag(InventoryDragEvent e){if(e.getView().getTopInventory().getHolder() instanceof Panel)e.setCancelled(true);}
 void panel(Player p){
  Panel b=new Panel();int i=0;
  for(String s:"daily jobs quests bounty pwarp lottery casino arena boss leaderboards style bloomlink".split(" ")){
   Material m=Material.valueOf("SUNFLOWER IRON_PICKAXE BOOK BOW ENDER_PEARL PAPER GOLD_BLOCK SHIELD TOTEM_OF_UNDYING DIAMOND CHERRY_SAPLING CHAINMAIL_HELMET".split(" ")[i]);
   b.add(10+i%6+9*(i/6),"/"+s,m,s);i++;
  }
  p.openInventory(b.inv);
 }

 Deque<Long> queue=new ArrayDeque<>();
 int mapUpdates;
 void mapTick(){
  World w=Bukkit.getWorlds().getFirst();
  if(queue.isEmpty())for(Chunk c:w.getLoadedChunks())queue.add(((long)c.getX()<<32)|(c.getZ()&0xffffffffL));
  if(queue.isEmpty())return;
  long k=queue.remove();int x=(int)(k>>32),z=(int)k;
  if(!w.isChunkLoaded(x,z))return;
  int[] tile=new int[16];
  for(int i=0;i<16;i++){
   int a=x*16+2+i%4*4,b=z*16+2+i/4*4;
   Block top=w.getHighestBlockAt(a,b,HeightMap.MOTION_BLOCKING);
   String m=top.getType().name();
   int shade=m.contains("WATER")?1:m.contains("SAND")?2:m.contains("CHERRY")?3:m.contains("LEAVES")?4:m.contains("GRASS")||m.contains("MOSS")?5:m.contains("SNOW")||m.contains("ICE")?6:m.contains("LOG")||m.contains("PLANK")?7:m.contains("LAVA")?8:0;
   tile[i]=(top.getY()+128)*10+shade;
  }
  tiles.put(x+","+z,tile);
  if(tiles.size()>4096)tiles.remove(tiles.keySet().iterator().next());
  mapUpdates++;
 }
 void snapshot(){
  Map<String,Object> pub=new TreeMap<>(),codes=new HashMap<>();
  for(Player p:Bukkit.getOnlinePlayers()){
   Profile u=profile(p);u.playtime=p.getStatistic(Statistic.PLAY_ONE_MINUTE)/20;
   u.kills=p.getStatistic(Statistic.PLAYER_KILLS);
   int count=0;
   for(Material m:ores)count+=p.getStatistic(Statistic.MINE_BLOCK,m);
   u.mining=count;
   try{u.money=Economy.getMoneyExact(p.getUniqueId()).doubleValue();}catch(Exception ignored){}
   if(u.expiry>now())codes.put(u.code,Map.of("id",p.getUniqueId().toString(),"name",p.getName(),"until",u.expiry));
  }
  for(var e:st.players.entrySet()){
   Profile u=e.getValue();if(u.name.isBlank())continue;
   pub.put(u.name,Map.of("money",u.money,"playtime",u.playtime,"kills",u.kills,"mining",u.mining,"job",u.job,"online",Bukkit.getPlayer(e.getKey())!=null,"joined",u.session));
  }
  List<Map<String,String>> bans=new ArrayList<>();
  for(var entry:Bukkit.getBanList(BanListType.PROFILE).getBanEntries()){
   if(bans.size()>=200)break;
   bans.add(Map.of("time",entry.getCreated().toInstant().toString(),"action",entry.getExpiration()==null?"Active ban":"Active temporary ban"));
  }
  String json=JSON.toJson(Map.of("updated",now(),"players",pub,"history",st.history,"bans",bans));
  String privateData=JSON.toJson(codes);
  boolean send=mapUpdates>=75;var copy=send?new LinkedHashMap<>(tiles):null;if(send)mapUpdates=0;
  io.submit(()->{try{
   write(dir.resolve("public/stats.json"),json);write(dir.resolve("codes.json"),privateData);
   if(copy!=null)write(dir.resolve("public/map.json"),JSON.toJson(copy));
  }catch(Exception e){getLogger().warning(e.toString());}});
  dirty=true;
 }
 List<Material> ores=new ArrayList<>();
 double metric(Profile u,String k){return switch(k){case "playtime"->u.playtime;case "kills"->u.kills;case "mining"->u.mining;default->u.money;};}
 void record(String s){
  st.history.addFirst(Map.of("time",Instant.now().toString(),"action",s));
  if(st.history.size()>200)st.history.removeLast();save();
 }
 @EventHandler(priority=EventPriority.MONITOR,ignoreCancelled=true)
 public void console(ServerCommandEvent e){moderation(e.getCommand());}
 @EventHandler(priority=EventPriority.MONITOR,ignoreCancelled=true)
 public void chatCommand(PlayerCommandPreprocessEvent e){
  String word=e.getMessage().substring(1).split(" ")[0].toLowerCase(Locale.ROOT);
  if(e.getPlayer().hasPermission("essentials."+word)||e.getPlayer().hasPermission("minecraft.command."+word))moderation(e.getMessage().substring(1));
 }
 void moderation(String input){
  String[] pieces=input.trim().toLowerCase(Locale.ROOT).split(" +");
  if(pieces.length<2)return;
  String cmd=pieces[0].replaceFirst("^(essentials|minecraft):","");
  if(Set.of("tempban","ban","ban-ip","mute","unmute","unban","pardon","warn").contains(cmd))record(cmd+" command");
 }
 @EventHandler(priority=EventPriority.MONITOR,ignoreCancelled=true)
 public void kick(PlayerKickEvent e){
  String cause=e.getCause().name();if(Set.of("BANNED","IP_BANNED","KICK_COMMAND","KICKED").contains(cause))record(cause.contains("BAN")?"Ban":"Kick");
 }
 @Override public boolean onCommand(CommandSender sender,Command cmd,String label,String[] a){
  String c=cmd.getName(),arg=a.length==0?"":a[0].toLowerCase(Locale.ROOT);
  if(c.equals("bloomadmin")){
   if(!sender.hasPermission("bloom.manage"))return true;
   if(arg.equals("announce")&&a.length>1){st.announcement=String.join(" ",Arrays.copyOfRange(a,1,a.length));save();msg(sender,"Updated.");}
   else if(arg.equals("record")&&a.length==2&&List.of("Mute","Ban","Warning","Kick","Unban","Unmute").contains(a[1])){record(a[1]);msg(sender,"Recorded.");}
   else if(sender instanceof Player p&&List.of("hub","arena","casino").contains(arg)){
    if(arg.equals("arena")&&boss!=null){msg(p,"Finish the active fight first.");return true;}
    if(!arg.equals("hub")&&!safe(p.getLocation())){msg(p,"Stand on the gold center block.");return true;}
    st.sites.put(arg,new Spot(p.getLocation().getBlock().getLocation().add(.5,0,.5)));save();
    if(arg.equals("hub"))decorate();msg(p,"Saved "+arg+" location.");
   }else msg(sender,"/bloomadmin hub | arena | casino | announce <text> | record <Ban, Kick, Mute, Warning, Unban, Unmute>");
   return true;
  }
  if(!(sender instanceof Player p))return true;
  UUID id=p.getUniqueId();Profile u=profile(p);reset(u);
  switch(c){
   case "bloom"->panel(p);
   case "daily"->{
    if(today().toString().equals(u.daily)){msg(p,"Already collected. Resets at midnight Chicago time.");break;}
    int streak=today().minusDays(1).toString().equals(u.daily)?Math.min(7,u.streak+1):1;
    int amount=75+25*streak;
    if(!pay(id,amount)){msg(p,"Payment unavailable.");break;}
    u.daily=today().toString();u.streak=streak;save();msg(p,"Day "+streak+"  +$"+amount);
   }
   case "jobs"->{
    if(JOBS.contains(arg)){u.job=arg;save();msg(p,"Active job: "+arg);}
    else{msg(p,"/jobs miner · farmer · hunter · angler");msg(p,"Stone $2 · crops $1 · monsters $5 · fish $6. Active: "+u.job+"  $"+u.earned+"/1500 today.");}
   }
   case "quests"->{
    for(int i=0;i<3;i++){
     if(arg.equals("claim")&&!u.claimed[i]&&u.steps[i]>=goals[i]&&pay(id,reward[i])){u.claimed[i]=true;save();}
     msg(p,PERIOD.get(i)+" · "+objectives[i]+" "+u.steps[i]+"/"+goals[i]+" · $"+reward[i]+(u.claimed[i]?" paid":""));
    }msg(p,"/quests claim");
   }
   case "bounty"->{
    if(a.length!=2||!a[1].matches("[1-9][0-9]{0,5}")){
     msg(p,"/bounty <player> <amount> · awarded on PvP kill");
     st.players.values().stream().filter(q->q.bounty>0).sorted(java.util.Comparator.comparingLong((Profile q)->-q.bounty)).limit(10).forEach(q->msg(p,q.name+" $"+q.bounty));break;
    }
    UUID target=user(a[0]);int amount=Integer.parseInt(a[1]);
    if(target==null||target.equals(id)||!pay(id,-amount)){msg(p,"Check name and funds. You cannot target yourself.");break;}
    st.players.get(target).bounty+=amount;save();all("Bounty on "+a[0]+" increased by $"+amount);
   }
   case "lottery"->{
    draw();
    if(arg.equals("buy")){
     if(st.tickets.contains(id)||!pay(id,-50)){msg(p,"Already entered or insufficient balance.");break;}
     st.tickets.add(id);save();msg(p,"Ticket purchased.");
    }
    msg(p,"$"+(50*st.tickets.size())+" pot · /lottery buy · $50 once per day · midnight Chicago time");msg(p,st.last);
   }
   case "pwarp"->{
    if(a.length==2&&a[1].matches("[a-zA-Z0-9_-]{1,20}")){
     String k=a[1].toLowerCase(Locale.ROOT);
     if(arg.equals("set")&&!st.owners.containsKey(k)&&!st.owners.containsValue(id)&&safe(p.getLocation())){
      st.warps.put(k,new Spot(p.getLocation().getBlock().getLocation().add(.5,0,.5)));st.owners.put(k,id);save();msg(p,"Created /pwarp "+k);break;
     }
     if(arg.equals("remove")&&(id.equals(st.owners.get(k))||p.hasPermission("bloom.manage"))){
      st.warps.remove(k);st.owners.remove(k);save();msg(p,"Removed "+k);break;
     }
    }
    if(st.warps.containsKey(arg))go(p,st.warps.get(arg).loc());
    else{msg(p,"/pwarp set <name> · /pwarp remove <name> · one public warp each");msg(p,"Destinations: "+String.join(", ",st.warps.keySet()));}
   }
   case "arena","casino"->{
    Location l=site(c);if(l!=null&&c.equals("arena"))l.add(0,0,8);go(p,l);
    if(c.equals("casino"))msg(p,"Right-click the red counter or /lottery buy · $50 game money");
   }
   case "boss"->{if(arg.equals("fight"))fight(p);else msg(p,"/arena then /boss fight · survive 5 minutes or defeat the boss to end the fight. Win to earn $300.");}
   case "style"->{if(List.of("off","trail","wings").contains(arg)){u.cosmetic=arg;save();msg(p,"Style: "+arg);}else msg(p,"/style wings · trail · off");}
   case "leaderboards"->{
    if(!METRICS.contains(arg)){msg(p,"/leaderboards money | playtime | kills | mining");break;}
    st.players.values().stream().sorted(java.util.Comparator.comparingDouble((Profile v)->-metric(v,arg))).limit(10).forEach(v->msg(p,v.name+"  "+(long)metric(v,arg)+(arg.equals("playtime")?"s":"")));
   }
   case "bloomlink"->{
    if(u.expiry>now()+290){msg(p,"Wait ten seconds before requesting a fresh code.");break;}
    u.code=UUID.randomUUID().toString().replace("-","").substring(0,16);u.expiry=now()+300;save();
    msg(p,"DM the aidan.im bot within 5 minutes. Stay online. Private code:");
    aud(p).sendMessage(Component.text("link "+u.code));snapshot();
   }
  }
  return true;
 }
 public void onEnable(){
  dir=getDataFolder().toPath();key=new NamespacedKey(this,"vendor");
  try{
   Files.createDirectories(dir.resolve("public"));
   Path path=dir.resolve("state.json");
   if(Files.exists(path))st=Objects.requireNonNull(JSON.fromJson(Files.readString(path),State.class));
   Path map=dir.resolve("public/map.json");
   if(Files.exists(map))tiles=JSON.fromJson(Files.readString(map),new com.google.gson.reflect.TypeToken<LinkedHashMap<String,int[]>>(){}.getType());
   else write(map,"{}");
  }catch(Exception e){bad=true;throw new IllegalStateException("Cannot read Bloom data",e);}
  for(Material m:Material.values())if(!m.name().startsWith("LEGACY_")&&m.isBlock()&&m!=Material.AIR&&(m.name().endsWith("_ORE")||Set.of(Material.STONE,Material.DEEPSLATE,Material.NETHERRACK,Material.ANCIENT_DEBRIS).contains(m)))ores.add(m);
  var gm=net.luckperms.api.LuckPermsProvider.get().getGroupManager();
  gm.createAndLoadGroup("bloomboost").thenCompose(group->{
   group.data().add(net.luckperms.api.node.types.InheritanceNode.builder("booster").build());
   return gm.saveGroup(group);
  }).exceptionally(ex->{getLogger().warning("Booster setup: "+ex);return null;});
  Bukkit.getPluginManager().registerEvents(this,this);
  Bukkit.getScheduler().runTaskLater(this,this::decorate,60);
  Bukkit.getScheduler().runTaskTimer(this,this::pulse,20,4);
 }
 public void onDisable(){
  if(boss!=null)boss.remove();clearDecor();
  for(Player p:Bukkit.getOnlinePlayers())aud(p).hideBossBar(bar);
  if(!bad)settle();io.shutdown();
 }
}'''
WEB=r'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Bloom • mc.aidan.im</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#180d19;color:#fff1f8;font:16px/1.5 system-ui}header,main,footer{max-width:1120px;margin:auto;padding:24px}header,nav,.row{display:flex;flex-wrap:wrap;align-items:center;gap:18px}header,.row{justify-content:space-between}a{color:inherit;text-decoration:none}a:hover,[aria-current]{color:#ff9ad2}b{color:#ff9ad2}strong{font-size:24px;letter-spacing:-1px}.art{background:linear-gradient(90deg,#240d21f5,#33052966),url('/valley.png') center 58%/cover;padding:clamp(28px,6vw,72px);border:1px solid #784060;border-radius:18px}h1{font-size:clamp(38px,7vw,74px);line-height:1;margin:24px 0;letter-spacing:-.055em}small,footer{color:#d8b2ce}button,input,select,.cta{border:1px solid #744461;background:#30182a;color:white;border-radius:9px;padding:11px 16px;font:inherit;max-width:100%}button,.cta{cursor:pointer}.cta,button:hover{color:#240c20;background:#ff99d8;font-weight:bold}.cta:hover{color:black}.tools{display:flex;gap:10px;flex-wrap:wrap;margin:22px 0}article{padding:20px 0;border-bottom:1px solid #512a43}canvas{width:100%;height:55vh;touch-action:none;background:#271927;border-radius:12px}code{color:#ffacd9}p{max-width:64ch}#status{display:block;margin:14px 0}#list{overflow-wrap:anywhere}h2{margin:24px 0 0}.row span{font-variant-numeric:tabular-nums}
</style>
<header><a href="/"><strong>✦ aidan.im</strong></a><nav><a href="/map">Map</a><a href="/stats">Players</a><a href="/leaderboards">Rankings</a><a href="/punishments">Moderation</a><a class="cta" href="/apply">Apply ↗</a></nav></header>
<main><section class="art"><b>JAVA + BEDROCK　 /　 SURVIVAL</b><h1 id="title">Bloom</h1><div>mc.aidan.im</div></section><small id="status" role="status">Connecting…</small><div id="tools" class="tools"></div><section id="list"></section></main>
<footer>✦ <a href="https://discord.gg/Dn3CdsQ5qF">Join Discord ↗</a>　·　Use /bloomlink in-game to connect your account.</footer>
<script>
const $=s=>document.getElementById(s),path=location.pathname.slice(1),titles={map:'World map',stats:'Player profiles',leaderboards:'Leaderboards',punishments:'Moderation log'};
$('title').textContent=titles[path]||'Welcome to Bloom.';
document.querySelectorAll('nav a').forEach(a=>{if(a.pathname===location.pathname)a.setAttribute('aria-current','page')});
let data={},tiles={},x=212,z=170,scale=1.7,canvas,drag;
const labels={money:'Balance',playtime:'Playtime',kills:'Player kills',mining:'Mining'};
function el(tag,s,to){let n=document.createElement(tag);n.textContent=s;to.append(n);return n}
function row(a,b){let n=el('article','',$('list'));n.className='row';el('b',a,n);el('span',b,n);return n}
function fmt(k,n){return k==='money'?'$'+n.toLocaleString():k==='playtime'?Math.floor(n/3600)+'h '+Math.floor(n/60)%60+'m':n.toLocaleString()}
let search=el('input','',$('tools'));search.placeholder='Search a player';search.hidden=path!=='stats';search.value=new URLSearchParams(location.search).get('player')||'';search.oninput=draw;
let sort=el('select','',$('tools'));sort.hidden=path!=='leaderboards';for(let k in labels)el('option',labels[k],sort).value=k;sort.onchange=draw;
if(path==='map'){
 canvas=el('canvas','',$('list'));
 function zoom(f){scale=Math.max(.08,Math.min(12,scale*f));paint()}
 for(let [name,fn] of [['−',()=>zoom(.65)],['+',()=>zoom(1.55)],['Spawn',()=>{x=212;z=170;scale=1.7;paint()}]])el('button',name,$('tools')).onclick=fn;
 el('span','',$('tools')).id='coords';
 canvas.onpointerdown=e=>{drag=[e.clientX,e.clientY];canvas.setPointerCapture(e.pointerId)};
 canvas.onpointermove=e=>{if(drag){x-=(e.clientX-drag[0])/scale;z-=(e.clientY-drag[1])/scale;drag=[e.clientX,e.clientY];paint()}};
 canvas.onlostpointercapture=canvas.onpointerup=()=>drag=null;
 canvas.onwheel=e=>{e.preventDefault();zoom(e.deltaY>0?.85:1.18)};
 window.onresize=paint;
 el('small','Drag to explore the Overworld. Each pixel samples four blocks. Unvisited or unloaded areas may be blank or out of date.',$('list'))
}
function paint(){
 let w=canvas.width=canvas.clientWidth,h=canvas.height=canvas.clientHeight,c=canvas.getContext('2d'),colors=['#948596','#4b89ad','#eed199','#ff9abc','#457660','#97b477','#d6f1ff','#aa7359','#ff782b'];
 for(let [k,v] of Object.entries(tiles)){
 let [a,b]=k.split(',').map(Number),u=w/2+(16*a-x)*scale,t=h/2+(16*b-z)*scale;if(u>w||t>h||u+16*scale<0||t+16*scale<0)continue;
 v.forEach((q,i)=>{c.fillStyle=colors[q%10];c.globalAlpha=Math.max(.55,Math.min(1,.82+(Math.floor(q/10)-192)/180));c.fillRect(u+i%4*4*scale,t+Math.floor(i/4)*4*scale,4*scale+.8,4*scale+.8)})}
 c.globalAlpha=1;c.fillStyle='white';c.font='bold 15px system-ui';c.fillText('✦ Spawn',w/2+(212-x)*scale,h/2+(170-z)*scale);
 $('coords').textContent='X '+Math.round(x)+' · Z '+Math.round(z)
}
function draw(){
 if(!data.players)return;
 let players=Object.entries(data.players),online=players.filter(([,p])=>p.online).length;
 $('status').textContent=(Date.now()/1000-data.updated>45?'Last known snapshot':online+' online')+' · '+new Date(1000*data.updated).toLocaleString();
 if(canvas){paint();return}
 $('list').replaceChildren();
 if(path==='stats'){
 for(let [name,p] of players.filter(([n])=>n.toLowerCase().includes(search.value.toLowerCase()))){
 row(name+(p.online?' • online':''),[p.job,...Object.keys(labels).map(k=>labels[k]+' '+fmt(k,p[k]))].filter(Boolean).join('   ·   '))}
 }else if(path==='leaderboards'){
 let k=sort.value;players.sort((a,b)=>b[1][k]-a[1][k]).forEach(([n,p],i)=>{let r=row((i+1)+'   '+n,fmt(k,p[k]));let a=el('a','Profile ↗',r);a.href='/stats?player='+encodeURIComponent(n)})
 }else if(path==='punishments'){
 el('p','Recent anonymous moderation events. To report a player or appeal a ban, DM the aidan.im Discord bot with “report” or “appeal” followed by the player name and details.',$('list'));
 el('h2','Active bans',$('list'));(data.bans||[]).forEach(e=>row(e.action,new Date(e.time).toLocaleString()));if(!data.bans?.length)row('No active profile bans','');
 el('h2','Moderation activity',$('list'));el('small','Command entries show attempts. Check the active list for current bans.',$('list'));
 data.history.forEach(e=>row(e.action,new Date(e.time).toLocaleString()));if(!data.history.length)row('No recorded actions','')
 }else{
 for(let [a,b] of [['Start here','/daily · /jobs · /quests'],['Meet the community','/pwarp · /bounty · /leaderboards'],['After dark','/arena · /boss fight · /casino · /lottery'],['Your style','/style wings · /style trail · /style off']])row(a,b)
 }
 if(!$('list').children.length)el('p','No matching players yet.',$('list'))
}
async function update(){try{let r=await fetch('/stats.json',{cache:'no-store'});data=await r.json();if(canvas)tiles=await (await fetch('/map.json',{cache:'no-store'})).json();draw()}catch{$('status').textContent='Live feed unavailable. Retrying soon.'}}
update();setInterval(update,15000)
</script></html>'''
CADDY=r'''{
 admin off
 auto_https disable_redirects
}
mc.aidan.im {
 encode gzip
 header {
  X-Content-Type-Options nosniff
  Referrer-Policy no-referrer
  X-Frame-Options DENY
 }
 @pages path / /map /stats /leaderboards /punishments
 handle @pages {
  root * /site
  rewrite * /index.html
  file_server
 }
 @live path /map.json /stats.json
 handle @live {
  header Cache-Control no-store
  root * /feed
  file_server
 }
 handle /apply {
  root * /site
  rewrite * /apply.html
  file_server
 }
 @assets path /apply.css /apply.js /valley.png /notice.js /favicon.ico
 handle @assets {
  @wrong not method GET HEAD
  respond @wrong 405
  reverse_proxy https://aidan.im {
   header_up Host aidan.im
   header_up -Cookie
   header_up -Authorization
   header_down -Set-Cookie
  }
 }
 handle /api/minecraft {
  @blocked {
   method POST
   not header Origin https://mc.aidan.im
  }
  respond @blocked 403
  @unsafe not method GET POST
  respond @unsafe 405
  request_body {
   max_size 6KB
  }
  reverse_proxy https://aidan.im {
   header_up Host aidan.im
   header_up Origin https://aidan.im
   header_up -Cookie
   header_up -Authorization
   header_down -Set-Cookie
  }
 }
 handle /portfolio {
  redir https://aidan.im/portfolio
 }
 handle {
  respond 404
 }
}'''
COMMUNITY=r'''"""DM commands for the existing aidan.im reviewer client."""
import json,os,asyncio,time,re,discord
from pathlib import Path
from discord.ext import tasks

def install(bot,cfg,console):
    file=Path(__file__).with_name('community.json')
    state=json.loads(file.read_text()) if file.exists() else {'links':{},'friends':{},'applied':{},'used':{},'seen':{}}
    links=state['links']
    friends=state['friends']
    lock=asyncio.Lock()
    recent={}
    def save():
        temp=file.with_suffix('.tmp')
        temp.write_text(json.dumps(state));temp.chmod(0o600);temp.replace(file)
    def root():return Path(cfg['root'])/'plugins/Bloom'
    def channel():return bot.get_channel(int(cfg['channel']))
    original=bot.on_message
    @bot.event
    async def on_message(message):
        if message.guild or message.author.bot:return
        s=message.content.strip()
        cmd,_,arg=s.partition(' ');cmd=cmd.lower();arg=arg.strip()
        if cmd not in ('link','unlink','friend','unfriend','friends','report','appeal','help'):return await original(message)
        uid=str(message.author.id)
        async def reply(s):await message.channel.send(s,allowed_mentions=discord.AllowedMentions.none())
        ch=channel()
        if not ch:return await reply('Review channel unavailable. Please try later.')
        if recent.get((uid,cmd),0)>time.time():return await reply('Please wait before trying again.')
        recent[uid,cmd]=time.time()+(90 if cmd in ['report','appeal'] else 3)
        if cmd in ('report','appeal'):
            if not 8<=len(arg)<=950:return await reply('Include the player name, what happened and when, in 8–950 characters.')
            e=discord.Embed(title='✦ '+cmd.title(),description=discord.utils.escape_markdown(arg),color=0xff82cc)
            e.add_field(name='Discord ID',value=uid)
            e.add_field(name='Linked player',value=links.get(uid,{}).get('name','Unverified'))
            await ch.send(embed=e,allowed_mentions=discord.AllowedMentions.none())
            return await reply('Sent privately to the server reviewers.')
        if cmd=='help':return await reply('Use /bloomlink in Minecraft, then DM link CODE. Other commands: friend Player, unfriend Player, friends, unlink, report DETAILS, appeal DETAILS.')
        async with lock:
            if cmd=='link':
                try:member=await ch.guild.fetch_member(int(uid))
                except discord.HTTPException:return await reply('Join the server Discord first and try again.')
                try:entry=json.loads((root()/'codes.json').read_text()).get(arg.lower())
                except (OSError,ValueError):return await reply('Link service offline. Try again shortly.')
                if not entry or not re.fullmatch(r'[0-9a-f-]{36}',entry.get('id','')) or entry['until']<=time.time() or arg.lower() in state['used']:return await reply('Invalid or expired code. Get a fresh /bloomlink code.')
                if uid in links or any(x['id']==entry['id'] for x in links.values()):return await reply('An account is already linked. DM unlink from the original account first.')
                links[uid]={'id':entry['id'],'name':entry['name']}
                state['used'][arg.lower()]=entry['until']
                save();return await reply('Linked '+entry['name']+'. Both friends must DM friend Player to enable join alerts.')
            if uid not in links:return await reply('Use /bloomlink in Minecraft first.')
            if cmd=='unlink':
                del links[uid];friends.pop(uid,None)
                for f in friends.values():
                    if uid in f:f.remove(uid)
                save();return await reply('Unlinked and removed friend subscriptions.')
            f=friends.setdefault(uid,[])
            if cmd=='friends':return await reply('Your list: '+(', '.join(links[i]['name'] for i in f if i in links) or 'empty'))
            other=next((i for i,x in links.items() if x['name'].lower()==arg.lower()),None)
            if not other or other==uid:return await reply('Use another linked Minecraft name, including the Bedrock dot.')
            if cmd=='friend' and other not in f and len(f)<25:f.append(other)
            if cmd=='unfriend' and other in f:f.remove(other)
            save();return await reply('Join alerts active.' if other in f and uid in friends.get(other,[]) else 'Join alerts off until both players add each other.')
    last=0
    @tasks.loop(seconds=12)
    async def check():
        nonlocal last
        try:
            ch=channel()
            if not ch:return
            data=json.loads((root()/'public/stats.json').read_text())
            if abs(time.time()-data['updated'])>45:return
            for uid,info in list(links.items()):
                p=data['players'].get(info['name'])
                if not p or not p['online']:continue
                t=p['joined']
                if t==state['seen'].get(uid):continue
                state['seen'][uid]=t;save()
                if abs(time.time()-t/1000)>55:continue
                for fid in list(friends.get(uid,[])):
                    if uid in friends.get(fid,[]) and fid in links:
                        try:await (await bot.fetch_user(int(fid))).send(info['name']+' joined mc.aidan.im ✦')
                        except discord.HTTPException:pass
            if time.time()-last<180:return
            last=time.time()
            active=set()
            for uid,info in list(links.items()):
                try:m=await ch.guild.fetch_member(int(uid))
                except discord.NotFound:continue
                if m.premium_since and links.get(uid)==info:active.add(info['id'])
            applied=state['applied']
            for ident in active|set(applied):
                if not re.fullmatch(r'[0-9a-f-]{36}',ident):continue
                if ident in active:
                    if applied.get(ident,0)>time.time()-1800:continue
                    await console(bot.session,cfg,'lp user '+ident+' parent add bloomboost')
                    applied[ident]=time.time()
                else:
                    await console(bot.session,cfg,'lp user '+ident+' parent remove bloomboost')
                    applied.pop(ident,None)
                save()
            state['used']={k:v for k,v in state['used'].items() if v>time.time()}
        except Exception as e:print('Community sync:',type(e).__name__,flush=True)
    oldready=bot.on_ready
    @bot.event
    async def on_ready():
        if not check.is_running():check.start()
        await oldready()
'''
from pathlib import Path
import hashlib, os, sys, shutil, subprocess, tempfile, tarfile, re, zipfile, urllib.request, time, json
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

    grab('https://repo.maven.apache.org/maven2/com/google/code/gson/gson/2.13.2/gson-2.13.2.jar',build/'gson.jar','dd0ce1b55a3ed2080cb70f9c655850cda86c206862310009dcb5e5c95265a5e0')
    (build/'Bloom.java').write_text(SOURCE)
    subprocess.run(['sudo','docker','run','--rm','--network=none','--user',f'{os.getuid()}:{os.getgid()}','-v',str(build)+':/build','-w','/build','--entrypoint','javac',MAVEN,'-proc:none','-cp','gson.jar:ann.jar:guava.jar:lp.jar:ess.jar:paper.jar:api.jar:key.jar:text-minimessage.jar','-d','.','Bloom.java'],check=True)
    with zipfile.ZipFile(tmp/'bloom.jar','w') as z:
        z.writestr('plugin.yml',"""name: Bloom
version: '1.0'
main: im.aidan.Bloom
api-version: '26.4.1'
depend: [Essentials, LuckPerms]
softdepend: [WarpKeys]
permissions:
  bloom.manage:
    default: op
commands:
  bloom:
    description: Bloom bloom
  daily:
    description: Bloom daily
  jobs:
    description: Bloom jobs
  quests:
    description: Bloom quests
  pwarp:
    description: Bloom pwarp
  lottery:
    description: Bloom lottery
  casino:
    description: Bloom casino
  arena:
    description: Bloom arena
  boss:
    description: Bloom boss
  bounty:
    description: Bloom bounty
  leaderboards:
    description: Bloom leaderboards
  style:
    description: Bloom style
  bloomlink:
    description: Bloom bloomlink
  bloomadmin:
    description: Bloom bloomadmin
    permission: bloom.manage
""")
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
    require(set(jars)=={'bloom'},'Unexpected staged jars')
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
    menu=plugins/'DeluxeMenus/gui_menus/aidanmain.yml'
    if menu.exists():
        data=read(menu)
        items=data['items']
        if data.get('size')==27 and all(v.get('slot')!=22 or k=='bloom' for k,v in items.items()):
            items['bloom']={'material':'CHERRY_SAPLING','slot':22,'priority':0,'display_name':'&d&lBloom &f✦ Rewards & games','click_commands':['[close]','[player] bloom']}
            files[menu]=dump(data)
    for kind,name in [('arena','BloomArena'),('casino','BloomCasino')]:
        files[plugins/'WorldEdit/schematics'/(name+'.schem')]=venue(kind)
    to_move=[p for k in targets for p in old.get(k,[])]
    for k in jars:
        path=plugins/(k+'.jar')
        require(not path.exists() or path in to_move,'Filename collision: '+str(path))
    for p in [*files,*to_move,plugins/'Bloom']:
        require(p.resolve()==p and p.is_relative_to(root),'Unexpected symlink: '+str(p))
    backup.mkdir(mode=0o700,parents=True)
    print('Backup:',backup,flush=True)
    with tarfile.open(backup/'before.tar','w') as archive:
        for p in [*to_move,*files,plugins/'Bloom']:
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
    for folder in (plugins/'Bloom',plugins/'Bloom/public'):
        folder.mkdir(exist_ok=True)
        os.chown(folder,owner.st_uid,owner.st_gid)
        os.chmod(folder,0o755)
    print('Game files ready. Start Paper after setup.')
def venue(kind):
    import struct,gzip,math
    arena=kind=='arena'
    r=18 if arena else 13
    b={}
    def put(x,y,z,m):b[x,y,z]=m
    def post(x,z,a,h,m):
        for y in range(a,h+1):put(x,y,z,m)
    D='polished_deepslate';K='deepslate_bricks';P='cherry_planks';A='dark_oak_planks';H='pearlescent_froglight';G='gold_block';L='stripped_mangrove_log';W='smooth_quartz'
    for x in range(-r,r+1):
        for z in range(-r,r+1):
            a,c=sorted([abs(x),abs(z)])
            d=math.hypot(x,z)
            if arena:
                if d>18.45:continue
                put(x,-1,z,K)
                put(x,0,z,G if d<.1 else P if a==0 or a==c else H if 9<d<9.5 else D if 12<d else 'stone_bricks')
                if d>=13:
                    h=min(6,int(d)-12)
                    post(x,z,1,h,K)
                    put(x,h,z,P if h%2 else D)
                    if d>=17:post(x,z,h+1,8,L if (x+z)%4==0 else D)
            else:
                put(x,-1,z,K)
                put(x,0,z,G if d==0 or 5<=d<5.5 else H if x%5==0 and z%5==0 else 'purpur_block' if a==c else A if c<10 else D)
                if c==10 and not (a<3 and z==10):
                    post(x,z,1,6,L if a%5==0 else P)
                    if a%5:post(x,z,2,4,'magenta_stained_glass')
                if c<=12:
                    y=7+(12-c)//2
                    put(x,y,z,K if c%2==0 else 'crimson_planks')
                    if c%2==0:put(x,y-1,z,D)
                    if c==12 and a%4==0:put(x,5,z,'lantern[hanging=true]')
    if arena:
        for i in range(16):
            x,z=round(16*math.cos(i*math.pi/8)),round(16*math.sin(i*math.pi/8))
            post(x,z,4,10,L);put(x,9,z,H);put(x,11,z,G)
            for j in [-1,0,1]:
                put(x+j,12,z,D);put(x,12,z+j,D)
    else:
        for x in [-6,6]:
            for z in [-6,6]:
                post(x,z,1,8,L);put(x,6,z,H);put(x,7,z,G)
            for z in range(-4,5):
                put(x,1,z,'green_concrete' if abs(z)<4 else G)
                put(x,2,z,'lime_carpet')
                if z%2==0:put(x+(1 if x<0 else -1),1,z,'cherry_stairs[facing='+('west' if x<0 else 'east')+']')
        for x in range(-4,5):
            put(x,1,-5,P)
            put(x,2,-5,'red_carpet')
        for x in [-4,4]:put(x,2,-5,'lantern')
        post(0,0,8,12,'chain')
        for x,z in [(0,0),(1,0),(-1,0),(0,1),(0,-1)]:put(x,7,z,H)
        for j,row in enumerate(['111','001','010','010','010']):
            for i,ch in enumerate(row):
                if ch=='1':put(i-1,6-j,-9,H)
    def u(s):return struct.pack('>H',len(s.encode()))+s.encode()
    def tag(t,k,v):return bytes([t])+u(k)+v
    def num(k,v):return tag(3,k,struct.pack('>i',v))
    palette={'minecraft:air':0};buf=bytearray()
    for y in range(-1,14):
        for z in range(-r,r+1):
            for x in range(-r,r+1):
                m='minecraft:'+b.get((x,y,z),'air')
                buf.append(palette.setdefault(m,len(palette)))
    blocks=tag(10,'Palette',b''.join(num(k,v) for k,v in palette.items())+bytes(1))+tag(7,'Data',struct.pack('>i',len(buf))+buf)+tag(9,'BlockEntities',bytes([10,0,0,0,0]))+bytes(1)
    dims=b''.join(tag(2,k,struct.pack('>h',v)) for k,v in [('Width',2*r+1),('Length',2*r+1),('Height',15)])
    return gzip.compress(tag(10,'',tag(10,'Schematic',num('Version',3)+num('DataVersion',3700)+dims+tag(11,'Offset',struct.pack('>iiii',3,-r,-2,-r))+tag(10,'Blocks',blocks)+bytes(1))+bytes(1)),mtime=0)
APPLY=r'''<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#21071e"><link rel="canonical" href="https://mc.aidan.im/apply"><title>join the server • aidan.im</title>
<meta name="description" content="Apply to play survival with friends on mc.aidan.im. Java and Bedrock share one world.">
<meta name="referrer" content="no-referrer"><link rel="icon" href="/favicon.ico?v=clear-1">
<link rel="stylesheet" href="/apply.css"><script defer src="/notice.js"></script><script defer src="/apply.js?v=discord2"></script>
</head><body>
<header><a href="/" class="brand">aidan.im</a><a href="/">← server</a></header>
<main>
<section class="scene"><div class="copy"><p class="tag">✦ &nbsp; survival &nbsp; / &nbsp; java + bedrock</p><h1>join our<br>world<span>.</span></h1>
<button type="button" id="copy" aria-label="Copy server address">mc.aidan.im <span>⧉</span></button></div></section>
<section class="sheet">
<div id="receipt" hidden><h2 id="title">application sent.</h2><p id="result" role="status"></p><p id="whyResult"></p><div id="verify" hidden><code id="code" style="overflow-wrap:anywhere;color:#ff98e5"></code>
<p><button type="button" id="copyCode" class="submit">Copy code</button></p>
<a id="botLink" target="_blank" rel="noopener noreferrer">Open bot profile on Discord ↗</a>
<p>No DM? Open the bot profile, choose Message and paste the code. Keep it private. This page updates automatically.</p></div>
<p>Save this private link to check your status for 30 days.</p><button id="saveLink" class="submit">Copy status link</button><p><a href="/apply">Back to the application</a></p></div>
<div id="start"><h2>get whitelisted<span>.</span></h2>
<p>Give us <strong>1–2 hours</strong> to review your application. We'll send the decision to the contact you choose.</p>
<form id="join">
<fieldset><legend>Which edition do you play?</legend><div class="pair">
<label><input type="radio" name="edition" value="java" checked><span>Java</span></label>
<label><input type="radio" name="edition" value="bedrock"><span>Bedrock</span></label></div></fieldset>
<div class="pair identity"><label>First name or nickname<input required name="name" maxlength="40" autocomplete="given-name" placeholder="Aidan"></label>
<label><span id="userLabel">Java username</span><input required name="username" maxlength="16" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="Exact capitalization"></label></div>
<label>Why do you want to join?<textarea required rows="3" name="why" minlength="5" maxlength="600" placeholder="Tell us a little about what you'd like to do here."></textarea></label>
<fieldset><legend>Where should we send your decision?</legend>
<div class="pair"><label><input type="radio" name="via" value="email" checked><span>Email</span></label>
<label><input type="radio" name="via" value="discord"><span>Discord DM</span></label></div></fieldset>
<input name="contact" aria-label="Email address" type="email" required maxlength="180" autocomplete="email" placeholder="you@example.com">
<small id="consent" hidden>Enter your exact @username. By submitting, you ask the bot to DM you first. Join our Discord server and allow DMs, then reply with the code on the next page.</small>
<label class="trap" aria-hidden="true">Website<input name="website" tabindex="-1" autocomplete="off"></label>
<small>Only reviewers see your answers. Your contact stays out of the review channel and is used for this decision. Keep personal details out of your reason.</small>
<button id="send" class="submit" disabled>Submit application <span>→</span></button>
<div role="status" id="feedback">Checking availability…</div>
</form><a id="previous" hidden>Check your last application →</a></div>
</section></main></body></html>'''
def setup_discord():
    folder=Path.home()/'.aidan-review'
    target=folder/'reviewer.py'
    if not target.is_file():print('Discord skipped: reviewer.py missing');return
    code=target.read_text()
    hook='        await bot.start(cfg[\'discord\'])'
    if hook not in code or 'async def console_command(' not in code or 'async def on_message(' not in code:
        print('Discord skipped: existing reviewer differs. No credentials changed.');return
    if 'community.install(bot,cfg,console_command)' not in code:
        code=code.replace(hook,'        import community\n        community.install(bot,cfg,console_command)\n'+hook)
    compile(code,'reviewer.py','exec');compile(COMMUNITY,'community.py','exec')
    backup=folder/('backup-'+str(time.time_ns()))
    backup.mkdir(mode=0o700)
    mod=folder/'community.py'
    def atomic(p,data):
        with tempfile.NamedTemporaryFile(dir=folder,delete=False) as f:f.write(data)
        os.replace(f.name,p)
    for f in [target,mod]:
        if f.exists():shutil.copy2(f,backup/f.name)
    atomic(mod,COMMUNITY.encode());atomic(target,code.encode())
    restart=['systemctl','--user','restart','aidan-review']
    try:
        subprocess.run(restart,check=True);time.sleep(6)
        subprocess.run(['systemctl','--user','is-active','aidan-review'],check=True)
    except BaseException:
        for f in [target,mod]:
            if (backup/f.name).exists():atomic(f,(backup/f.name).read_bytes())
            else:f.unlink(missing_ok=True)
        subprocess.run(restart);raise
    print('Discord extension enabled. Backup:',backup)
def web(root):
    home=Path.home()/'.bloom-web'
    site=home/'site';site.mkdir(parents=True,exist_ok=True)
    for p,s in [(site/'apply.html',APPLY),(site/'index.html',WEB),(home/'Caddyfile',CADDY)]:
        if p.is_symlink():raise RuntimeError('Unexpected link')
        p.write_text(s);p.chmod(0o644)
    docker=['sudo','docker']
    mounts=['-v',str(home/'Caddyfile')+':/etc/caddy/Caddyfile:ro','-v',str(site)+':/site:ro','-v',str(root/'plugins/Bloom/public')+':/feed:ro','-v','bloom-tls:/data']
    image='caddy:2-alpine'
    subprocess.run(docker+['run','--rm']+mounts+[image,'caddy','validate','--config','/etc/caddy/Caddyfile'],check=True)
    existing=subprocess.run(docker+['inspect','--format','{{index .Config.Labels "im.aidan.bloom"}}','bloom-web'],capture_output=True,text=True)
    if existing.returncode==0:
        require(existing.stdout.strip()=='1','Container name conflict')
        subprocess.run(docker+['restart','bloom-web'],check=True)
    else:
        subprocess.run(docker+['run','-d','--name','bloom-web','--label','im.aidan.bloom=1','--restart','unless-stopped','-p','9443:443/tcp']+mounts+[image],check=True)
    print('Web listener: TCP 9443. Public HTTPS needs TCP 443 routed here. Keep mc.aidan.im DNS-only.')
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
    if '--web-only' in sys.argv:web(Path(roots[0]));return
    if '--bot-only' in sys.argv:setup_discord();return
    stopped()

    if subprocess.call(['/usr/bin/python3','-I','-c','import yaml'],stderr=subprocess.DEVNULL):
        subprocess.run(['sudo','apt-get','install','-y','python3-yaml'],check=True)
    with tempfile.TemporaryDirectory() as d:
        prepare(Path(d))
        stopped()
        subprocess.run(['sudo','/usr/bin/python3','-I',str(Path(__file__).resolve()),'--install',str(roots[0]),d],check=True)
    if '--game-only' in sys.argv:return
    for label,task in [('Discord',setup_discord),('Website',lambda:web(Path(roots[0])))]:
        try:task()
        except (Exception,SystemExit) as e:print(label,'setup incomplete:',e)
    print('Start Paper in Crafty. Check /version Bloom and /bloom.')
if __name__=='__main__':main()
