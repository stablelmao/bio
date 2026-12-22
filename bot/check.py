import asyncio, tempfile, types, json
from pathlib import Path
import reviewer as r

async def tests():
    fake=types.SimpleNamespace
    r.cfg.update(role=123,channel=234)
    i=fake(guild=object(),channel_id=234,user=fake(roles=[]))
    assert not r.allowed(i)
    i.user.roles=[fake(id=123)]
    assert r.allowed(i)
    i.channel_id=235
    assert not r.allowed(i)
    j={'id':'123','username':'Abc_1','edition':'java','name':'A','why':'Why not','contact':'secret','message':'555','state':'adding'}
    b=dict(j,username='Xbox One',edition='bedrock')
    assert r.command(j)=='whitelist add Abc_1'
    assert r.command(b)=='fwhitelist add "Xbox One"'
    try:r.command(dict(j,username='a\nop me'))
    except ValueError:pass
    else:raise AssertionError()
    embed,view=r.review(j)
    assert 'secret' not in str(embed.to_dict()) and len(view.children)==2
    assert len(r.Denial('1','2').children)==1
    with tempfile.TemporaryDirectory() as d:
        r.HOME=Path(d)
        r.cfg['root']=d
        (r.HOME/'whitelist.json').write_text(json.dumps([{'name':'.Xbox_One'}]))
        assert r.listed(b) and not r.listed(j)
        events=[]
        async def site(action,**kw):events.append(action)
        async def notify(row):events.append('notify')
        async def whitelist(row):events.append('whitelist');return r.listed(row)
        async def edit(**kw):pass
        r.site,r.notify,r.whitelist=site,notify,whitelist
        ch=fake(get_partial_message=lambda mid:fake(edit=edit))
        await r.process(ch,j)
        assert events==['whitelist']
        events.clear();r.cooldown.clear()
        await r.process(ch,b)
        assert events==['whitelist','confirmed','notify','done']
        events.clear()
        await r.process(ch,dict(j,state='denied',reason='review'))
        assert events==['notify','done']
    print('Role, message privacy, username validation, whitelist verification and denial tests passed.')
asyncio.run(tests())