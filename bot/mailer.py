"""Spacemail submission over verified implicit TLS."""
import smtplib
import ssl
from email.message import EmailMessage

def submit(settings, to=None, body=None):
    account = settings['spacemail']
    with smtplib.SMTP_SSL('mail.spacemail.com', 465, context=ssl.create_default_context(), timeout=20) as smtp:
        smtp.login(account, settings['spacemail_password'])
        if to is None:
            return
        message = EmailMessage()
        message['From'] = account
        message['To'] = to
        message['Subject'] = 'Your mc.aidan.im application'
        message.set_content(body)
        smtp.send_message(message)
