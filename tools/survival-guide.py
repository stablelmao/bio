#!/usr/bin/env python3
"""Private Paper 26.4.1 install. Run with Python 3.12 as the normal Ubuntu user."""
from pathlib import Path
import hashlib, os, sys, shutil, subprocess, tempfile, tarfile, re, zipfile, urllib.request, time, json
SOURCE="""package im.aidan;
import net.kyori.adventure.audience.Audience;
import org.bukkit.command.*;
import org.bukkit.event.*;
import org.bukkit.event.player.*;
import org.bukkit.plugin.java.JavaPlugin;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.event.ClickEvent;
import net.kyori.adventure.text.minimessage.MiniMessage;
import static net.kyori.adventure.text.Component.text;
public final class AidanGuide extends JavaPlugin implements Listener {
    private String invite;
    private final MiniMessage mm=MiniMessage.miniMessage();
    private Component pink(String s){return mm.deserialize("<gradient:#ff66be:#ffcbee:#ffffff>"+s+"</gradient>");}
    private Component server(){return pink("mc.aidan.im").clickEvent(ClickEvent.copyToClipboard("mc.aidan.im"));}
    private Component discord(){return pink("Discord ↗ ").append(text(invite,net.kyori.adventure.text.format.TextColor.color(0xffb7e6))).clickEvent(ClickEvent.openUrl(invite));}
    private Component button(String cmd){return pink(cmd).clickEvent(ClickEvent.suggestCommand(cmd+" "));}
    private void line(Audience s,String label,String... commands){
        Component row=text(label+"  ",net.kyori.adventure.text.format.TextColor.color(0xfff1fa));
        for(String cmd:commands)row=row.append(button(cmd)).append(text("  "));
        s.sendMessage(row);
    }
    private void show(Audience s){
        s.sendMessage(pink("<bold>✦ aidan.im   /   survival</bold>"));
        s.sendMessage(server().append(text("   ·   Bedrock 19132",net.kyori.adventure.text.format.TextColor.color(0xffdfef))));
        s.sendMessage(discord());
        line(s,"Explore","/menu","/rtp","/warps");
        line(s,"Homes","/sethome","/home","/homes","/delhome");
        line(s,"Teleport","/tpa","/tpaccept","/tpdeny");
        line(s,"Money","/bal","/baltop","/pay");
        line(s,"Market","/shop","/sell","/ah");
        s.sendMessage(pink("✦ Choose a command or type it in chat."));
    }
    public void onEnable(){
        saveDefaultConfig();
        invite=getConfig().getString("discord","");
        if(!invite.matches("https://(?:discord[.]gg/|discord[.]com/invite/)[A-Za-z0-9_-]+"))throw new IllegalArgumentException("Check Discord invite");
        getServer().getPluginManager().registerEvents(this,this);
    }
    @Override public boolean onCommand(CommandSender s,Command c,String label,String[] args){
        show(s);return true;
    }
    @EventHandler(priority=EventPriority.HIGH,ignoreCancelled=true)
    public void help(PlayerCommandPreprocessEvent e){
        if(e.getMessage().trim().equalsIgnoreCase("/help")){
            e.setCancelled(true);show(e.getPlayer());
        }
    }
    @EventHandler(priority=EventPriority.HIGHEST)
    public void join(PlayerJoinEvent e){
        var p=e.getPlayer();
        String name=p.getName();
        e.joinMessage(pink("✦ ").append(text(name,net.kyori.adventure.text.format.TextColor.color(0xffffff))).append(pink(" joined the world.")));
        getServer().getScheduler().runTaskLater(this,()->{
            if(!p.isOnline())return;
            ((Audience)p).sendMessage(pink("<bold>✦ Welcome to aidan.im, </bold>").append(text(name+"!",net.kyori.adventure.text.format.TextColor.color(0xffffff))));
            ((Audience)p).sendMessage(button("/help").append(text(" for commands   ·   ",net.kyori.adventure.text.format.TextColor.color(0xffeef9))).append(button("/menu")).append(text(" to explore",net.kyori.adventure.text.format.TextColor.color(0xffeef9))));
            ((Audience)p).sendMessage(server().append(text("   ·   ",net.kyori.adventure.text.format.TextColor.color(0xffeef9))).append(discord()));
        },20L);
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
    require(re.fullmatch('[A-Za-z0-9_-]{2,64}',sys.argv[1]),'Invalid Discord invite code')
    (tmp/'invite').write_text(sys.argv[1])
    build=tmp/'compile'
    build.mkdir()
    grab('https://repo.papermc.io/repository/maven-public/io/papermc/paper/paper-api/26.4.1.build.81-alpha/paper-api-26.4.1.build.81-alpha.jar',build/'paper.jar','9bbf1432be798c635eca17b52490748692eec05f345acd43471e5a565a193354')
    for lib,sha in [('api','7e52fe7190be3e87b3b3f71712cfa12315fcd27109f302a7b440c12f01fae827'),('key','0184d173200e2eef8fbc791f622d1d58fd459f8930c616b5a4fe79e83eda6c55'),('text-minimessage','e1871aba1511dbe49cff211c10f85682886014161e5d629318aa69583c31a2c0')]:
        grab(f'https://repo.maven.apache.org/maven2/net/kyori/adventure-{lib}/5.2.0/adventure-{lib}-5.2.0.jar',build/(lib+'.jar'),sha)
    (build/'AidanGuide.java').write_text(SOURCE)
    subprocess.run(['sudo','docker','run','--rm','--network=none','--user',f'{os.getuid()}:{os.getgid()}','-v',str(build)+':/build','-w','/build','--entrypoint','javac',MAVEN,'-proc:none','-cp','paper.jar:api.jar:key.jar:text-minimessage.jar','-d','.','AidanGuide.java'],check=True)
    with zipfile.ZipFile(tmp/'aidanguide.jar','w') as z:
        z.writestr('plugin.yml',"name: AidanGuide\nversion: '1.0'\nmain: im.aidan.AidanGuide\napi-version: '1.21'\nsoftdepend: [Essentials, EssentialsSpawn]\ncommands:\n  aidanhelp:\n    description: Survival guide\n")
        z.writestr('config.yml',"discord: 'https://discord.gg/"+sys.argv[1]+"'\n")
        name='im/aidan/AidanGuide.class'
        z.write(build/name,name)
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
    import yaml
    plugins=root/'plugins'
    require(plugins.is_dir() and (root/'server.properties').is_file(),'Wrong server folder.')
    require(re.search(r'\b(?:Paper version |Minecraft server version )26\.4\.1\b',(root/'logs/latest.log').read_text(errors='replace'),re.I),'Could not verify Paper 26.4.1 from latest.log. No changes made.')
    jars={plugin_name(p):p for p in tmp.glob('*.jar')}
    require(set(jars)=={'aidanguide'},'Unexpected staged jars')
    old={}
    for p in plugins.glob('*.jar'):old.setdefault(plugin_name(p),[]).append(p)
    for key in ('essentials','luckperms','grimac'):
        require(len(old.get(key,[]))==1,'Expected one installed '+key+' plugin.')
    targets=set(jars)
    for p in (plugins/'update').glob('*.jar'):
        require(plugin_name(p) not in targets,'Pending plugin update detected: '+str(p))
    owner=(root/'logs/latest.log').stat()
    if owner.st_uid==0:owner=(root/'server.properties').stat()
    def read(p):
        if not p.exists():return {}
        d=yaml.safe_load(p.read_text()) or {}
        require(isinstance(d,dict),'Unexpected config '+str(p))
        return d
    ess=plugins/'Essentials/config.yml'
    raw=ess.read_text()
    raw,n=re.subn(r'(?m)^starting-balance:[^\n]*','starting-balance: 500',raw)
    require(n==1,'Expected an existing starting-balance setting.')
    raw=re.sub(r'(?m)^  announce-format:.*$',"  announce-format: ''",raw)
    raw=re.sub(r'(?m)^custom-join-message:.*$',"custom-join-message: 'none'",raw)
    raw=re.sub(r'(?m)^custom-new-username-message:.*$',"custom-new-username-message: 'none'",raw)
    block=re.search(r'(?m)^disabled-commands:[^\n]*(?:\n[ \t]+[^\n]*)*',raw)
    if block:
        updated=re.sub(r'(?mi)^[ \t]+-[ \t]+(?:bal|balance|baltop|balancetop)[ \t]*(?:#.*)?$', '',block[0])
        if updated!=block[0]:raw=raw[:block.start()]+updated+raw[block.end():]
    require(yaml.safe_load(raw)['starting-balance']==500,'Check Essentials config')
    code=(tmp/'invite').read_text()
    require(re.fullmatch('[A-Za-z0-9_-]{2,64}',code),'Invalid invite')
    cfg=plugins/'AidanGuide/config.yml'
    files={ess:raw.encode(),cfg:("discord: 'https://discord.gg/"+code+"'\n").encode()}
    to_move=[p for k in targets for p in old.get(k,[])]
    for k in jars:
        path=plugins/(k+'.jar')
        require(not path.exists() or path in to_move,'Filename collision: '+str(path))
    for p in [*files,*to_move,plugins/'AidanGuide']:
        require(p.resolve()==p and p.is_relative_to(root),'Unexpected symlink: '+str(p))
    backup.mkdir(mode=0o700,parents=True)
    print('Backup:',backup,flush=True)
    with tarfile.open(backup/'before.tar','w') as archive:
        for p in [*to_move,plugins/'LuckPerms',plugins/'Essentials',plugins/'AidanGuide']:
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
    print('Start Minecraft in Crafty. New accounts will start with $500.')
def main():
    if os.geteuid()==0:
        require(len(sys.argv)==4 and sys.argv[1]=='--install','Run as your normal user.')
        root=Path(sys.argv[2]).resolve()
        tmp=Path(sys.argv[3]).resolve()
        install(root,tmp,root.parents[1]/'plugin-backups'/time.strftime('%Y%m%d-%H%M%S'))
        return
    require(sys.version_info>=(3,12),'Use Ubuntu 24.04 Python 3.12.')
    require(len(sys.argv)==2,'Pass the Discord invite code as argument.')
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


