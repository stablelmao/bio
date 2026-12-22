#!/usr/bin/env python3
"""Private Paper 26.4.1 install. Run with Python 3.12 as the normal Ubuntu user."""
from pathlib import Path
import hashlib, os, sys, shutil, subprocess, tempfile, tarfile, re, zipfile, urllib.request, time, json
PINS="""worldguard https://cdn.modrinth.com/data/DKY9btbd/versions/dsmlZDF4/worldguard-bukkit-7.0.22.jar 63cd44720f57312dc23bdeddab8996c4a9453f977ed7fece546fedb916e42291
auction-house-plugin https://cdn.modrinth.com/data/scEbl04C/versions/xro14Xhm/AuctionHouse-1.5.8.jar a9c89ba692e2d3be0f4b2982aded1b38ad32647e5ecdde8d899efb94c4887599
worldedit https://cdn.modrinth.com/data/1u6JkXh5/versions/zKJ4fmA9/worldedit-bukkit-7.4.7-beta-01.jar 2c93b35abf43251dc82f07cdf22fc1c9496498228359a31267b797970ad0883e"""
SOURCE="""package im.aidan;
import java.nio.file.*;
import java.util.*;
import org.bukkit.plugin.java.JavaPlugin;
import net.luckperms.api.LuckPermsProvider;
import net.luckperms.api.node.types.PermissionNode;
public final class SurvivalAccess extends JavaPlugin {
    private static final String GRANTS = "essentials.home essentials.sethome essentials.delhome essentials.warp essentials.warp.list essentials.tpa essentials.tpahere essentials.tpaccept essentials.tpdeny essentials.tpacancel essentials.balance essentials.pay betterrtp.use economyshopgui.shop economyshopgui.shop.all economyshopgui.sellgui economyshopgui.sellgui.all auctionhouse.ah";
    public void onEnable() {
        Path dir=getDataFolder().toPath();
        Path done=dir.resolve("applied-v1.txt");
        if(Files.exists(done)) return;
        var groups=LuckPermsProvider.get().getGroupManager();
        groups.loadGroup("default").thenCompose(opt -> {
            var group=opt.orElseThrow();
            var grants=Arrays.stream(GRANTS.split(" ")).map(p -> PermissionNode.builder(p).build()).toList();
            try {
                Files.createDirectories(dir);
                var before=new ArrayList<String>();
                for(var node: grants) {
                    var old=group.getNodes().stream().filter(n->n.getKey().equals(node.getKey()) && n.getContexts().isEmpty() && !n.hasExpiry()).findFirst();
                    before.add(node.getKey()+" "+old.map(n->Boolean.toString(n.getValue())).orElse("unset"));
                }
                Path snapshot=dir.resolve("before-v1.txt");
                if(!Files.exists(snapshot)) Files.write(snapshot,before,StandardOpenOption.CREATE_NEW);
            } catch(Exception ex){throw new IllegalStateException(ex);}
            for(var node:grants) {
                group.data().remove(PermissionNode.builder(node.getKey()).value(false).build());
                group.data().add(node);
            }
            return groups.saveGroup(group);
        }).thenRun(()->{
            try { Files.writeString(done,GRANTS); } catch(Exception ex){throw new IllegalStateException(ex);}
            getLogger().info("Player permissions saved for default");
        }).exceptionally(ex->{getLogger().severe("Could not apply player permissions: "+ex);return null;});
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
    for line in PINS.splitlines():
        key,url,digest=line.split()
        grab(url,tmp/(key+'.jar'),digest)
    build=tmp/'compile'
    build.mkdir()
    grab('https://repo.papermc.io/repository/maven-public/io/papermc/paper/paper-api/26.4.1.build.81-alpha/paper-api-26.4.1.build.81-alpha.jar',build/'paper.jar','9bbf1432be798c635eca17b52490748692eec05f345acd43471e5a565a193354')
    grab('https://repo.maven.apache.org/maven2/net/luckperms/api/5.4/api-5.4.jar',build/'lp.jar','086e3971ea63c0b5ad567881b2dfd955acbbffa24fe85ceac8abf54b114ce986')
    grab('https://repo.maven.apache.org/maven2/net/kyori/adventure-key/4.25.0/adventure-key-4.25.0.jar',build/'key.jar','cec8f0abf642df0e627bf5a9fff6f17cbb620ea6fe05f2162b96cad1564d8857')
    (build/'SurvivalAccess.java').write_text(SOURCE)
    subprocess.run(['sudo','docker','run','--rm','--network=none','--user',f'{os.getuid()}:{os.getgid()}','-v',str(build)+':/build','-w','/build','--entrypoint','javac',MAVEN,'-proc:none','-cp','paper.jar:lp.jar:key.jar','-d','.','SurvivalAccess.java'],check=True)
    with zipfile.ZipFile(tmp/'access.jar','w') as z:
        z.writestr('plugin.yml',"name: SurvivalAccess\nversion: '1.0'\nmain: im.aidan.SurvivalAccess\napi-version: '1.21'\ndepend: [LuckPerms]\n")
        name='im/aidan/SurvivalAccess.class'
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
    require(set(jars)==set('worldguard worldedit auctionhouse survivalaccess'.split()),'Unexpected jar names: '+str(list(jars)))
    old={}
    for p in plugins.glob('*.jar'):old.setdefault(plugin_name(p),[]).append(p)
    for key in ('essentials','luckperms','economyshopgui','deluxemenus','vault'):
        require(len(old.get(key,[]))==1,'Expected exactly one installed '+key+' plugin.')
    targets=set(jars)
    require('fastasyncworldedit' not in old,'Existing FAWE detected, stopping.')
    for p in (plugins/'update').glob('*.jar'):
        require(plugin_name(p) not in targets,'Pending plugin update detected: '+str(p))
    owner=(root/'logs/latest.log').stat()
    if owner.st_uid==0:owner=(root/'server.properties').stat()
    def read(p):
        if not p.exists():return {}
        d=yaml.safe_load(p.read_text()) or {}
        require(isinstance(d,dict),'Unexpected config '+str(p))
        return d
    dm=plugins/'DeluxeMenus'
    main=dm/'gui_menus/aidanmain.yml'
    menu=read(main)
    items=menu.get('items',{})
    require(menu.get('size')==27 and isinstance(items,dict),'Expected the existing aidanmain menu.')
    for key,it in list(items.items()):
        if it.get('slot') in (15,16) or key in ('auction','shopgui','sellgui'):del items[key]
    def button(mat,title,desc,cmd,slot):
        return {'material':mat,'slot':slot,'display_name':'&d&l'+title,'lore':['&7'+desc,'','&fClick to open &d»'],'click_commands':['[close]','[player] '+cmd]}
    require(all(i.get('slot')!=12 and 12 not in i.get('slots',[]) for i in items.values()),'Main menu slot 12 is already in use.')
    items['auction']=button('GOLDEN_HORSE_ARMOR','Auction House','Browse player listings or list an item','ah',12)
    items['shopgui']=button('EMERALD','Shop','Browse categories and buy items','aidanbuy',15)
    items['sellgui']=button('CHEST','Sell','Place items in the selling window','aidansell',16)
    homes=dm/'gui_menus/aidanhomes.yml'
    warps=dm/'gui_menus/aidanwarps.yml'
    commands=root/'commands.yml'
    cmds=read(commands)
    aliases=cmds.get('aliases') or {}
    cmds['aliases']=aliases
    aliases.update(menu=['aidanmain'],homes=['aidanhomes'],warps=['aidanwarps'],shop=['aidanbuy'],sell=['aidansell'])
    files={p:yaml.safe_dump(d,allow_unicode=True,sort_keys=False,width=200).encode() for p,d in [(main,menu),(commands,cmds)]}
    for p in (homes,warps):
        if p.exists():
            files[p]=p.read_bytes().replace(b'[player] essentials:',b'[player] ')
    shop=plugins/'EconomyShopGUI/config.yml'
    raw=shop.read_text()
    # Edit only the relevant command sections. Preserve prices, comments and item names.
    for setting,needed in [('shop-commands',['shop','aidanbuy']),('sellgui-commands',['sellgui','aidansell'])]:
        existing=read(shop).get(setting) or []
        require(isinstance(existing,list),'Unexpected command list')
        value=json.dumps(list(dict.fromkeys(existing+needed)))
        raw,n=re.subn(r'(?m)^'+setting+r':[^\n]*(?:\n[ \t]*-[ \t]+[^\n]*)*',lambda m:setting+': '+value,raw)
        require(n==1,'Missing '+setting)
    raw=re.sub(r'(?m)^override-sell-command:.*$','override-sell-command: false',raw)
    raw=re.sub(r'(?m)^(  (?:shop|sellgui):[ \t]*)false\b',r'\g<1>true',raw)
    cfg=yaml.safe_load(raw)
    require(all(cfg['commands'].get(k) is True for k in ['shop','sellgui']),'Could not enable shop screens.')
    files[shop]=raw.encode()
    ess=plugins/'Essentials/config.yml'
    if ess.exists():
        raw=ess.read_text()
        block=re.search(r'(?m)^disabled-commands:[^\n]*(?:\n[ \t]+[^\n]*)*',raw)
        if block:
            updated=re.sub(r'(?mi)^[ \t]+-[ \t]+(?:sethome|home|delhome|tpa|tpaccept|tpdeny|tpacancel|tpahere|warp|balance|pay)[ \t]*(?:#.*)?\n?', '',block[0])
            if updated!=block[0]:
                if not re.search(r'(?m)^\s*-\s',updated):updated='disabled-commands: []'
                files[ess]=(raw[:block.start()]+updated+raw[block.end():]).encode()
    for p,data in files.items():require(isinstance(yaml.safe_load(data),dict),'Invalid YAML: '+str(p))
    to_move=[p for k in targets for p in old.get(k,[])]
    for k in jars:
        path=plugins/(k+'.jar')
        require(not path.exists() or path in to_move,'Filename collision: '+str(path))
    for p in [*files,*to_move,plugins/'SurvivalAccess']:
        require(p.resolve()==p and p.is_relative_to(root),'Unexpected symlink: '+str(p))
    backup.mkdir(mode=0o700,parents=True)
    print('Backup:',backup,flush=True)
    with tarfile.open(backup/'before.tar','w') as archive:
        for p in [root/'commands.yml',*to_move,dm,plugins/'LuckPerms',plugins/'WorldGuard',plugins/'WorldEdit',plugins/'AuctionHouse',plugins/'SurvivalAccess',shop,ess]:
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
    if (plugins/'SurvivalAccess/applied-v1.txt').exists():
        print('LuckPerms defaults already applied. Existing permissions kept.')
    else:
        print('Start Minecraft in Crafty and check for: Player permissions saved for default.')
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

