const HOST = 'edu.aidan.im';
const PREFIX = '/__player';
const SANDBOX = 'allow-scripts allow-same-origin allow-forms allow-presentation';
const LIMIT = 512 * 1024;

export function filterWrapper(html) {
  if (!/<iframe\b[^>]*\bid="pf"/.test(html)) throw Error('Unrecognized player wrapper');
  let ads = 0;
  let checks = 0;
  const filtered = html.replace(/<script\b[^>]*>([\s\S]*?)<\/script\s*>/gi, (tag, body) => {
    if (body.includes('window.frameElement.hasAttribute("sandbox")') && body.includes('document.domain=document.domain') && body.includes('/asb.html')) {
      checks++;
      return '';
    }
    if (body.includes('ad_slot') && body.includes('window.open') && body.includes('shown_at')) {
      ads++;
      return '';
    }
    return tag;
  });
  // Stop rather than silently serving ads if the provider changes its wrapper.
  if (ads !== 1 || checks !== 1) throw Error('Player wrapper changed');
  return filtered;
}

async function boundedText(response) {
  const reader = response.body.getReader();
  const chunks = [];
  let size = 0;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > LIMIT) { await reader.cancel(); throw Error('Player wrapper too large'); }
    chunks.push(value);
  }
  const bytes = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.byteLength; }
  return new TextDecoder().decode(bytes);
}

export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (url.hostname !== HOST || request.method !== 'GET') return new Response('Not found', { status: 404 });
    if (url.pathname === PREFIX + '/test') {
      const path = url.searchParams.has('tv') ? 'tv/1399/1/1' : 'movie/10331';
      return new Response(`<!doctype html><meta name="robots" content="noindex"><meta name="viewport" content="width=device-width"><title>Player proxy test</title><style>body{background:#170917;color:#eee;font:16px system-ui;margin:24px}a{color:#e7a3cf}iframe{width:min(100%,1100px);aspect-ratio:16/9;border:0;display:block;margin-top:20px}</style><h1>Player proxy test</h1><p><a href="?">Movie</a> · <a href="?tv">TV episode</a></p><iframe title="Test player" src="${PREFIX}/embed/${path}" sandbox="${SANDBOX}" allow="autoplay; fullscreen; encrypted-media; picture-in-picture" allowfullscreen referrerpolicy="origin"></iframe>`, { headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'Content-Security-Policy': "frame-ancestors 'none'" } });
    }
    const path = url.pathname.slice(PREFIX.length);
    if (!url.pathname.startsWith(PREFIX + '/') || !/^\/embed\/(?:movie\/[1-9]\d{0,9}|tv\/[1-9]\d{0,9}\/\d{1,4}\/[1-9]\d{0,4})$/.test(path)) return new Response('Not found', { status: 404 });
    const upstreamUrl = new URL('https://' + HOST + path);
    for (const key of ['startAt', 'autoplay', 'ds_lang']) {
      const value = url.searchParams.get(key);
      if (value && /^[A-Za-z0-9,._-]{1,40}$/.test(value)) upstreamUrl.searchParams.set(key, value);
    }
    try {
      const upstream = await fetch(new Request(upstreamUrl, {
        headers: { 'Accept': 'text/html', 'Referer': 'https://aidan.im/', 'Cookie': request.headers.get('Cookie') || '', 'User-Agent': request.headers.get('User-Agent') || 'PlayerProxy' },
        redirect: 'manual', signal: AbortSignal.timeout(15000)
      }));
      if (!upstream.ok || !upstream.headers.get('Content-Type')?.includes('text/html')) throw Error('Player upstream unavailable');
      const html = filterWrapper(await boundedText(upstream));
      const headers = new Headers(upstream.headers);
      for (const key of ['Content-Length', 'Content-Encoding', 'ETag', 'Last-Modified', 'X-Frame-Options']) headers.delete(key);
      headers.set('Cache-Control', 'private, no-store');
      headers.set('Content-Security-Policy', `frame-ancestors https://aidan.im https://*.aidan.im; sandbox ${SANDBOX}`);
      headers.set('X-Content-Type-Options', 'nosniff');
      headers.set('X-Player-Proxy', 'filtered-v1');
      return new Response(html, { headers });
    } catch (error) {
      console.error(JSON.stringify({ event: 'player_proxy_failed', reason: error.message }));
      return new Response('The protected player is temporarily unavailable.', { status: 502, headers: { 'Content-Type': 'text/plain', 'Cache-Control': 'no-store' } });
    }
  }
};
