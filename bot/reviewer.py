"""Local reviewer service. No listening ports and no public Crafty access."""
import asyncio, json, os, re, time, hashlib
from pathlib import Path
from mailer import submit
import discord, aiohttp
from discord.ext import tasks

HOME=Path(__file__).resolve().parent
API="https://aidan.im/api/minecraft"
cfg={}
intents=discord.Intents.none()
intents.guilds=True
intents.dm_messages=True
bot=discord.Client(intents=intents,allowed_mentions=discord.AllowedMentions.none())
lock=asyncio.Lock()
cooldown={}

async def site(action,**kw):
    async with bot.session.post(API,json=dict(action='bot/'+action,**kw),allow_redirects=False,
            headers={'Authorization':'Bearer '+cfg['key']}) as res:
        res.raise_for_status()
        return await res.json()

def command(r):
    u=r['username']
    if r['edition']=='java' and re.fullmatch('[A-Za-z0-9_]{3,16}',u):return 'whitelist add '+u
    if r['edition']=='bedrock' and re.fullmatch('[A-Za-z0-9][A-Za-z0-9_ ]{0,15}',u):
        return 'fwhitelist add '+('"'+u+'"' if ' ' in u else u)
    raise ValueError('Invalid name')

def listed(r):
    users=json.loads((Path(cfg['root'])/'whitelist.json').read_text())
    wanted=r['username'].casefold()
    if r['edition']=='bedrock':wanted='.'+wanted.replace(' ','_')
    return any(str(x.get('name','')).casefold()==wanted for x in users)

class CraftyError(Exception):
    pass

def crafty_hint(status):
    return {
        400:'Check the console command and server state.',
        401:'Check the Crafty API token and its expiration.',
        403:'Check token and user Commands permission for this server.',
        404:'Check the Crafty server ID and API endpoint.',
        405:'Check the Crafty API version and endpoint.',
        409:'Check whether the server is running.',
        429:'Crafty is rate limiting commands.',
    }.get(status,'Check the local Crafty logs and server state.')

async def console_command(session,settings,cmd):
    server=settings.get('server_id') or Path(settings['root']).name
    if not re.fullmatch('[a-zA-Z0-9_-]{1,100}',server):
        raise CraftyError('Invalid Crafty server ID.')
    token=re.sub(r'(?i)^bearer\s+','',settings['crafty'].strip()).strip()
    if not token or any(c.isspace() for c in token):raise CraftyError('Invalid Crafty token format.')
    url='https://127.0.0.1:8443/api/v2/servers/'+server+'/stdin'
    async with session.post(url,data=cmd.encode('utf-8'),
            headers={'Authorization':'Bearer '+token,'Content-Type':'text/plain','Accept':'application/json'},
            ssl=aiohttp.Fingerprint(bytes.fromhex(settings['cert'])),allow_redirects=False) as res:
        if not 200<=res.status<300:
            raise CraftyError(f'Crafty HTTP {res.status}. '+crafty_hint(res.status))
        if res.status==204:return
        raw=await res.read()
        if not raw.strip():return
        try:body=json.loads(raw)
        except ValueError:raise CraftyError('Unexpected response from Crafty.')
        if not isinstance(body,dict) or body.get('status')!='ok':
            raise CraftyError('Crafty did not accept the command. Check server logs.')

async def whitelist(r):
    cmd=command(r)
    if listed(r): return True
    await console_command(bot.session,cfg,cmd)
    for i in range(15):
        await asyncio.sleep(1)
        if listed(r): return True
    return False

ART='https://aidan.im/mc-'
PINK=0xff8de9
LILAC=0xc7a1ff

def card(title,description='',color=PINK,hero=False):
    e=discord.Embed(title=title,description=description or None,color=color)
    e.set_author(name='aidan.im  /  survival',icon_url=ART+'avatar.png',url='https://aidan.im/apply')
    if hero:e.set_image(url=ART+'banner.png')
    return e

def clean(s):
    return discord.utils.escape_mentions(discord.utils.escape_markdown(s,ignore_links=False)).replace('://',':\u200b//')

def decision(r):
    ok=r['state']=='approved'
    bed=r['edition']=='bedrock'
    edition=r['edition'].title()
    if ok:
        steps='Play → Servers → Add Server' if bed else 'Multiplayer → Add Server'
        e=card('you’re in! ✦',f"Welcome, {clean(r['name'])}! We whitelisted `{r['username']}`.\n\nOpen **{edition} Edition** and choose **{steps}**.",hero=True)
        e.add_field(name='Server address',value='`mc.aidan.im`')
        if bed:e.add_field(name='Port',value='`19132`')
        e.set_footer(text='See you in survival!')
    else:
        e=card('application declined.',f"Thanks for applying, {clean(r['name'])}. We couldn’t approve `{r['username']}` this time.",LILAC,True)
        e.add_field(name='From the reviewers',value=clean(r['reason']),inline=False)
        e.set_footer(text='Questions? Email contact@aidan.im')
    return e

