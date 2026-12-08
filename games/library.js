const query = document.querySelector('#query');
const genre = document.querySelector('#genre');
const grid = document.querySelector('#catalog-results');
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
  if (tag === 'other') return 'More games';
  return tag === 'rpg' ? 'RPG' : tag.replace(/(^|-)(\w)/g, (_, prefix, letter) => (prefix ? ' ' : '') + letter.toUpperCase());
}
function openGame(game) {
  selectedId = game.id;
  document.querySelector('#active-title').textContent = game.title;
  const frame = document.createElement('iframe');
  frame.title = game.title;
  frame.dataset.layout = ({'2048': 'board', flappy: 'board', dino: 'runner', xx142: 'landscape'})[game.player] || 'landscape';
  frame.setAttribute('sandbox', game.player ? 'allow-scripts' : 'allow-scripts allow-same-origin allow-pointer-lock');
  frame.allowFullscreen = true;
  frame.src = game.player ? '/games/players/' + game.player
    : 'https://galxy.it.com/books/gmes/' + encodeURIComponent(game.id) + '/' + encodeURIComponent(game.entry || 'index.html');
  slot.replaceChildren(frame);
  section.hidden = false;
  recent = [game.id, ...recent.filter(id => id !== game.id)].slice(0, 30);
  try { localStorage.setItem('ga-recent', JSON.stringify(recent)); } catch {}
  if (view === 'recent') filter();
  section.scrollIntoView({block: 'start'});
  frame.focus();
}
window.addEventListener('message', event => {
  const frame = slot.querySelector('iframe[data-layout="board"]');
  if (!frame || event.source !== frame.contentWindow || event.data?.type !== 'game-content-height') return;
  const height = event.data.height;
  if (Number.isFinite(height) && height > 0 && height <= 4096) frame.style.height = height + 'px';
});
function card(game) {
  const item = document.createElement('button');
  item.className = 'game-card';
  item.dataset.id = game.id;
  item.type = 'button';
  item.onclick = () => openGame(game);
  item.setAttribute('aria-label', 'Play ' + game.title);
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
  info.textContent = ['Play', ...game.genres.slice(0, 2).map(label)].filter(Boolean).join(' · ');
  item.append(cover, name);
  if (info.textContent) item.append(info);
  return item;
}
function appendBatch() {
  const next = matches.slice(shown, shown + batchSize);
  grid.append(...next.map(card));
  shown += next.length;
  more.hidden = shown >= matches.length;
}
function renderShelves(games) {
  const shelves = new Map();
  for (const game of games) {
    const tag = game.genres[0] || 'other';
    if (!shelves.has(tag)) shelves.set(tag, []);
    shelves.get(tag).push(game);
  }
  const ordered = [...shelves].sort(([a], [b]) => {
    if (a === 'other') return 1;
    if (b === 'other') return -1;
    return label(a).localeCompare(label(b));
  });
  for (const [tag, titles] of ordered) {
    const shelf = document.createElement('section');
    const header = document.createElement('div');
    header.className = 'shelf-heading';
    const heading = document.createElement('h3');
    heading.textContent = label(tag);
    header.append(heading);
    if (titles.length > 4) {
      const browse = document.createElement('button');
      browse.type = 'button';
      browse.textContent = 'View all';
      browse.setAttribute('aria-label', 'View all ' + label(tag));
      browse.onclick = () => {
        genre.value = tag;
        filter();
        const title = document.querySelector('#shelf-title');
        title.focus();
      };
      header.append(browse);
    }
    const cards = document.createElement('div');
    cards.className = 'game-library';
    cards.append(...titles.slice(0, 4).map(card));
    shelf.append(header, cards);
    grid.append(shelf);
  }
}
function filter() {
  const term = query.value.trim().toLowerCase();
  matches = catalog.filter(game => (!genre.value || game.genres.includes(genre.value) || (genre.value === 'other' && !game.genres.length)) &&
    game.title.toLowerCase().includes(term) &&
    (view !== 'recent' || recent.includes(game.id)));
  if (view === 'recent') matches.sort((a,b) => recent.indexOf(a.id) - recent.indexOf(b.id));
  grid.replaceChildren();
  shown = 0;
  count.textContent = matches.length ? matches.length + (matches.length === 1 ? ' game' : ' games') :
    view === 'recent' && !recent.length ? 'Games you open will appear here.' : 'No games match.';
  const grouped = view === 'all' && !term && !genre.value;
  document.querySelector('#shelf-title').textContent = genre.value && view === 'all'
    ? label(genre.value) : views.find(button => button.dataset.view === view).textContent;
  grid.className = grouped ? 'genre-shelves' : 'game-library';
  more.hidden = true;
  if (grouped) renderShelves(matches);
  else appendBatch();
}
views.forEach(button => button.onclick = () => {
  view = button.dataset.view;
  views.forEach(option => option.setAttribute('aria-pressed', String(button === option)));
  query.value = '';
  genre.value = '';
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
  const response = await fetch('/games/catalog.json?v=4');
  if (!response.ok) throw Error('Catalog unavailable');
  catalog = (await response.json()).map((game,index) => ({...game, index, hasCover: game.cover !== false}));
  catalog.sort((a,b) => a.title.localeCompare(b.title, 'en', {numeric:true}));
  const tags = [...new Set(catalog.flatMap(game => game.genres))].sort();
  if (catalog.some(game => !game.genres.length)) tags.push('other');
  tags.forEach(tag => genre.add(new Option(label(tag), tag)));
  recent = [...new Set(recent.map(old => catalog.find(game => game.player === old)?.id || old))].filter(id => catalog.some(g => g.id === id));
  filter();
}
loadCatalog().catch(() => { count.textContent = 'The catalog couldn’t load. Refresh to try again.'; });
