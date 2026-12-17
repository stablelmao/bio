import test from 'node:test';
import assert from 'node:assert/strict';
import proxy, { filterWrapper } from '../cloudflare/player-proxy.mjs';

const wrapper = `<iframe id="pf" data-api="/embed/va_src.php"></iframe>
<script>window.frameElement.hasAttribute("sandbox");document.domain=document.domain;location='/asb.html'</script>
<script>const ad_slot='ad';window.open('ad');localStorage.shown_at=1;</script>
<script>fetch('/embed/va_src.php');window.parent.postMessage({type:'PLAYER_EVENT'},'*');</script>`;

test('proxy removes the recognized popup bundle and sandbox check, preserving playback and events', () => {
  const html = filterWrapper(wrapper);
  assert.doesNotMatch(html, /window\.open|document\.domain|ad_slot/);
  assert.match(html, /fetch\('\/embed\/va_src\.php'\)/);
  assert.match(html, /PLAYER_EVENT/);
  assert.throws(() => filterWrapper(wrapper.replace('shown_at', 'changed')), /wrapper changed/);
  assert.throws(() => filterWrapper('<script>window.open("ad")</script>'), /Unrecognized/);
});

test('proxy only fetches fixed movie/TV wrapper paths and enforces popup restrictions in its response', async t => {
  const calls = [];
  t.mock.method(globalThis, 'fetch', async request => { calls.push(request); return new Response(wrapper, {headers:{'Content-Type':'text/html'}}); });
  for (const path of ['/__player/embed/movie/10331?startAt=90', '/__player/embed/tv/1399/0/1']) {
    const response = await proxy.fetch(new Request('https://edu.aidan.im' + path));
    assert.equal(response.status, 200);
    const csp = response.headers.get('Content-Security-Policy');
    assert.match(csp, /sandbox .*allow-scripts/);
    assert.doesNotMatch(csp, /allow-popups|allow-top-navigation/);
    assert.equal(response.headers.get('Cache-Control'), 'private, no-store');
  }
  assert.equal(calls[0].url, 'https://edu.aidan.im/embed/movie/10331?startAt=90');
  assert.equal(calls[1].url, 'https://edu.aidan.im/embed/tv/1399/0/1');
  for (const url of ['https://edu.aidan.im/__player/?url=https://example.com', 'https://edu.aidan.im/__player/embed/va_src.php', 'https://aidan.im/__player/embed/movie/1']) assert.equal((await proxy.fetch(new Request(url))).status, 404);
  assert.equal(calls.length, 2);
});