async def introduce(guild,r):
    await site('intro',id=r['id'])
    route=discord.http.Route('GET','/guilds/{guild_id}/members/search',guild_id=guild.id)
    matches=await bot.http.request(route,params={'query':r['contact'],'limit':100})
    ids=[int(m['user']['id']) for m in matches if not m['user'].get('bot') and m['user']['username'].casefold()==r['contact']]
    if len(ids)!=1:return
    user=await bot.fetch_user(ids[0])
    if user.bot or user.name.casefold()!=r['contact']:return
    e=card('one last step.',"Did you just apply to **mc.aidan.im**? Reply here with the **code on your application page** within 30 minutes. We’ll send your decision here.",hero=True)
    e.set_footer(text='Didn’t apply? Ignore this message. Never send a password or a Discord login code.')
    await user.send(embed=e)

async def notify(r):
    if r['via']=='email':return await asyncio.to_thread(submit,cfg,r['contact'],r)
    if r['via']!='discord' or not re.fullmatch(r'\d{15,22}',r['contact']):
        raise ValueError('No verified Discord recipient')
    recipient=await bot.fetch_user(int(r['contact']))
    await recipient.send(embed=decision(r),allowed_mentions=discord.AllowedMentions.none())

@bot.event
async def on_message(message):
    if message.guild is not None or message.author.bot:return
    code=message.content.strip().lower()
    if not re.fullmatch('[a-f0-9]{24}',code):return
    try:
        await site('link',code=code,user=str(message.author.id),username=message.author.name.lower())
    except aiohttp.ClientResponseError as exc:
        if exc.status in (400,409):
            await message.channel.send(embed=card('couldn’t confirm.', 'Check the code and your @username. Codes expire in 30 minutes and work once. Check your status link for an existing application.',LILAC))
            return
        raise
    await message.channel.send(embed=card('application sent! ✦','Your Discord is connected. Give us **1–2 hours** to review your application. We’ll DM you here.'))
    await tick()

def allowed(i):
    return (i.channel_id==cfg['channel'] and i.guild is not None and
            any(x.id==cfg['role'] for x in getattr(i.user,'roles',[])))

def review(r,status=None):
    v=discord.ui.View(timeout=None)
    for word,color in [('Yes',discord.ButtonStyle.success),('No',discord.ButtonStyle.danger)]:
        v.add_item(discord.ui.Button(label="Approve" if word=="Yes" else "Decline",style=color,custom_id='mc:'+word+':'+r['id']))
    e=card('new application.' if not status else status.split(' • ')[0],color=LILAC if r['state']=='denied' else PINK)
    e.add_field(name=r['edition'].title()+' account',value='`'+r['username']+'`')
    e.add_field(name='First name',value=clean(r['name']))
    why=clean(r['why'])
    e.add_field(name='Why they want to join',value=why[:1024],inline=False)
    if len(why)>1024:e.add_field(name='Continued',value=why[1024:],inline=False)
    if r.get('reason'):e.add_field(name='Decision note',value=clean(r['reason']),inline=False)
    e.set_footer(text=(status.partition(' • ')[2] or 'Review in progress') if status else 'Approve adds this player to the whitelist. Decline asks for a reason.')
    return e,v

def receipt_file(ident):
    return HOME/('card-'+hashlib.sha256(ident.encode()).hexdigest()+'.json')

def save_card(path,data):
    tmp=path.with_suffix('.tmp')
    with tmp.open('w') as f:
        os.fchmod(f.fileno(),0o600)
        json.dump(data,f)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)

async def decide(i,ident,message,yes,reason=''):
    if not allowed(i):return await i.response.send_message(embed=card('reviewers only.','You need the reviewer role to decide applications.',LILAC),ephemeral=True)
    await i.response.defer(ephemeral=True,thinking=True)
    try:
        path=receipt_file(ident)
        data=json.loads(path.read_text()) if path.exists() else {}
        if data and data.get('message')!=message:
            raise ValueError('Different review card')
        await site('decision',id=ident,message=message,yes=yes,reason=reason,receipt=data.get('receipt',''))
    except Exception:
        return await i.edit_original_response(embed=card('review unavailable.','Check the review card. Someone may have handled this already.',LILAC))
    receipt = ('Approval saved. See the review card for whitelist status.' if yes
               else 'Denial saved. No whitelist change.')
    try:
        await i.edit_original_response(embed=card('review saved.',receipt))
    except discord.HTTPException:
        pass
    result = await tick(ident)
    if result:
        try:
            await i.edit_original_response(embed=card('review update.',result))
        except discord.HTTPException:
            pass

class Denial(discord.ui.Modal,title='Why are you declining?'):
    reason=discord.ui.TextInput(label='Reason shown to applicant',style=discord.TextStyle.paragraph,min_length=1,max_length=400)
    def __init__(self,ident,message):
        super().__init__(timeout=300)
        self.ident,self.message_id=ident,message
    async def on_submit(self,i):
        await decide(i,self.ident,self.message_id,False,self.reason.value)

