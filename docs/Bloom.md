# Bloom for mc.aidan.im

## Installation

Use the pinned download and hash from the setup message. Take a full backup, stop Paper in Crafty, and keep the Crafty Docker container running. Run the script as stable. It compiles using a temporary JDK container, backs up replaced files under ~/crafty/plugin-backups, and installs into the single Paper 26.4.1 instance. EssentialsX Economy and LuckPerms are required. Existing menu integration assumes the aidanmain DeluxeMenus layout and WarpKeys. WorldEdit is needed for the venues.

Optional flags on the same downloaded script:

- `python3 -I ~/bloom.py --game-only` installs just the game files while Paper is stopped.
- `python3 -I ~/bloom.py --bot-only` retries the existing reviewer extension without stopping Paper. The bot restarts. It needs its existing settings, Crafty Commands permission, Discord channel permissions and read access to plugins/Bloom/codes.json and public/stats.json.
- `python3 -I ~/bloom.py --web-only` retries the isolated bloom-web container after installation. Ensure TCP 9443 is free.

Start Paper. Check `version Bloom` and `plugins` in Crafty. In game, use `/bloom`. If another plugin owns an alias, use `/bloom:jobs` etc. Use an operator account or grant bloom.manage only to trusted staff.

## Place in the Overworld

At the plaza center (gold block, expected feet 212 64 170) use `/bloomadmin hub`. The three stationary villagers appear five blocks north, with labels and seasonal ornaments. Keep that line clear. The shop uses /shop, the warps NPC uses /warpboard, and quests shows /quests. Reset the center by running the same command at a new spot.

Choose two separate flat, clear sites away from homes and spawn. Both pastes replace the ground layer and the block beneath. Air is skipped so trees and hills will remain. Stay at the center until you have set each site. Use //undo immediately for a misplaced paste. Save the new site again after moving it.

### Arena

Clear a 37 by 37 plot with 14 blocks of headroom. Allow hostile mobs, entity damage and survival combat. Paste with WorldEdit as a player.

```
//schem load BloomArena
//paste -a
/bloomadmin arena
```

The arrival pad is eight blocks south of center. Walk there and run /setwarp arena to also list it in /warps. Players use /arena then /boss fight in Survival. The 350 HP boss varies between Rosehorn and the Lantern King. The fight expires after five minutes. Players who damage it inside the arena and are alive within 16 blocks at victory receive $300 each. Wins start a 15-minute cooldown. Keep the arena away from pets and villagers.

### Casino

Clear a 27 by 27 plot with 14 blocks of headroom. The entrance faces south.

```
//schem load BloomCasino
//paste -a
/bloomadmin casino
/setwarp casino
```

Right-click the red counter to see the pot or buy one $50 ticket. One per player per day, total pot to one random entrant, no real money or cash-out. Draws at midnight America/Chicago, or on the next start if offline. Purchases are final.

For each venue, WorldGuard protection is optional. Stand at center, use //sel cuboid, //pos1, //pos2, then //outset -h 18 for arena or 13 for casino. Follow with //expand 14 up and //expand 2 down. Check //size before /rg define bloomarena boredboi21 or /rg define bloomcasino boredboi21. Keep arena mob spawning enabled. Test both as a regular player.

## Player commands

| Command | Use |
| --- | --- |
| /bloom | Open the activities menu |
| /daily | $100 on day one, +$25 each consecutive day, maximum $250 |
| /jobs miner | $2 for stone or deepslate |
| /jobs farmer | $1 per mature wheat, potato, carrot or beet crop |
| /jobs hunter | $5 per hostile Monster kill |
| /jobs angler | $6 per fish caught |
| /quests and /quests claim | Harvest 16 crops daily for $125, defeat 45 monsters per week for $600, catch 120 fish per month for $2,000 |
| /pwarp set shopname | One public destination on safe open ground per player |
| /pwarp and /pwarp shopname | List or visit public warps. Stay still for three seconds |
| /pwarp remove shopname | Delete your warp. Staff can remove unsafe destinations |
| /bounty and /bounty Name 100 | View or fund a bounty. Money is taken immediately and paid on a PvP kill |
| /lottery and /lottery buy | View the draw or enter |
| /style trail, /style wings, /style off | Toggle personal particles |
| /leaderboards money, playtime, kills or mining | Use one metric at a time. In-game playtime is in seconds |
| /bloomadmin announce Message here | Change the rotating boss bar announcement |

