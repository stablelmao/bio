const playing = document.querySelector('#playing');
const slot = document.querySelector('#game-slot');
let selected;
const previews = {
  snake: ['▪','▪','▪','●'], mines: ['1','2','⚑','✹'], four: ['●','○','●','○'],
  '2048': ['2','4','8','16'], lights: ['●','○','○','●'], memory: ['✦','?','✦','?'],
  slide: ['1','2','3',''], flood: ['◆','●','▲','■'], three: ['×','○','','×']
};
document.querySelectorAll('.game-card').forEach(card => {
  for (const value of previews[card.dataset.game]) {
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
    frame.src = '/games/play#' + card.dataset.game;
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
