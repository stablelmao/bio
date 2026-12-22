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

async def whitelist(r):
    cmd=command(r)
    if listed(r): return True
    url='https://127.0.0.1:8443/api/v2/servers/'+Path(cfg['root']).name+'/stdin'
    async with bot.session.post(url,data=cmd,headers={'Authorization':'Bearer '+cfg['crafty']},
           ssl=aiohttp.Fingerprint(bytes.fromhex(cfg['cert'])),allow_redirects=False) as res:
        res.raise_for_status()
        if (await res.json(content_type=None)).get('status')!='ok':return False
    for i in range(15):
        await asyncio.sleep(1)
        if listed(r): return True
    return False

async def notify(r):
    if r['state']=='approved':
        body='mc.aidan.im: You’re whitelisted! Join mc.aidan.im'+(' on Bedrock port 19132.' if r['edition']=='bedrock' else ' on Java.')
    else:body='mc.aidan.im: Your application was declined. Reason: '+r['reason']
    if r['via']=='email':return await asyncio.to_thread(submit,cfg,r['contact'],body)
    if r['via']!='discord' or not re.fullmatch(r'\d{15,22}',r['contact']):
        raise ValueError('No verified Discord recipient')
    recipient=await bot.fetch_user(int(r['contact']))
    await recipient.send(discord.utils.escape_markdown(body),allowed_mentions=discord.AllowedMentions.none())

@bot.event
async def on_message(message):
    if message.guild is not None or message.author.bot:return
    code=message.content.strip().lower()
    if not re.fullmatch('[a-f0-9]{24}',code):return
    try:
        await site('link',code=code,user=str(message.author.id),username=message.author.name.lower())
    except aiohttp.ClientResponseError as exc:
        if exc.status in (400,409):
            await message.channel.send('Check the code and your @username. Codes expire in 30 minutes and work once. Check your status link for an existing application.')
            return
        raise
    await message.channel.send('Discord confirmed! Your application is ready for review. Expect a decision here in 1–2 hours.')
    await tick()

def allowed(i):
    return (i.channel_id==cfg['channel'] and i.guild is not None and
            any(x.id==cfg['role'] for x in getattr(i.user,'roles',[])))

def review(r):
    v=discord.ui.View(timeout=None)
    for word,color in [('Yes',discord.ButtonStyle.success),('No',discord.ButtonStyle.danger)]:
        v.add_item(discord.ui.Button(label=word,style=color,custom_id='mc:'+word+':'+r['id']))
    e=discord.Embed(title='Whitelist request • '+r['edition'].title(),color=0xff8de9)
    e.add_field(name='Player',value=discord.utils.escape_markdown(r['name']))
    e.add_field(name='Exact username',value='«'+discord.utils.escape_markdown(r['username'])+'»')
    e.add_field(name='Why they want to join',value=discord.utils.escape_markdown(r['why']),inline=False)
    e.set_footer(text='Yes adds this account. No asks for a reason.')
    return e,v

async def decide(i,ident,message,yes,reason=''):
    if not allowed(i):return await i.response.send_message('Reviewer role required.',ephemeral=True)
    await i.response.defer(ephemeral=True,thinking=True)
    try:
        await site('decision',id=ident,message=message,yes=yes,reason=reason)
    except Exception:
        return await i.followup.send('Already handled or unavailable. Check the review message.',ephemeral=True)
    receipt = ('Approval saved. See the review card for whitelist status.' if yes
               else 'Denial saved. No whitelist change.')
    try:
        await i.edit_original_response(content=receipt)
    except discord.HTTPException:
        pass
    result = await tick(ident)
    if result:
        try:
            await i.edit_original_response(content=result)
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
    if not allowed(i):return await i.response.send_message('Reviewer role required.',ephemeral=True)
    if m[1]=='No':return await i.response.send_modal(Denial(m[2],str(i.message.id)))
    await decide(i,m[2],str(i.message.id),True)

async def process(ch,r):
    ident=r['id']
    if not r.get('message'):
        embed,v=review(r)
        msg=await ch.send(embed=embed,view=v)
        try:await site('posted',id=ident,message=str(msg.id))
        except Exception:
            await msg.edit(content='Delivery interrupted. A new request will follow.',view=None,embed=None)
            raise
        return
    if r['state']=='pending':return
    msg=ch.get_partial_message(int(r['message']))
    async def update(text):
        try:await msg.edit(content=text,view=None)
        except discord.HTTPException:pass
        return text
    if r['state']=='adding':
        if time.time()<cooldown.get(ident,0):return
        cooldown[ident]=time.time()+300
        try:ok=await whitelist(r)
        except Exception as exc:
            print('Whitelist check:',type(exc).__name__,flush=True)
            ok=False
        if not ok:
            return await update('Whitelist not confirmed. Check the username, Crafty command permission and server console. Retrying in 5 minutes.')
            return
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
            rows=(await site('poll',channels=channels,botId=str(bot.user.id)))['items']
            for r in rows:
                if target is not None and r['id']!=target:continue
                try:
                    result=await process(ch,r)
                    if target is not None:return result
                except Exception as e:print('Request error:',type(e).__name__,flush=True)
        except Exception as e:
            print('Check channel privacy, role, bot access and pairing key:',type(e).__name__,flush=True)

@tasks.loop(seconds=60)
async def poll():
    await bot.wait_until_ready()
    await tick()

@bot.event
async def on_ready():
    print('Discord ready',flush=True)
    if not poll.is_running():poll.start()

async def main():
    cfg.update(json.loads((HOME/'settings.json').read_text()))
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25)) as s,bot:
        bot.session=s
        await bot.start(cfg['discord'])

if __name__=='__main__':asyncio.run(main())
