"""Test Crafty locally without changing the Minecraft whitelist."""
import asyncio, getpass, json, os, tempfile
from pathlib import Path
import aiohttp
from reviewer import CraftyError, console_command

async def main():
    path=Path.home()/'.aidan-review'/'settings.json'
    original=path.read_bytes()
    config=json.loads(original)
    root=Path(config['root'])
    if not isinstance(json.loads((root/'whitelist.json').read_text()),list):
        raise SystemExit('Check the configured whitelist.json.')
    print('Whitelist directory:',root)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
        for attempt in range(3):
            server=config.get('server_id') or root.name
            print('Testing whitelist list on Crafty server',server)
            try:
                await console_command(session,config,'whitelist list')
            except CraftyError as e:
                print(e)
                if attempt==2:break
                sid=input('Correct server ID from Crafty, or Enter to keep current: ').strip()
                token=getpass.getpass('Replacement Crafty API token (hidden), or Enter to keep current: ').strip()
                if not sid and not token:break
                if sid:config['server_id']=sid
                if token:config['crafty']=token
                continue
            except Exception as e:
                raise SystemExit('Local connection check failed: '+type(e).__name__) from None
            print('Crafty accepted the request. Check the Minecraft console for the whitelist list output.')
            if attempt:
                if input('Did it appear on the correct server? [y/N] ').lower()!='y':
                    raise SystemExit('Settings unchanged.')
                if path.read_bytes()!=original:raise SystemExit('Settings changed. Run again.')
                with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,delete=False) as f:
                    json.dump(config,f)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(f.name,path)
                print('Verified settings saved.')
            return
    raise SystemExit('Crafty check failed. Settings unchanged.')

if __name__=='__main__':asyncio.run(main())