@bot.event
async def on_interaction(i):
    if i.type!=discord.InteractionType.component:return
    m=re.fullmatch(r'mc:(Yes|No):([a-f0-9]{24})',i.data.get('custom_id',''))
    if not m:return
    if not allowed(i):return await i.response.send_message(embed=card('reviewers only.','You need the reviewer role to decide applications.',LILAC),ephemeral=True)
    if m[1]=='No':return await i.response.send_modal(Denial(m[2],str(i.message.id)))
    await decide(i,m[2],str(i.message.id),True)

async def process(ch,r):
    ident=r['id']
    path=receipt_file(ident)
    if not r.get('message'):
        if path.exists():
            data=json.loads(path.read_text())
            if data.get('receipt'):return
        else:
            embed,v=review(r)
            msg=await ch.send(embed=embed,view=v)
            data={'message':str(msg.id)}
            save_card(path,data)
        response=await site('posted',id=ident,message=data['message'],localReceipt=True)
        if response.get('receipt'):
            data['receipt']=response['receipt']
            save_card(path,data)
        return
    path.unlink(missing_ok=True)
    if r['state']=='pending':return
    msg=ch.get_partial_message(int(r['message']))
    async def update(text):
        try:await msg.edit(content=None,embed=review(r,text)[0],view=None)
        except discord.HTTPException:pass
        return text
    if r['state']=='adding':
        if time.time()<cooldown.get(ident,0):return
        cooldown[ident]=time.time()+300
        detail='Check the account name and console output.'
        try:ok=await whitelist(r)
        except Exception as exc:
            detail=str(exc) if isinstance(exc,CraftyError) else type(exc).__name__
            ok=False
        if not ok:
            print('Whitelist check:',detail,flush=True)
            return await update('Whitelist not confirmed • '+detail+' Retrying in 5 minutes.')
        await site('confirmed',id=ident)
        r['state']='approved'
        cooldown.pop(ident,None)
    label='Whitelisted' if r['state']=='approved' else 'Declined'
    sent=HOME/('sent-'+ident)
    if not sent.exists():
        if time.time()<cooldown.get(ident,0):return
        try:await notify(r)
        except Exception as exc:
            cooldown[ident]=time.time()+1800
            result=await update(label+' • Notification failed. Check DM privacy or mail settings. Retrying in 30 minutes.')
            print('Notification:',type(exc).__name__,flush=True)
            return result
        sent.touch(mode=0o600)
    result=await update(label+' • Notification submitted.')
    await site('done',id=ident)
    sent.unlink(missing_ok=True)
    cooldown.pop(ident,None)
    return result

async def tick(target=None):
    async with lock:
        try:
            ch=bot.get_channel(cfg['channel'])
            if not ch or not ch.guild.get_role(cfg['role']):raise RuntimeError('Check channel and role IDs')
            perms=ch.permissions_for(ch.guild.me)
            if not (perms.send_messages and perms.embed_links and perms.view_channel):raise RuntimeError('Channel permissions')
            if ch.permissions_for(ch.guild.default_role).view_channel:raise RuntimeError('Channel must be private')
            channels=(['email'] if cfg.get('spacemail_password') else [])+['discord']
            batch=await site('poll',channels=channels,botId=str(bot.user.id),dmFirst=True)
            rows=batch['items']
            for r in rows:
                if target is not None and r['id']!=target:continue
                try:
                    result=await process(ch,r)
                    if target is not None:return result
                except Exception as e:print('Request error:',type(e).__name__,getattr(e,'status',''),flush=True)
            if target is None:
                for intro in batch.get('intros',[]):
                    try:await introduce(ch.guild,intro)
                    except Exception as exc:print('DM introduction unavailable:',type(exc).__name__,flush=True)
        except Exception as e:
            print('Check channel privacy, role, bot access and pairing key:',type(e).__name__,flush=True)

@tasks.loop(seconds=60)
async def poll():
    await bot.wait_until_ready()
    await tick()

async def branding():
    try:
        avatar=(HOME/'avatar.png').read_bytes()
        banner=(HOME/'banner.png').read_bytes()
        mark=HOME/('brand-'+str(bot.user.id)+'-'+hashlib.sha256(avatar+banner).hexdigest()[:16])
        if mark.exists():return
        await bot.user.edit(avatar=avatar,banner=banner)
        mark.touch(mode=0o600)
        print('Profile artwork updated',flush=True)
    except Exception as exc:
        print('Profile artwork unavailable:',type(exc).__name__,flush=True)

@bot.event
async def on_ready():
    print('Discord ready',flush=True)
    if not poll.is_running():
        poll.start()
        await branding()

async def main():
    cfg.update(json.loads((HOME/'settings.json').read_text()))
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25)) as s,bot:
        bot.session=s
        await bot.start(cfg['discord'])

if __name__=='__main__':asyncio.run(main())
