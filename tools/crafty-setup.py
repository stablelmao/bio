#!/usr/bin/env python3
"""Configure a single local Crafty Paper instance and an optional Cloudflare A-record timer."""
import getpass, ipaddress, json, os, pathlib, pwd, re, shutil, subprocess, sys, tempfile
from urllib.request import Request, urlopen
from urllib.parse import urlencode
P = pathlib.Path
run = subprocess.check_call
token_file = P('/etc/mc-address.token')
if sys.argv[1:]==['--sync']:
    zone=P('/etc/mc-address.zone').read_text().strip()
else:
    zone=input('Website domain (without mc.): ').strip().lower()
if not re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)+',zone):
    sys.exit('Expected a DNS zone name.')
host='mc.'+zone

def api(endpoint, token, data=None):
    headers = {'Authorization':'Bearer '+token, 'Content-Type':'application/json'}
    req = Request('https://api.cloudflare.com/client/v4/'+endpoint, headers=headers,
                  method='PATCH' if data else 'GET', data=json.dumps(data).encode() if data else None)
    with urlopen(req,timeout=20) as r:
        result = json.load(r)
    if not result['success']:
        sys.exit('Cloudflare rejected the request.')
    return result['result']

def sync(token, first=False):
    zones = api('zones?'+urlencode({'name':zone}),token)
    if len(zones)!=1 or zones[0]['status']!='active':
        sys.exit('No unique active zone. Check Zone Read permission.')
    base = 'zones/'+zones[0]['id']+'/dns_records'
    records = api(base+'?'+urlencode({'name':host,'type':'A'}),token)
    if len(records)!=1 or records[0]['proxied'] or records[0]['name']!=host:
        sys.exit('Expected a single DNS-only A record. No change.')
    record = records[0]
    with urlopen('https://api.ipify.org',timeout=15) as r:
        addr = ipaddress.IPv4Address(r.read(64).decode().strip())
    if not addr.is_global:
        sys.exit('No public IPv4 address.')
    if str(addr) != record['content']:
        check = subprocess.check_output(['curl','-4fsS','--max-time','15','https://www.cloudflare.com/cdn-cgi/trace'],text=True)
        if 'ip='+str(addr) not in check.splitlines():
            sys.exit('IPv4 checks disagree. Leaving DNS alone.')
        if first and input('Current DNS differs. Update only '+host+' to '+str(addr)+'? [y/N] ').strip().lower()!='y':
            sys.exit('No DNS changes or timer installed.')
        saved = api(base+'/'+record['id'],token,{'content':str(addr)})
        if saved['content']!=str(addr):
            sys.exit('DNS update failed.')
        print('Updated',host)
    else:
        print('DNS matches',host)

def atomic(path,data,mode=0o600,owner=None):
    fd,tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data)
            if owner:
                os.fchown(f.fileno(),owner.st_uid,owner.st_gid)
            os.fchmod(f.fileno(),mode)
        os.replace(tmp,path)
    finally:
        P(tmp).unlink(missing_ok=True)

def setup_dns():
    token=getpass.getpass('Cloudflare token (hidden, Enter to skip DDNS): ').strip()
    if not token:
        print('DDNS skipped. Run again with --dns to configure.')
        return
    sync(token,True)
    atomic(token_file,token.encode())
    atomic(P('/etc/mc-address.zone'),zone.encode(),0o644)
    atomic(P('/usr/local/sbin/mc-address.py'),P(__file__).read_bytes(),0o755)
    units=P('/etc/systemd/system')
    atomic(units/'mc-address.service',b"""[Unit]
Description=Refresh Minecraft IPv4 record
After=network-online.target
Wants=network-online.target
[Service]
Type=oneshot
DynamicUser=yes
LoadCredential=token:/etc/mc-address.token
ExecStart=/usr/bin/python3 -I /usr/local/sbin/mc-address.py --sync
ProtectSystem=strict
ProtectHome=yes
NoNewPrivileges=yes
PrivateTmp=yes
""",0o644)
    atomic(units/'mc-address.timer',b"""[Unit]
Description=Check Minecraft address every five minutes
[Timer]
OnBootSec=90
OnUnitActiveSec=5min
AccuracySec=10s
[Install]
WantedBy=timers.target
""",0o644)
    run(['systemctl','daemon-reload'])
    run(['systemctl','start','mc-address.service'])
    run(['systemctl','enable','--now','mc-address.timer'])
    run(['systemctl','is-active','mc-address.timer'])

