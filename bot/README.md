# aidan.im whitelist reviewer

This Ubuntu helper connects outbound to Discord and aidan.im. It uses Crafty's local command API, pins the local HTTPS certificate, and checks whitelist.json for the exact name before posting a success. It expects the standard Floodgate dot prefix and underscore space replacement. It never needs the Docker socket, SSH from the internet or a public control panel.

## Connect

1. Create a dedicated bot at https://discord.com/developers/applications and invite it to your server with the bot scope. In the private review text channel deny View Channel to @everyone. Allow only reviewers and the bot. Give the bot View Channel, Send Messages, Read Message History, and Embed Links. No privileged intents or Administrator permission are required. Protect the token.
2. In Crafty, create an API token for a user with Commands permission only on this Minecraft server. Use the API token, not your dashboard password. Keep Crafty running at https://127.0.0.1:8443 on the Ubuntu laptop. Use the Ubuntu account that owns the crafty directory.
3. Sign in as Aidan at https://aidan.im/admin and open Site announcement & Minecraft applications. Generate a pairing key once. Replacing it invalidates the old key.
4. Run the provided install command in Ubuntu SSH. It takes a channel ID and a reviewer role ID. Only role members in that channel can decide. Type secrets directly at the hidden prompts. Discord DMs are enabled automatically. To offer email too, enter a Spacemail mailbox and its webmail password (SMTP enabled, mail.spacemail.com port 465).
5. Refresh admin to check the heartbeat. Open /apply and test with your own contact and an unlisted test account. Try No and verify the reason on the private link. Then apply again and try Yes. Check the Paper console, actual whitelist and message delivery. The site enables submissions after a successful heartbeat and pauses them if it goes stale.

## Discord confirmation

Choose Discord DM and enter the unique Discord username, including any dots or underscores. The bot looks for an exact username in the Discord server that hosts the review channel. It attempts a private introduction once. Reply with the code on the receipt within 30 minutes. If the introduction fails, open the bot profile from the receipt and DM the code directly. Only the matching account can confirm it. The bot then stores its Discord ID in place of the username and sends the decision to that ID. No privileged intent is needed. Applicants should share a server with the bot, allow DMs and keep their private status link as a fallback.

## Operation

- The bot checks every minute. An accepted provider request does not guarantee delivery. Check Spacemail or Discord DM privacy settings if a notification is missing. Confirmations are retried after provider failures. The bot retries unconfirmed whitelist actions after five minutes. If an approved name cannot be resolved check spelling and use the normal Minecraft whitelist tools. No action ever removes an existing whitelist entry.
- The status link contains a secret. The website stores its hash, not the link. Review history is available for 30 days. The bot removes completed contact data from the active queue after provider submission. Discord review messages remain in your private channel until you remove them. Keep that channel limited to reviewers.
- Check service logs with `journalctl --user -u aidan-review.service -n 30 --no-pager`. If the channel is public or the configured role cannot be found the bot does not collect applications. Keep floodgate enabled and the Crafty token valid. On certificate replacement, verify the local Crafty endpoint and rerun setup to pin the replacement.
- Credentials are in ~/.aidan-review/settings.json with mode 0600. Never share this file. Run `systemctl --user disable --now aidan-review.service` to stop reviewing, then rotate the site pairing key and revoke credentials if retiring the service.


The bot applies avatar.png and banner.png once per bot ID and artwork revision. The profile update runs independently of application polling. Decision emails include HTML and plain text. Run .venv/bin/python check.py for offline tests.
