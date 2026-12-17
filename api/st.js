const { Readable } = require('node:stream');
module.exports = async (req, res) => {
  res.setHeader('Access-Control-Allow-Origin', 'https://aidan.im');
  const mode = String(req.query.mode || 'search');
  const type = req.query.type || 'movie';
  const id = String(req.query.id || '');
  const season = String(req.query.season ?? '');
  const episode = String(req.query.episode ?? '');
  if (!['movie', 'tv'].includes(type)) return res.status(400).json({error:'Invalid media type.'});
  if (['player', 'seasons', 'episodes'].includes(mode) && !/^[1-9]\d{0,9}$/.test(id)) {
    return res.status(400).json({error:'Invalid title ID.'});
  }
  if (mode === 'episodes' || (mode === 'player' && type === 'tv')) {
    if (!/^\d{1,4}$/.test(season)) return res.status(400).json({error:'Invalid season.'});
  }
  if (mode === 'player') {
    if (type === 'tv' && !/^[1-9]\d{0,4}$/.test(episode)) return res.status(400).json({error:'Invalid episode.'});
    const path = type === 'tv' ? `tv/${id}/${season}/${episode}` : `movie/${id}`;
    res.setHeader('Cache-Control','no-store');
    return res.status(200).json({url:'https://edu.aidan.im/__player/embed/' + path});
  }
  if (mode === 'image') {
    const path = String(req.query.path || '');
    if (!/^\/[A-Za-z0-9_-]+\.(jpg|png|webp)$/.test(path)) return res.status(400).end();
    try {
      const upstream = await fetch('https://image.tmdb.org/t/p/w342'+path,{signal:AbortSignal.timeout(12000)});
      if (!upstream.ok || !(upstream.headers.get('content-type')||'').startsWith('image/')) return res.status(502).end();
      res.setHeader('Content-Type',upstream.headers.get('content-type')); res.setHeader('Cache-Control','public, max-age=86400');
      return Readable.fromWeb(upstream.body).on('error',()=>res.destroy()).pipe(res);
    } catch {return res.status(502).end();}
  }
  if (!['search','seasons','episodes'].includes(mode)) return res.status(400).json({error:'Unknown request.'});
  const key = process.env.TMDB_API_KEY;
  if (!key) return res.status(503).json({error:'TMDB is not configured.'});
  const q = String(req.query.q || '').trim().slice(0,100);
  let path = q ? `search/${type}` : `${type}/popular`;
  const collection = String(req.query.collection || 'popular');
  if (mode === 'search' && !q) {
    if (collection === 'rated') path = type + '/top_rated';
    else if (collection === 'new' || collection === 'genre') path = 'discover/' + type;
    else if (collection !== 'popular') return res.status(400).json({error:'Unknown collection.'});
  }
  if (mode === 'seasons') path = `tv/${id}`;
  if (mode === 'episodes') path = `tv/${id}/season/${season}`;
  const u = new URL('https://api.themoviedb.org/3/' + path);
  if (mode === 'search' && q) {
    u.searchParams.set('query',q);
    u.searchParams.set('include_adult','false');
  }
  if (mode === 'search') {
    const page = Number(req.query.page || 1);
    if (!Number.isInteger(page) || page < 1 || page > 500) return res.status(400).json({error:'Invalid page.'});
    u.searchParams.set('page', page);
    u.searchParams.set('include_adult', 'false');
    if (!q && collection === 'genre') {
      const genre = String(req.query.genre || '');
      if (!/^\d{1,5}$/.test(genre)) return res.status(400).json({error:'Choose a genre.'});
      u.searchParams.set('with_genres', genre);
    }
    if (!q && collection === 'new') {
      const date = type === 'movie' ? 'primary_release_date' : 'first_air_date';
      const today = new Date();
      u.searchParams.set(date + '.lte', today.toISOString().slice(0,10));
      today.setUTCDate(today.getUTCDate() - 90);
      u.searchParams.set(date + '.gte', today.toISOString().slice(0,10));
      u.searchParams.set('sort_by', 'popularity.desc');
    }
  }
  const headers = {accept:'application/json'};
  if (key.startsWith('eyJ')) headers.Authorization = `Bearer ${key}`; else u.searchParams.set('api_key',key);
  try {
    const upstream = await fetch(u,{headers,signal:AbortSignal.timeout(12000)});
    if (!upstream.ok) return res.status(502).json({error:`TMDB returned HTTP ${upstream.status}.`});
    const data = await upstream.json();
    if (mode === 'seasons') {
      const seasons = (data.seasons || []).filter(s => s.episode_count > 0)
        .map(s => ({number:s.season_number, name:s.name}));
      return res.status(200).json({seasons});
    }
    if (mode === 'episodes') {
      const episodes = (data.episodes || []).map(e => ({number:e.episode_number, name:e.name}));
      return res.status(200).json({episodes});
    }
    return res.status(200).json({pages:Math.min(data.total_pages || 1, 500),results:(data.results||[]).slice(0,20).map(m=>({id:m.id,title:m.title || m.name,overview:m.overview,date:m.release_date || m.first_air_date,poster:m.poster_path,rating:m.vote_average}))});
  } catch {return res.status(502).json({error:'Could not reach TMDB.'});}
};