One job at a time. $1,500 combined daily job limit. Job and quest progress requires Survival. Payments may take 10 seconds. Weekly reset is Monday in Chicago. New profiles appear after joining. Mining counts stone, deepslate, netherrack, ancient debris and ores from Minecraft statistics. Kills count PvP. WorldGuard protections and normal gameplay rules still matter. Monitor repeated placements and farming because there is no anti-farming database. Back up Bloom and Essentials together. Writes to the two plugins are separate, so check balances after an unexpected crash.

## Discord

DM the existing aidan.im bot. Use /bloomlink in game and immediately send the bot the exact `link CODE` line. Stay online until linked. It expires after five minutes. Never post it in public. One account per Discord ID. DM unlink to disconnect. Use the exact Bedrock name with dot. Link again after a username change.

- Both linked players DM `friend OtherMinecraftName` for mutual join alerts. Use friends or unfriend OtherMinecraftName. Both must accept bot DMs.
- `report player, incident, time` and `appeal username, reason` go to the existing private application review channel. Include a name if unlinked. Staff decide and respond manually. Keep the channel private.
- Booster status is checked against that channel's Discord guild about every three minutes while the server feed is fresh. The bot manages an independent bloomboost LuckPerms group that inherits booster. Manual booster grants are preserved. Check `lp user NAME parent info` and the Crafty log if needed.
- Check service health using `journalctl --user -u aidan-review -n 25 --no-pager`. The reviewer backup is inside ~/.aidan-review/backup-*. Do not share settings.json or community.json.

## Website

Keep the mc.aidan.im A record DNS-only at the home address. Preserve Java, Bedrock and voice ports. The dedicated Caddy container listens on host TCP 9443. If public TCP 443 is unused, forward external TCP 443 to the server's LAN address on TCP 9443. Caddy needs public 443 for TLS verification. If another proxy already owns public 443, keep its rule. Route mc.aidan.im through that proxy using the provided Caddyfile routes with matching read-only mounts, or use TLS passthrough to the new endpoint. Do not forward Crafty, the bot or a database. A LAN-only test may fail without NAT loopback. Check using mobile data.

- /apply uses the current Discord and email form and the existing aidan.im backend. Old status links stay valid. Retain the original API and assets. The proxy may share the application rate limit across applicants. Keep old /apply accessible until validated. Then switch the homepage and Discord application links to https://mc.aidan.im/apply. Preserve URL fragments on any redirect.
- /map shows a rolling sample of up to 4,096 loaded Overworld chunks at four-block resolution. No forced generation. It samples five chunks a second. Buildings can still be recognizable. Blank areas need loaded chunks and time to populate.
- /stats and /leaderboards expose player names, balances, jobs, playtime, player kills, mining and session status, refreshed every 15 seconds. Players should know this before publication.
- /punishments shows anonymous active profile bans and up to 200 recent moderation events since install. Command entries are attempts, including failed commands. It excludes private evidence and does not reconstruct earlier expired bans. Staff can record a confirmed outcome with /bloomadmin record Ban, Kick, Mute, Unmute, Warning or Unban.
- Use `sudo docker logs --tail 30 bloom-web` for TLS errors. Only public feeds are mounted into the site.

## Disable

Stop Paper before moving bloom.jar outside plugins. Preserve plugins/Bloom and restore the menu from the printed before.tar backup. Stop the website with sudo docker stop bloom-web. Restore the original reviewer.py from the first timestamped bot backup and restart the user service. Remove the optional port forward when retiring the site. World builds and granted rewards are separate from the plugin files.
