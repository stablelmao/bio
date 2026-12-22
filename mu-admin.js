const $ = id => document.getElementById(id);
const accounts = {
  music:{endpoint:'/api/mu-admin', field:'tracks', login:'Aidan sign in', title:"Aidan's picks", help:"Manage site announcements, Minecraft, music picks and the comment wall.", noun:'song'},
  jaiden:{endpoint:'/api/st-admin', field:'picks', login:'Jaiden sign in', title:"Jaiden's picks", help:'Choose movies and tell everyone why you like them.', noun:'movie'},
  ryver:{endpoint:'/api/tv-admin', field:'picks', login:'Ryver sign in', title:"Ryver's picks", help:'Choose TV shows and tell everyone why you like them.', noun:'TV show'}
};
let account = 'music', selection = [], version = 0, activeSearch;
async function api(endpoint, data) {
  const response = await fetch(endpoint, data ? {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)
  } : {cache:'no-store'});
  const result = await response.json();
  if (!response.ok) throw Error(result.error || 'Request failed. Try again.');
  return result;
}
function row(item, index, selected) {
  const article = document.createElement('div');
  article.className = 'admin-item';
  const heading = document.createElement('div');
  heading.className = 'item-heading';
  const copy = document.createElement('div');
  copy.className = 'item-copy';
  const title = document.createElement('strong');
  title.textContent = item.title;
  const detail = document.createElement('small');
  detail.textContent = account === 'music' ? item.channel : (item.date || '').slice(0,4);
  copy.append(title, detail);
  const button = document.createElement('button');
  button.type = 'button'; button.textContent = selected ? '×' : '+';
  button.setAttribute('aria-label', (selected ? 'Remove ' : 'Add ') + item.title);
  button.onclick = () => {
    if (selected) selection.splice(index,1);
    else if (!selection.some(entry => String(entry.id) === String(item.id))) selection.push({...item, reason:item.reason || ''});
    render();
    $('status').textContent = selected ? 'Removed from your selection. Publish to save.' : 'Added to your selection. Publish to save.';
  };
  heading.append(copy, button); article.append(heading);
  if (selected && account !== 'music') {
    const label = document.createElement('label');
    label.className = 'reason-label'; label.htmlFor = 'reason-' + item.id;
    label.textContent = 'Why do you like this ' + accounts[account].noun + '?';
    const input = document.createElement('textarea');
    input.id = label.htmlFor; input.maxLength = 600; input.required = true; input.value = item.reason || '';
    input.placeholder = 'What makes it one of your favorites?';
    input.oninput = () => {item.reason = input.value;};
    article.append(label,input);
  }
  return article;
}
function render() {
  $('selected').replaceChildren(...selection.map((item,index) => row(item,index,true)));
  if (!selection.length) {
    const empty = document.createElement('p'); empty.className = 'empty';
    empty.textContent = 'No ' + accounts[account].noun + 's selected yet.'; $('selected').append(empty);
  }
}
async function showEditor(currentVersion) {
  const settings = accounts[account];
  const data = await api(settings.endpoint);
  if (currentVersion !== version) return;
  selection = data[settings.field]; render();
  $('login').hidden = true; $('editor').hidden = false;
  $('ownerTools').hidden = account !== 'music';
  if(account==='music')loadMC(currentVersion);
  $('passwordSettings').hidden = account === 'music';
  $('status').textContent = 'Search and add ' + settings.noun + 's, then publish your picks.';
}
async function chooseAccount(next) {
  activeSearch?.abort(); account = next; const currentVersion = ++version;
  const settings = accounts[account]; selection = [];
  selectPane(false); $('ownerTools').hidden = true;
  $('mcSettings').hidden=true; $('mcSettings').open=false; clearKey();
  $('login').hidden = false; $('editor').hidden = true; $('password').value = '';
  $('passwordSettings').hidden = true; $('passwordSettings').open = false;
  $('passwordForm').reset(); $('passwordStatus').textContent = '';
  $('loginTitle').textContent = settings.login; $('loginHelp').textContent = settings.help;
  $('editorTitle').textContent = settings.title; $('query').value = '';
  $('query').placeholder = 'Search for a ' + settings.noun;
  $('query').setAttribute('aria-label','Search for a ' + settings.noun);
  $('results').replaceChildren(); $('selected').replaceChildren(); $('loginStatus').textContent = '';
  for (const button of document.querySelectorAll('[data-account]')) button.setAttribute('aria-pressed',String(button.dataset.account === account));
  try {
    const session = await api(settings.endpoint + '?session=1');
    if (version === currentVersion && session.authenticated) await showEditor(currentVersion);
  } catch (error) { if (version === currentVersion) $('loginStatus').textContent = error.message; }
}
for (const button of document.querySelectorAll('[data-account]')) button.onclick = () => chooseAccount(button.dataset.account);
$('loginForm').onsubmit = async event => {
  event.preventDefault(); const currentVersion = version, settings = accounts[account];
  $('signIn').disabled = true; $('loginStatus').textContent = 'Signing in…';
  try {
    await api(settings.endpoint,{action:'login',password:$('password').value});
    if (version !== currentVersion) return;
    $('password').value = ''; await showEditor(currentVersion); $('loginStatus').textContent = '';
  } catch (error) { if (version === currentVersion) $('loginStatus').textContent = error.message; }
  finally { $('signIn').disabled = false; }
};
$('logout').onclick = async () => {
  const currentVersion = version;
  try { await api(accounts[account].endpoint,{action:'logout'}); if (version === currentVersion) await chooseAccount(account); }
  catch (error) { if (version === currentVersion) $('status').textContent = error.message; }
};
$('find').onsubmit = async event => {
  event.preventDefault(); activeSearch?.abort(); const controller = new AbortController(); activeSearch = controller;
  const currentVersion = version;
  $('status').textContent = 'Searching…'; $('results').replaceChildren();
  const endpoint = account === 'music' ? '/api/mu?mode=search&q=' : '/api/st?mode=search&type=' + (account === 'ryver' ? 'tv' : 'movie') + '&q=';
  try {
    const response = await fetch(endpoint + encodeURIComponent($('query').value.trim()),{signal:controller.signal});
    const data = await response.json();
    if (version !== currentVersion || controller.signal.aborted) return;
    if (!response.ok) throw Error(data.error || 'Search unavailable.');
    $('results').replaceChildren(...data.results.map((item,index) => row(item,index,false)));
    $('status').textContent = data.results.length ? 'Choose + to add a favorite.' : 'No results found.';
  } catch (error) { if (version === currentVersion && !controller.signal.aborted) $('status').textContent = error.message; }
};
$('publish').onclick = async () => {
  const currentVersion = version, settings = accounts[account];
  if (account !== 'music') {
    const missing = selection.find(item => !item.reason?.trim());
    if (missing) { $('status').textContent = 'Add a reason for ' + missing.title + ' first.'; $('reason-' + missing.id).focus(); return; }
  }
  $('publish').disabled = true; $('status').textContent = 'Publishing…';
  try {
    await api(settings.endpoint,{action:'save',[settings.field]:selection});
    if (version === currentVersion) $('status').textContent = 'Published! Everyone can see your picks now.';
  } catch (error) { if (version === currentVersion) $('status').textContent = error.message; }
  finally { $('publish').disabled = false; }
};
$('passwordForm').onsubmit = async event => {
  event.preventDefault();
  if (account === 'music') return;
  const currentVersion = version;
  if ($('newPassword').value !== $('confirmPassword').value) {
    $('passwordStatus').textContent = 'The new passwords do not match.';
    $('confirmPassword').focus();
    return;
  }
  $('changePassword').disabled = true;
  $('passwordStatus').textContent = 'Saving password…';
  try {
    await api(accounts[account].endpoint, {
      action:'change-password',
      currentPassword:$('currentPassword').value,
      newPassword:$('newPassword').value
    });
    if (version !== currentVersion) return;
    $('passwordForm').reset();
    $('passwordStatus').textContent = 'Password changed. Your other sessions have been signed out.';
  } catch (error) {
    if (version === currentVersion) $('passwordStatus').textContent = error.message;
  } finally { $('changePassword').disabled = false; }
};
let wallVersion = 0;
let wallCursor = null;

