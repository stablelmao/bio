"""Spacemail submission over verified implicit TLS."""
import smtplib
import ssl
from html import escape
from email.message import EmailMessage

def decision(r):
    approved=r['state']=='approved'
    bed=r['edition']=='bedrock'
    edition='Bedrock' if bed else 'Java'
    title='you’re in' if approved else 'application declined'
    subject='You’re whitelisted on mc.aidan.im!' if approved else 'Your mc.aidan.im application was declined'
    detail=(f"Welcome, {r['name']}! We added {r['username']} to the whitelist. Open Minecraft {edition} Edition and select " +
            ('Play → Servers → Add Server.' if bed else 'Multiplayer → Add Server.')) if approved else (
            f"Hi {r['name']}, thanks for applying as {r['username']}. We couldn’t approve your application this time.")
    label='SERVER ADDRESS' if approved else 'FROM THE REVIEWERS'
    value=('mc.aidan.im' + ('   ·   Port 19132' if bed else '')) if approved else r['reason']
    note='See you in survival!' if approved else 'Questions about the decision? Reply to this email.'
    plain=f"{subject}\n\n{detail}\n\n{label}\n{value}\n\n{note}\nhttps://aidan.im"
    html=f"""<!doctype html><html lang="en"><body style="margin:0;background:#140811">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#140811"><tr><td align="center" style="padding:26px 10px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#261023" style="max-width:560px;border:1px solid #57304c;font-family:Arial,sans-serif;color:#fff6fc">
<tr><td style="padding:17px 24px;font-size:22px;letter-spacing:-1px;font-weight:bold"><a href="https://aidan.im" style="color:#fff6fc;text-decoration:none">aidan<span style="color:#ff8de9">.</span>im</a> <span style="color:#ff8de9">✦</span></td></tr>
<tr><td><img width="560" style="display:block;width:100%;height:auto" alt="" src="https://aidan.im/mc-banner.png"></td></tr>
<tr><td style="padding:28px 6%;overflow-wrap:anywhere">
<div style="font:bold 12px monospace;color:#ffa3ea;letter-spacing:1.5px">SURVIVAL &nbsp; / &nbsp; {edition.upper()} EDITION</div>
<h1 style="font-size:38px;line-height:1.05;letter-spacing:-2px;margin:12px 0 16px">{title}<span style="color:#ff8de9">{'!' if approved else '.'}</span></h1>
<p style="font-size:16px;line-height:1.55;margin:0 0 22px">{escape(detail)}</p>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#190a18" style="border-left:4px solid #ff8de9"><tr><td style="padding:18px;word-break:break-word">
<div style="font:bold 12px monospace;letter-spacing:1.3px;color:#ff9ce6;margin-bottom:8px">{label}</div>
<div style="color:#fff4fc;font:{'bold 18px monospace' if approved else '16px Arial,sans-serif'};line-height:1.5">{'<br>'.join(escape(value).splitlines())}</div></td></tr></table>
<p style="font-size:15px;color:#e9c6e0;line-height:1.5;margin:22px 0 0">{note}</p></td></tr>
<tr><td style="border-top:1px solid #57304c;padding:18px 6%;font-size:13px;color:#cfafc9">Minecraft applications &nbsp;·&nbsp; <a style="color:#ffa3ea" href="mailto:contact@aidan.im">contact@aidan.im</a></td></tr>
</table></td></tr></table></body></html>"""
    return subject,plain,html

def submit(settings, to=None, row=None):
    account = settings['spacemail']
    with smtplib.SMTP_SSL('mail.spacemail.com', 465, context=ssl.create_default_context(), timeout=20) as smtp:
        smtp.login(account, settings['spacemail_password'])
        if to is None:
            return
        subject,plain,html=decision(row)
        message = EmailMessage()
        message['From'] = 'aidan.im <'+account+'>'
        message['To'] = to
        message['Subject'] = subject
        message.set_content(plain)
        message.add_alternative(html,subtype='html')
        smtp.send_message(message)