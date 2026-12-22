#!/usr/bin/env python3
"""Private Paper 26.4.1 install. Run with Python 3.12 as the normal Ubuntu user."""
from pathlib import Path
import hashlib, os, sys, shutil, subprocess, tempfile, tarfile, re, zipfile, urllib.request, time
PINS="""grimac https://cdn.modrinth.com/data/LJNGWSvH/versions/Fmf3w1G6/grimac-bukkit-2.3.75-6cedb68.jar bc821cbc5f93c1a7cabb1eb01e5aa16363c98eca88db917f765b8883cb989559
deluxemenus https://cdn.modrinth.com/data/kKZkPgJ7/versions/PNKQ6RMs/DeluxeMenus-1.14.1-Release.jar ec10a1317152aa57d76eec8cb3e1e7dc7f52e45c7a5d742c0baa1e394496ec20
placeholderapi https://cdn.modrinth.com/data/lKEzGugV/versions/pIvQcXW8/PlaceholderAPI-2.12.3.jar fde03259f5af6938f3c33eeb4d814000a1adabf1d2304ce14970be81f609a437
khsXZqla https://cdn.modrinth.com/data/khsXZqla/versions/hgq1ZuDM/EconomyShopGUI-7.4.0.jar 122507128283364ce45e1ba7e67c2e495bee20584d84f193d7057db80235866d
vaultunlocked https://cdn.modrinth.com/data/ayRaM8J7/versions/PekMzpZA/VaultUnlocked-2.21.1.jar df0c0199554bdc93d76aa957ae037f62c0f57584db205f81f0050b6f7b15961d
rtp https://github.com/RonanPlugins/BetterRTP/releases/download/v3.7.5/BetterRTP-3.7.5.jar d7b49b26b52a52d13139b49a87323d670177f8658274d57c2712d8e24d5793ab"""
REV='7e62916795441b335ff6f6811cf7c358bb443e9a'
MAVEN='maven:3.9-eclipse-temurin-25@sha256:93b8a14ea2f412782e4e842651273b4d903e35cc496284f178fbbe2d67d00976'
def require(condition,msg):
    if not condition:raise SystemExit(msg)
def grab(url,path,sha):
    print('Downloading',path.name,flush=True)
    with urllib.request.urlopen(url,timeout=90) as src,path.open('wb') as dst:shutil.copyfileobj(src,dst)
    require(hashlib.sha256(path.read_bytes()).hexdigest()==sha,'Unexpected hash for '+path.name)
def replace(path,old,new):
    s=path.read_text()
    require(s.count(old)==1,'Source changed: '+str(path))
    path.write_text(s.replace(old,new))
def prepare(tmp):
    for line in PINS.splitlines():
        key,url,digest=line.split()
        grab(url,tmp/(key+'.jar'),digest)
    grab('https://codeload.github.com/PlayPro/CoreProtect/tar.gz/'+REV,tmp/'source.tgz','d88b5c481d8cf7e639e97b4d87018d6566fcda659a347e58629bb4fbdfa5dc47')
    with tarfile.open(tmp/'source.tgz') as t:t.extractall(tmp,filter='data')
    src=tmp/('CoreProtect-'+REV)
    replace(src/'pom.xml','26.4.build.57-alpha','26.4.1.build.81-alpha')
    replace(src/'src/main/java/net/coreprotect/config/ConfigHandler.java','LATEST_VERSION = "26.4"','LATEST_VERSION = "26.4.1"')
    print('Building private CoreProtect community port for 26.4.1. This can take several minutes.',flush=True)
    subprocess.run(['sudo','docker','run','--rm','--user',f'{os.getuid()}:{os.getgid()}','--entrypoint','mvn','-v',str(src)+':/build','-w','/build','-e','MAVEN_CONFIG=/tmp/m2','-e','MAVEN_OPTS=-Xmx1200m -Duser.home=/tmp',MAVEN,'-B','-ntp','-Dmaven.repo.local=/tmp/m2/repository','-Dproject.branch=local-26.4.1','-DskipTests','package'],check=True)
    shutil.copyfile(src/'target/CoreProtect-25.0.jar',tmp/'coreprotect.jar')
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
def menus(plugins):
    def tile(mat,title,desc,action,slot):
        return {'material':mat,'slot':slot,'display_name':'&d&l'+title,'lore':['&7'+desc,'','&fClick to select &d»'],'click_commands':[action] if action.startswith('[openguimenu]') else ['[close]','[player] '+action]}
    def menu(title,cmd,tiles,size=27):
        items={str(i):tile(*t) for i,t in enumerate(tiles)}
        used={t[-1] for t in tiles}
        items['trim']={'material':'MAGENTA_STAINED_GLASS_PANE','display_name':' ','slots':[i for i in range(size) if (i<9 or i>=size-9) and i not in used]}
        return {'menu_title':'&5&laidan.im &8/ &d'+title,'open_command':cmd,'register_command':True,'size':size,'items':items}
    back=('ARROW','Back','Return to the main menu','[openguimenu] aidanmain',22)
    main=menu('survival','aidanmain',[
      ('COMPASS','Warps','Visit a server destination','[openguimenu] aidanwarps',10),
      ('PINK_BED','Homes','Set or visit a home','[openguimenu] aidanhomes',11),
      ('ENDER_PEARL','Explore','Teleport somewhere random','rtp',13),
      ('EMERALD','Shop','Browse the server shop','shop',15),
      ('CHEST','Sell','Choose what to sell','sellgui',16)])
    homes=menu('homes','aidanhomes',[
      ('RED_BED','Go home','Travel to your default home','essentials:home home',10),
      ('OAK_SIGN','My homes','View homes or visit your only home','essentials:home',13),
      ('PINK_BED','Set home','Set or replace your default home here','essentials:sethome home',16),back])
    warps=[('GRASS_BLOCK','Random teleport','Find a new place to build','rtp',10),
           ('MAP','All warps','Show the current Essentials warp list','essentials:warp',13)]
    if any(plugin_name(p)=='essentialsspawn' for p in plugins.glob('*.jar')):warps.append(('BEACON','Spawn','Return to spawn','spawn',16))
    for i,p in enumerate(sorted((plugins/'Essentials/warps').glob('*.yml'))):
        if len(warps)>=29:break
        if re.fullmatch(r'[\w-]{1,40}',p.stem):warps.append(('ENDER_EYE',p.stem,'Travel to this warp','essentials:warp '+p.stem,18+len(warps)-sum(w[-1]<18 for w in warps)))
    size=27 if len(warps)<=3 else 54
    warps.append((*back[:-1],size-5))
    return {'aidanmain':main,'aidanhomes':homes,'aidanwarps':menu('warps','aidanwarps',warps,size)}

