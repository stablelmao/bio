import asyncio, tempfile, types, json
from pathlib import Path
import reviewer as r

async def tests():
    from unittest.mock import patch
    from mailer import submit
    settings={'spacemail':'test@example.org','spacemail_password':'test value'}
    with patch('mailer.smtplib.SMTP_SSL') as client:
        smtp=client.return_value.__enter__.return_value
        submit(settings)
        assert client.call_args.args==('mail.spacemail.com',465)
        assert client.call_args.kwargs['context'].check_hostname
        smtp.login.assert_called_once_with('test@example.org','test value')
        smtp.send_message.assert_not_called()
        example=dict(state='approved',edition='bedrock',name='A <b>',username='Xbox One')
        submit(settings,'player@example.org',example)
        msg=smtp.send_message.call_args.args[0]
        assert msg['From'].addresses[0].addr_spec=='test@example.org' and msg['To']=='player@example.org'
        assert '19132' in msg.get_body(('plain',)).get_content()
        assert '&lt;b&gt;' in msg.get_body(('html',)).get_content()
        submit(settings,'player@example.org',dict(example,state='denied',reason='<img bad>'))
        assert '&lt;img bad&gt;' in smtp.send_message.call_args.args[0].get_body(('html',)).get_content()
    print('Spacemail login-only and delivery mock checks passed.')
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
    from unittest.mock import AsyncMock
    assert r.intents.dm_messages and not r.intents.message_content
    from unittest.mock import MagicMock
    session=MagicMock()
    response=session.post.return_value.__aenter__.return_value
    response.status=403
    settings={'root':'/example','crafty':'Bearer example','cert':'00'*32,'server_id':'test-id'}
    try:await r.console_command(session,settings,'whitelist list')
    except r.CraftyError as exc:assert '403' in str(exc) and 'example' not in str(exc)
    else:raise AssertionError('Crafty rejection ignored')
    response.status=200
    response.read=AsyncMock(return_value=b'{"status":"ok"}')
    await r.console_command(session,settings,r.command(j))
    assert session.post.call_args.args[0].endswith('/test-id/stdin')
    assert session.post.call_args.kwargs['headers']['Authorization']=='Bearer example'
    assert session.post.call_args.kwargs['data']==b'whitelist add Abc_1'
    print('Crafty request and rejection handling passed.')
    r.site=AsyncMock()
    i.channel_id=234
    i.response=AsyncMock()
    i.edit_original_response=AsyncMock()
    with patch.object(r,'tick',new=AsyncMock(return_value='Whitelisted • Notification submitted.')) as work:
        await r.decide(i,'test','555',True)
        work.assert_awaited_once_with('test')
        assert 'Approval saved' in i.edit_original_response.await_args_list[0].kwargs['embed'].description
        assert i.edit_original_response.await_args.kwargs['embed'].description=='Whitelisted • Notification submitted.'
    r.site.reset_mock()
    r.tick=AsyncMock()
    author=fake(id=123456789012345678,name='abc.123',bot=False)
    incoming=fake(author=author,guild=object(),content='e'*24,channel=fake(send=AsyncMock()))
    await r.on_message(incoming)
    r.site.assert_not_awaited()
    incoming.guild=None
    await r.on_message(incoming)
    r.site.assert_awaited_once_with('link',code='e'*24,user=str(author.id),username='abc.123')
    target=fake(send=AsyncMock())
    r.bot.fetch_user=AsyncMock(return_value=target)
    await r.notify(dict(j,state='approved',via='discord',contact=str(author.id)))
    r.bot.fetch_user.assert_awaited_once_with(author.id)
    assert 'whitelisted' in target.send.await_args.kwargs['embed'].description
    await r.notify(dict(j,state='denied',via='discord',contact=str(author.id),reason='Try again soon'))
    assert 'Try again soon' in target.send.await_args.kwargs['embed'].fields[0].value
    target.bot=False
    target.name=author.name
    target.send.reset_mock()
    intro=dict(id='a'*24,contact=author.name)
    with patch.object(r.bot.http,'request',new=AsyncMock()) as search:
        search.return_value=[{'user':{'id':str(author.id),'username':'abc.1234'}}]
        await r.introduce(fake(id=42),intro)
        target.send.assert_not_awaited()
        search.return_value[0]['user']['username']=author.name
        await r.introduce(fake(id=42),intro)
        target.send.assert_awaited_once()
        assert intro['id'] not in str(target.send.await_args.kwargs['embed'].to_dict())
    print('DM verification and both decision messages passed.')
    with tempfile.TemporaryDirectory() as d:
        r.HOME=Path(d)
        with patch.object(r,'bot',fake(user=fake(id=42,edit=AsyncMock()))):
            for name in ['avatar','banner']:(r.HOME/(name+'.png')).write_bytes(b'test')
            await r.branding()
            await r.branding()
            r.bot.user.edit.assert_awaited_once_with(avatar=b'test',banner=b'test')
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
        pending=dict(j,state='pending',message=None)
        channel=fake(send=AsyncMock(return_value=fake(id=1234567890123456789)))
        post=AsyncMock(side_effect=[RuntimeError('503'),{'receipt':'a'*64}])
        with patch.object(r,'site',post):
            try:await r.process(channel,pending)
            except RuntimeError as exc:assert str(exc)=='503'
            else:raise AssertionError('Expected simulated failure')
            await r.process(channel,pending)
            await r.process(channel,pending)
            channel.send.assert_awaited_once()
            assert post.await_count==2 and post.await_args_list[0]==post.await_args_list[1]
            assert json.loads(r.receipt_file(j['id']).read_text())['receipt']=='a'*64
        print('Interrupted confirmation retried without reposting.')
        assert 'not confirmed' in await r.process(ch,j)
        assert events==['whitelist']
        events.clear();r.cooldown.clear()
        assert 'Whitelisted' in await r.process(ch,b)
        assert events==['whitelist','confirmed','notify','done']
        events.clear()
        await r.process(ch,dict(j,state='denied',reason='review'))
        assert events==['notify','done']
    print('Role, message privacy, username validation, whitelist verification and denial tests passed.')
asyncio.run(tests())