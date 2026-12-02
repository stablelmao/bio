const playing = document.querySelector('#playing');
const slot = document.querySelector('#game-slot');
let selected;
const previews = {
  snake: ['▪','▪','▪','●'], mines: ['1','2','⚑','✹'], four: ['●','○','●','○'],
  '2048': ['2','4','8','16'], lights: ['●','○','○','●'], memory: ['✦','?','✦','?'],
  slide: ['1','2','3',''], flood: ['◆','●','▲','■'], three: ['×','○','','×']
};
const cards = [...document.querySelectorAll('.game-card')];
cards.forEach(card => {
  for (const value of previews[card.dataset.game] || []) {
    const tile = document.createElement('i');
    tile.textContent = value;
    card.firstElementChild.append(tile);
  }
  card.onclick = () => {
    selected = card;
    const title = card.querySelector('strong').textContent;
    document.querySelector('#active-title').textContent = title;
    const frame = document.createElement('iframe');
    frame.title = title;
    frame.setAttribute('sandbox','allow-scripts');
    frame.src = card.dataset.source === 'galxy' ? '/games/galxy/' + card.dataset.game : '/games/play#' + card.dataset.game;
    remember(card.dataset.game);
    slot.replaceChildren(frame);
    playing.hidden = false;
    playing.scrollIntoView({block:'start'});
    frame.focus();
  };
});
document.querySelector('#close-game').onclick = () => {
  slot.replaceChildren();
  playing.hidden = true;
  selected.focus();
};

const query = document.querySelector('#query');
const categories = [...document.querySelectorAll('[data-view]')];
const shelf = document.querySelector('.game-library');
const empty = document.querySelector('#empty');
let view = 'all';
let recent = [];
try {
  const saved = JSON.parse(localStorage.getItem('ga-recent') || '[]');
  if (Array.isArray(saved)) recent = saved.filter(id => cards.some(c => c.dataset.game === id));
} catch {}
function remember(id) {
  recent = [id,...recent.filter(old => old !== id)].slice(0,30);
  try { localStorage.setItem('ga-recent',JSON.stringify(recent)); } catch {}
  if (view === 'recent') filterCards();
}
function filterCards() {
  const term = query.value.trim().toLowerCase();
  const ordered = view === 'recent' ? [...cards].sort((a,b) => recent.indexOf(a.dataset.game)-recent.indexOf(b.dataset.game)) : cards;
  let shown = 0;
  for (const card of ordered) {
    const {game,source,genre} = card.dataset;
    const matchesView = view === 'all' || view === source || view === genre || (view === 'recent' && recent.includes(game));
    card.hidden = !(matchesView && card.textContent.toLowerCase().includes(term));
    shelf.append(card);
    if (!card.hidden) shown++;
  }
  empty.hidden = shown > 0;
  empty.textContent = view === 'recent' && !recent.length ? 'Games you open will appear here.' : 'No games match this search.';
}
for (const category of categories) {
  category.onclick = () => {
    view = category.dataset.view;
    categories.forEach(button => button.setAttribute('aria-pressed',String(button === category)));
    document.querySelector('#shelf-title').textContent = category.textContent;
    filterCards();
  };
}
query.addEventListener('input',filterCards);
query.form.onsubmit = event => {event.preventDefault(); filterCards();};