def install(root,tmp,backup):
    import yaml
    plugins=root/'plugins'
    require(plugins.is_dir() and (root/'server.properties').is_file(),'Wrong server folder.')
    require(re.search(r'\b(?:Paper version |Minecraft server version )26\.4\.1\b',(root/'logs/latest.log').read_text(errors='replace'),re.I),'Could not verify Paper 26.4.1 from latest.log. No changes made.')
    jars={plugin_name(p):p for p in tmp.glob('*.jar')}
    require(set(jars)==set('grimac coreprotect deluxemenus placeholderapi betterrtp economyshopgui vault'.split()),'Unexpected jar names: '+str(list(jars)))
    old={}
    for p in plugins.glob('*.jar'):old.setdefault(plugin_name(p),[]).append(p)
    for key,paths in old.items():
        if key in ('vault','placeholderapi','essentials'):require(len(paths)==1,'Duplicate dependency: '+key)
    require('essentials' in old,'Expected EssentialsX already installed.')
    require(not any(x in old for x in ('economyshopguipremium','economyshopgui-premium')),'Existing premium shop detected. Stopping.')
    for dep in ['vault','placeholderapi']:
        if dep in old:del jars[dep]
    targets=set(jars)|{'griefprevention'}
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
    cfg=read(dm/'config.yml')
    cfg.setdefault('debug','LOW')
    entries=cfg.setdefault('gui_menus',{}) or {}
    cfg['gui_menus']=entries
    cmds=read(root/'commands.yml')
    aliases=cmds.setdefault('aliases',{}) or {}
    cmds['aliases']=aliases
    aliases.update(menu=['aidanmain'],warps=['aidanwarps'],homes=['aidanhomes'],sell=['sellgui'])
    changes={root/'commands.yml':cmds,dm/'config.yml':cfg}
    for name,doc in menus(plugins).items():
        entries[name]={'file':name+'.yml'}
        changes[dm/'gui_menus'/(name+'.yml')]=doc
    files={p:yaml.safe_dump(d,allow_unicode=True,sort_keys=False,width=200).encode() for p,d in changes.items()}
    shop=plugins/'EconomyShopGUI/config.yml'
    raw=shop.read_bytes() if shop.exists() else zipfile.ZipFile(jars['economyshopgui']).read('config.yml')
    files[shop]=re.sub(rb'(?m)^override-sell-command:[ \t]*true',b'override-sell-command: false',raw)
    for p,data in files.items():require(isinstance(yaml.safe_load(data),dict),'Invalid YAML: '+str(p))
    to_move=[p for k in targets for p in old.get(k,[])]
    for k in jars:
        path=plugins/(k+'.jar')
        require(not path.exists() or path in to_move,'Filename collision: '+str(path))
    for p in [*files,*to_move,plugins/'CoreProtect',plugins/'GriefPreventionData']:
        require(p.resolve()==p and p.is_relative_to(root),'Unexpected symlink: '+str(p))
    backup.mkdir(mode=0o700,parents=True)
    print('Backup:',backup,flush=True)
    with tarfile.open(backup/'before.tar','w') as archive:
        for p in [root/'commands.yml',plugins]:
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
            os.fchmod(f.fileno(),0o644)
            os.fchown(f.fileno(),owner.st_uid,owner.st_gid)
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
    print('Start Minecraft in Crafty. Check plugins and co status in the console.')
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

