const $ = id => document.getElementById(id);
let tickets = [], view = 'overview', selectedFile = null;
function el(tag, text, cls = '') {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function switchView(next) {
  view = next;
  $('overview').hidden = next !== 'overview';
  $('crumb').textContent = next === 'overview' ? 'Overview' : 'All tickets';
  $('queue-title').textContent = next === 'overview' ? 'Recent tickets' : 'All tickets';
  $('view-all').hidden = next === 'tickets';
  document.querySelectorAll('.nav').forEach(b => b.classList.toggle('active', b.dataset.view === next));
  $('search').value = '';
  render();
}
document.querySelectorAll('.nav').forEach(b => b.onclick = () => switchView(b.dataset.view));
$('view-all').onclick = () => switchView('tickets');
$('hero-upload').onclick = () => { $('upload-panel').scrollIntoView({behavior:'smooth'}); $('file').click(); };
function badge(text, cls) { return el('span', text, 'badge ' + cls); }
function openTicket(t) {
  const root = $('detail-content');
  root.replaceChildren(el('h2', 'Ticket #' + t.id), el('p', t.created_at + ' · ' + t.language, 'muted'),
    badge('Suggested priority: ' + t.priority, t.priority), el('p', t.summary));
  function block(title) {
    const section = el('section', undefined, 'detail-block');
    section.append(el('h3', title)); root.append(section); return section;
  }
  block('Damage indicators').append(el('p', 'Reported in speech: ' + ((t.reported_damage_types || []).join(', ') || 'None')));
  const visual = block('Visual evidence');
  visual.append(el('p', 'Detected: ' + ((t.detected_damage_types || []).join(', ') || 'None'), 'muted'));
  const grid = el('div', undefined, 'detail-grid');
  for (const frame of t.evidence || []) {
    const card = el('div', undefined, 'frame');
    const img = el('img'); img.src = frame.url; img.alt = 'Video frame at ' + frame.seconds + ' seconds';
    const labels = (frame.detections || []).map(d => d.label + ' ' + Math.round(d.confidence * 100) + '%').join(', ');
    card.append(img, el('p', frame.seconds + 's · ' + (labels || 'Sampled frame'))); grid.append(card);
  }
  if (!grid.childElementCount) visual.append(el('p', 'No video frames available.', 'muted'));
  else visual.append(grid);
  block('Transcript').append(el('p', t.transcript || 'No speech detected.'));
  const review = block('Human review');
  const ul = el('ul');
  (t.review_reasons || []).forEach(r => ul.append(el('li', r)));
  review.append(badge(t.needs_human_review ? 'Review required' : 'Reviewed', t.needs_human_review ? 'review' : 'medium'), ul, el('p', 'Generation: ' + t.generation +
    ' · Damage model: ' + t.damage_model, 'muted'));
  if (t.needs_human_review) {
    const form = el('form', undefined, 'review-form');
    const label = el('label', 'Confirmed priority');
    const select = el('select');
    for (const value of ['unassigned', 'low', 'medium', 'high']) {
      const option = el('option', value); option.value = value; select.append(option);
    }
    select.value = t.priority; label.append(select);
    const noteLabel = el('label', 'Review note');
    const note = el('textarea'); note.maxLength = 500; note.placeholder = 'Optional reviewer note'; noteLabel.append(note);
    const save = el('button', 'Mark reviewed', 'primary'); save.type = 'submit';
    const message = el('p', '', 'muted'); message.setAttribute('role', 'status');
    form.append(label, noteLabel, save, message);
    form.onsubmit = async event => {
      event.preventDefault(); save.disabled = true;
      try {
        const response = await fetch('/tickets/' + t.id + '/review', {method:'PATCH',
          headers:{'Content-Type':'application/json'}, body:JSON.stringify({priority:select.value,note:note.value})});
        if (!response.ok) throw new Error('Could not save review.');
        const updated = await response.json(); await refresh(); $('detail').close(); openTicket(updated);
      } catch (error) { message.textContent = error.message; save.disabled = false; }
    };
    review.append(form);
  } else if (t.human_review) {
    review.append(el('p', 'Reviewed ' + t.human_review.reviewed_at), el('p', t.human_review.note || 'No note recorded.'));
  }
  $('detail').showModal();
}
$('close').onclick = () => $('detail').close();
$('detail').addEventListener('click', e => { if (e.target === $('detail')) $('detail').close(); });
function render() {
  $('total').textContent = tickets.length;
  $('nav-count').textContent = tickets.length;
  $('review').textContent = tickets.filter(t => t.needs_human_review).length;
  $('detected').textContent = tickets.filter(t => (t.detected_damage_types || []).length).length;
  const q = $('search').value.trim().toLowerCase();
  let rows = tickets.filter(t => [t.id, t.summary, ...(t.damage_types || [])].join(' ').toLowerCase().includes(q));
  if (view === 'overview' && !q) rows = rows.slice(0, 5);
  const list = $('ticket-list'); list.replaceChildren();
  if (!rows.length) {
    list.append(el('p', q ? 'No tickets match your search.' : 'No tickets yet. Upload a complaint to start the review queue.', 'empty'));
    return;
  }
  rows.forEach(t => {
    const row = el('button', undefined, 'ticket-row'); row.type = 'button';
    const copy = el('span', undefined, 'row-copy');
    copy.append(el('strong', 'Ticket #' + t.id + ' · ' + t.summary.slice(0, 85)),
      el('small', t.created_at + ' · ' + ((t.damage_types || []).join(', ') || 'No damage types')));
    row.append(copy, badge(t.priority, t.priority), badge(t.needs_human_review ? 'Review' : 'Reviewed',
      t.needs_human_review ? 'review' : 'medium'));
    row.onclick = () => openTicket(t); list.append(row);
  });
}
$('search').oninput = render;
async function refresh() {
  const response = await fetch('/tickets');
  if (!response.ok) throw new Error('Could not load tickets.');
  tickets = await response.json(); render();
}
async function health() {
  try {
    const response = await fetch('/health'); const h = await response.json();
    for (const [id, ready] of [['llm', h.ollama_ready], ['vision', h.damage_model_configured]]) {
      $(id + '-state').textContent = ready ? 'Ready' : 'Not configured';
      $(id + '-dot').classList.toggle('ready', ready);
    }
  } catch (_) {
    $('llm-state').textContent = $('vision-state').textContent = 'Unavailable';
  }
}
function selectFile(file) {
  selectedFile = file || null;
  $('file-name').textContent = selectedFile ? selectedFile.name : 'Choose a file or drop it here';
}
$('file').onchange = () => selectFile($('file').files[0]);
const zone = $('dropzone');
['dragenter','dragover'].forEach(name => zone.addEventListener(name, e => {e.preventDefault(); zone.classList.add('drag');}));
['dragleave','drop'].forEach(name => zone.addEventListener(name, e => {e.preventDefault(); zone.classList.remove('drag');}));
zone.addEventListener('drop', e => selectFile(e.dataTransfer.files[0]));
$('upload-form').noValidate = true;
$('upload-form').onsubmit = async e => {
  e.preventDefault();
  const status = $('status'); status.className = '';
  if (!selectedFile) {status.textContent = 'Choose a file first.'; return;}
  if (selectedFile.size > 25 * 1024 * 1024) {status.textContent = 'File exceeds 25 MB.'; status.className = 'error'; return;}
  $('send').disabled = true; status.textContent = 'Processing locally. The first transcription may download the speech model…';
  try {
    const data = new FormData(); data.append('file', selectedFile);
    const response = await fetch('/tickets', {method:'POST', body:data});
    const result = await response.json();
    if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Processing failed.');
    status.textContent = 'Ticket #' + result.id + ' created for review.';
    $('upload-form').reset(); selectFile(null); await refresh(); openTicket(result);
  } catch (error) {status.textContent = error.message; status.className = 'error';}
  finally {$('send').disabled = false;}
};
refresh().catch(e => {$('ticket-list').replaceChildren(el('p', e.message, 'empty'));});
health();
