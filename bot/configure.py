from pathlib import Path
import getpass,os,hashlib,ssl,socket,json,re,subprocess
home=Path.home()
files=list((home/'crafty/servers').glob('*/whitelist.json'))
if len(files)!=1:raise SystemExit('Expected one Crafty Java whitelist. Start Paper first.')
json.loads(files[0].read_text())
config={'root':str(files[0].parent)}
def secret(name):
    value=getpass.getpass(name+' (hidden): ').strip()
    if not value:raise SystemExit('Missing '+name)
    return value
for key,value in zip(['channel','role'],__import__('sys').argv[1:3]):
    if not re.fullmatch('[0-9]{15,22}',value):raise SystemExit('Invalid channel or role ID')
    config[key]=int(value)
if 'role' not in config:raise SystemExit('Pass channel ID and role ID.')
config['key']=secret('Pairing key from aidan.im/admin')
if not re.fullmatch('[a-f0-9]{48}',config['key']):raise SystemExit('Incorrect key format.')
config['discord']=secret('Discord bot token')
config['crafty']=secret('Crafty API token with Commands permission')
pem=ssl.get_server_certificate(('127.0.0.1',8443),timeout=10)
config['cert']=hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()
config['spacemail']=input('Spacemail mailbox address (blank to skip email): ').strip()
if config['spacemail']:
    import smtplib
    from mailer import submit
    config['spacemail_password']=getpass.getpass('Spacemail mailbox password (hidden): ')
    if not config['spacemail_password']:raise SystemExit('Mailbox password required.')
    try:
        submit(config)
    except (OSError, smtplib.SMTPException, UnicodeError) as exc:
        raise SystemExit('Spacemail login failed ('+type(exc).__name__+'). Check SMTP access and mailbox credentials. Settings were not saved.')
    print('Spacemail SMTP login verified. No test message sent.')
p=Path(__file__).parent/'settings.json'
os.umask(0o077)
tmp=p.with_suffix('.tmp')
tmp.write_text(json.dumps(config))
tmp.chmod(0o600)
tmp.replace(p)
print('Saved locally with owner-only access.')
