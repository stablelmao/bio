const query = document.querySelector('#query');
const genre = document.querySelector('#genre');
const grid = document.querySelector('.game-library');
const section = document.querySelector('#playing');
const slot = document.querySelector('#game-slot');
const count = document.querySelector('#count');
const more = document.querySelector('#moreTitles');
const views = [...document.querySelectorAll('[data-view]')];
const batchSize = 48;
let catalog = [], matches = [], shown = 0, view = 'all', recent = [], selectedId;
try {
  const saved = JSON.parse(localStorage.getItem('ga-recent') || '[]');
  if (Array.isArray(saved)) recent = saved;
} catch {}
function label(tag) {
  return tag === 'rpg' ? 'RPG' : tag.replace(/(^|-)(\w)/g, (_, prefix, letter) => (prefix ? ' ' : '') + letter.toUpperCase());
}
function openGame(game) {
  if (!game.player) return;
  selectedId = game.id;
  document.querySelector('#active-title').textContent = game.title;
  const frame = document.createElement('iframe');
  frame.title = game.title;
  frame.setAttribute('sandbox', 'allow-scripts');
  frame.src = '/games/players/' + game.player;
  slot.replaceChildren(frame);
  section.hidden = false;
  recent = [game.id, ...recent.filter(id => id !== game.id)].slice(0, 30);
  try { localStorage.setItem('ga-recent', JSON.stringify(recent)); } catch {}
  if (view === 'recent') filter();
  section.scrollIntoView({block: 'start'});
  frame.focus();
}
function card(game) {
  const item = document.createElement(game.player ? 'button' : 'article');
  item.className = 'game-card';
  item.dataset.id = game.id;
  if (game.player) {
    item.type = 'button';
    item.onclick = () => openGame(game);
    item.setAttribute('aria-label', 'Play ' + game.title);
  }
  const cover = document.createElement('span');
  cover.className = 'cover';
  cover.setAttribute('aria-hidden','true');
  if (game.hasCover) {
    cover.style.backgroundImage = 'url(/games/covers/' + Math.floor(game.index / 48) + '.webp)';
    cover.style.backgroundPosition = (game.index % 6 * 20) + '% ' + (Math.floor(game.index % 48 / 6) * 100 / 7) + '%';
  } else cover.textContent = game.title;
  const name = document.createElement('strong');
  name.textContent = game.title;
  const info = document.createElement('small');
  info.textContent = game.player ? 'Play · ' + (game.genres.map(label)[0] || 'Game') : 'Ad-free playback unverified';
  item.append(cover, name, info);
  return item;
}
function appendBatch() {
  const next = matches.slice(shown, shown + batchSize);
  grid.append(...next.map(card));
  shown += next.length;
  more.hidden = shown >= matches.length;
}
function filter() {
  const term = query.value.trim().toLowerCase();
  matches = catalog.filter(game => (!genre.value || game.genres.includes(genre.value)) &&
    game.title.toLowerCase().includes(term) &&
    (view === 'all' || (view === 'playable' && game.player) || (view === 'recent' && recent.includes(game.id))));
  if (view === 'recent') matches.sort((a,b) => recent.indexOf(a.id) - recent.indexOf(b.id));
  grid.replaceChildren();
  shown = 0;
  count.textContent = matches.length ? matches.length + (matches.length === 1 ? ' game' : ' games') :
    view === 'recent' && !recent.length ? 'Games you open will appear here.' : 'No games match.';
  appendBatch();
}
views.forEach(button => button.onclick = () => {
  view = button.dataset.view;
  views.forEach(option => option.setAttribute('aria-pressed', String(button === option)));
  document.querySelector('#shelf-title').textContent = button.textContent;
  filter();
});
document.querySelector('#close-game').onclick = () => {
  slot.replaceChildren();
  section.hidden = true;
  (grid.querySelector('[data-id="' + selectedId + '"]') || query).focus();
};
query.addEventListener('input',filter);
query.form.onsubmit = event => { event.preventDefault(); filter(); };
genre.onchange = filter;
more.onclick = appendBatch;
async function loadCatalog() {
  const response = await fetch('/games/catalog.json?v=2');
  if (!response.ok) throw Error('Catalog unavailable');
  catalog = (await response.json()).map((game,index) => ({...game, index, hasCover: game.cover !== false}));
  catalog.sort((a,b) => Number(!!b.player) - Number(!!a.player) || a.title.localeCompare(b.title, 'en', {numeric:true}));
  const tags = [...new Set(catalog.flatMap(game => game.genres))].sort();
  tags.forEach(tag => genre.add(new Option(label(tag), tag)));
  recent = [...new Set(recent.map(old => catalog.find(game => game.player === old)?.id || old))].filter(id => catalog.some(g => g.id === id && g.player));
  filter();
}
loadCatalog().catch(() => { count.textContent = 'The catalog couldn’t load. Refresh to try again.'; });
