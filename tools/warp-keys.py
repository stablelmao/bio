#!/usr/bin/env python3
"""Private Paper 26.4.1 install. Run with Python 3.12 as the normal Ubuntu user."""
from pathlib import Path
import hashlib, os, sys, shutil, subprocess, tempfile, tarfile, re, zipfile, urllib.request, time, json
SOURCE="""package im.aidan;
import java.util.*;
import org.bukkit.command.*;
import org.bukkit.entity.Player;
import org.bukkit.plugin.java.JavaPlugin;
import com.earth2me.essentials.Essentials;

public final class WarpKeys extends JavaPlugin {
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
        getServer().getScheduler().runTaskTimer(this,this::refresh,20L,60L);
    }
    private void remove(Shortcut s){
        for(String label:List.of(s.getName(),"warpkeys:"+s.getName())){
            if(commands.getCommand(label)==s)commands.getKnownCommands().remove(label);
        }
        s.unregister(commands);
    }
    public void onDisable(){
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
    (build/'WarpKeys.java').write_text(SOURCE)
    subprocess.run(['sudo','docker','run','--rm','--network=none','--user',f'{os.getuid()}:{os.getgid()}','-v',str(build)+':/build','-w','/build','--entrypoint','javac',MAVEN,'-proc:none','-cp','ess.jar:paper.jar:api.jar:key.jar:text-minimessage.jar','-d','.','WarpKeys.java'],check=True)
    with zipfile.ZipFile(tmp/'warpkeys.jar','w') as z:
        z.writestr('plugin.yml',"name: WarpKeys\nversion: '1.0'\nmain: im.aidan.WarpKeys\napi-version: '26.4.1'\ndepend: [Essentials]\n")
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
    for key in ('essentials',):
        require(len(old.get(key,[]))==1,'Expected one installed '+key+' plugin.')
    targets=set(jars)
    for p in (plugins/'update').glob('*.jar'):
        require(plugin_name(p) not in targets,'Pending plugin update detected: '+str(p))
    owner=(root/'logs/latest.log').stat()
    if owner.st_uid==0:owner=(root/'server.properties').stat()
    files={}
    to_move=[p for k in targets for p in old.get(k,[])]
    for k in jars:
        path=plugins/(k+'.jar')
        require(not path.exists() or path in to_move,'Filename collision: '+str(path))
    for p in [*files,*to_move,plugins/'WarpKeys']:
        require(p.resolve()==p and p.is_relative_to(root),'Unexpected symlink: '+str(p))
    backup.mkdir(mode=0o700,parents=True)
    print('Backup:',backup,flush=True)
    with tarfile.open(backup/'before.tar','w') as archive:
        for p in [*to_move,plugins/'WarpKeys']:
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
    with tempfile.TemporaryDirectory() as d:
        prepare(Path(d))
        stopped()
        subprocess.run(['sudo','/usr/bin/python3','-I',str(Path(__file__).resolve()),'--install',str(roots[0]),d],check=True)
if __name__=='__main__':main()