def setup_game():
    home=P(pwd.getpwnam(os.environ['SUDO_USER']).pw_dir)
    base=home/'crafty'
    paths=list((base/'servers').glob('*/server.properties'))
    if len(paths)!=1:
        sys.exit('Expected exactly one server.properties file. No changes made.')
    p=paths[0]
    root=p.parent
    icon=root/'server-icon.png'
    if any(x.is_symlink() for x in [base,base/'servers',root,p,icon]):
        sys.exit('Unexpected symlink. Check server directory.')
    try:
        procs=subprocess.check_output(['docker','top','crafty','-eo','pid,comm'],text=True)
    except subprocess.CalledProcessError:
        sys.exit('Could not check Crafty processes. Keep Docker and Crafty running and stop only Minecraft.')
    rows=[line.split(None,1) for line in procs.splitlines() if line.strip()]
    if len(rows)<2 or rows[0][0]!='PID' or any(len(row)!=2 or not row[0].isdigit() for row in rows[1:]):
        sys.exit('Unexpected Docker process list. No changes made.')
    if any(command.lower().startswith('java') for pid,command in rows[1:]):
        sys.exit('Stop Minecraft in Crafty first. Leave Crafty running.')
    with urlopen('https://'+zone+'/server-icon.png',timeout=20) as r:
        png=r.read(200000)
    if png[:8]!=b'\x89PNG\r\n\x1a\n' or png[16:24]!=b'\x00\x00\x00@\x00\x00\x00@':
        sys.exit('Expected a 64x64 PNG. No changes made.')
    orig=p.read_bytes()
    text=orig.decode('latin1')
    settings={'motd':r'\u00a7d\u00a7l'+zone+r' \u00a7f\u2726 \u00a77Survival\n\u00a7fJava \u00a7d+ \u00a7fBedrock  \u00a78|  \u00a7dProximity voice',
              'view-distance':'8','simulation-distance':'6'}
    for k,v in settings.items():
        pat=r'(?m)^'+re.escape(k)+r'=.*$'
        if len(re.findall(pat,text))!=1:
            sys.exit('Missing or duplicate '+k+'. Stopping.')
        if k!='motd':
            old=int(re.search(pat,text).group().split('=')[1])
            v=str(min(old,int(v)))
        text=re.sub(pat,lambda m:k+'='+v,text)
    backup=P(tempfile.mkdtemp(prefix='mc-config-',dir='/var/backups'))
    shutil.copy2(p,backup/p.name)
    if icon.exists():
        shutil.copy2(icon,backup/icon.name)
    print('Previous settings saved in',backup)
    st=p.stat()
    atomic(icon,png,0o644,st)
    atomic(p,text.encode('latin1'),st.st_mode & 0o777,st)
    run(['systemctl','enable','docker'])
    run(['docker','update','--restart=unless-stopped','crafty'])
    print('Icon, MOTD, distance limits and Docker startup configured. Set Server Auto Start in Crafty.')

if __name__=='__main__':
    if sys.argv[1:]==['--sync']:
        sync((P(os.environ['CREDENTIALS_DIRECTORY'])/'token').read_text().strip())
    elif os.geteuid()!=0 or not os.environ.get('SUDO_USER'):
        sys.exit('Use sudo python3 -I setup.py from your normal login.')
    elif sys.argv[1:]==['--dns']:
        setup_dns()
    elif not sys.argv[1:]:
        setup_game()
        setup_dns()
    else:
        sys.exit('Unrecognized argument.')