function selectPane(wall) {
  wallVersion++;
  $('picksPane').hidden = wall;
  $('wallPane').hidden = !wall;
  $('editPicks').setAttribute('aria-pressed', String(!wall));
  $('editWall').setAttribute('aria-pressed', String(wall));
  $('editorTitle').textContent = wall ? 'Comment wall' : accounts[account].title;
  if (wall) loadComments();
}
function commentEditor(comment) {
  const form = document.createElement('form');
  form.className = 'comment-editor';
  const label = document.createElement('label');
  label.textContent = comment.name + ' · ' + new Date(comment.createdAt).toLocaleString();
  const input = document.createElement('textarea');
  input.maxLength = 1000;
  input.required = true;
  input.value = comment.message;
  label.append(input);
  const save = document.createElement('button');
  save.textContent = 'Save edit';
  const remove = document.createElement('button');
  remove.type = 'button';
  remove.textContent = 'Delete';
  async function mutate(action) {
    confirmation.hidden = true;
    const generation = wallVersion;
    save.disabled = remove.disabled = input.disabled = true;
    try {
      const data = await api('/api/comments', { action, id:comment.id, createdAt:comment.createdAt, original:comment.message, message:input.value });
      if (generation !== wallVersion) return;
      if (action === 'delete') form.remove();
      else { comment = data.comment; input.value = comment.message; }
      $('moderationStatus').textContent = action === 'delete' ? 'Comment deleted.' : 'Edit saved.';
    } catch (error) { if (generation === wallVersion) $('moderationStatus').textContent = error.message; }
    finally { save.disabled = remove.disabled = input.disabled = false; }
  }
  form.onsubmit = event => { event.preventDefault(); mutate('edit'); };
  const confirmation = document.createElement('div');
  confirmation.hidden = true;
  confirmation.textContent = 'Delete this comment? ';
  const keep = document.createElement('button');
  keep.type = 'button';
  keep.textContent = 'Keep';
  keep.onclick = () => { confirmation.hidden = true; remove.focus(); };
  const yes = document.createElement('button');
  yes.type = 'button';
  yes.textContent = 'Delete comment';
  yes.onclick = () => mutate('delete');
  remove.onclick = () => { confirmation.hidden = false; keep.focus(); };
  confirmation.append(keep, yes);
  form.append(label, save, remove, confirmation);
  return form;
}
async function loadComments(older = false) {
  const generation = ++wallVersion;
  if (!older) { wallCursor = null; $('moderationList').replaceChildren(); }
  $('moreComments').hidden = true;
  $('moderationStatus').textContent = 'Loading comments…';
  try {
    const data = await api('/api/comments' + (older && wallCursor ? '?cursor=' + encodeURIComponent(wallCursor) : ''));
    if (generation !== wallVersion) return;
    $('moderationList').append(...data.comments.map(commentEditor));
    wallCursor = data.cursor;
    $('moderationStatus').textContent = $('moderationList').childElementCount ? '' : 'No comments yet.';
    $('moreComments').hidden = !data.hasMore || !wallCursor;
  } catch (error) {
    if (generation === wallVersion) { $('moderationStatus').textContent = error.message; $('moreComments').hidden = !wallCursor; }
  }
}
$('editWall').onclick = () => selectPane(true);
$('editPicks').onclick = () => selectPane(false);
$('refreshWall').onclick = () => loadComments();
$('moreComments').onclick = () => loadComments(true);
const requestedAccount = new URLSearchParams(location.search).get('account');
chooseAccount(Object.hasOwn(accounts, requestedAccount) ? requestedAccount : 'music');

function clearKey(){$('botToken').value='';$('pairOutput').hidden=true}
async function loadMC(v){
 $('mcSettings').hidden=false;
 try{
 const d=await api('/api/minecraft',{action:'settings'});
 if(v!==version)return;
 $('announcement').value=d.notice; $('noticePath').value=d.link;
 $('botInfo').textContent=d.ready?'Bot connected • '+d.channels.join(' + '):d.paired?'Bot paired. Waiting for a heartbeat.':'Pair the downstairs laptop to open applications.';
 $('pairBot').textContent=d.paired?'[ replace pairing key ]':'[ create pairing key ]';
 }catch(e){$('botInfo').textContent=e.message}
}
$('noticeForm').onsubmit=async e=>{
 e.preventDefault();
 try{await api('/api/minecraft',{action:'notice',notice:$('announcement').value.trim(),link:$('noticePath').value.trim()});
 $('noticeResult').textContent='Saved. Refresh a public page to see the change.'}catch(e){$('noticeResult').textContent=e.message}
};
$('pairBot').onclick=async()=>{
 if(!confirm('Create a new key? This disconnects any existing review bot until its key is updated.'))return;
 try{const r=await api('/api/minecraft',{action:'pair'});
 $('botToken').value=r.token;$('pairOutput').hidden=false;$('botToken').select();
 $('botInfo').textContent='Key created. Paste it into the setup prompt, then reload here to check the connection.';
 }catch(e){$('botInfo').textContent=e.message}
};
$('hideKey').onclick=clearKey;