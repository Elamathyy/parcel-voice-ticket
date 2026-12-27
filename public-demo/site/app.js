const examples = {
  torn: 'The parcel arrived with a torn outer package and the item is exposed.',
  wet: 'The delivery box was wet when it arrived and the contents may be affected.',
  crushed: 'The box was crushed on one side and the item inside looks damaged.'
};
const transcript = document.querySelector('#transcript');
const result = document.querySelector('#result');
const error = document.querySelector('#error');
const checks = [...document.querySelectorAll('fieldset input')];
document.querySelectorAll('[data-example]').forEach(button => button.onclick = () => {
  const type = button.dataset.example;
  transcript.value = examples[type];
  checks.forEach(c => c.checked = c.value === type);
  error.textContent = '';
});
function node(tag, text, cls) {
  const e = document.createElement(tag);
  if(text) e.textContent = text;
  if(cls) e.className = cls;
  return e;
}
document.querySelector('#generate').onclick = async function() {
  error.textContent = '';
  if(!transcript.value.trim()) { error.textContent = 'Enter a fictional transcript first.'; return; }
  this.disabled = true;
  try {
    const response = await fetch('/api/draft', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({
      transcript:transcript.value, observed:checks.filter(c=>c.checked).map(c=>c.value)
    })});
    const draft = await response.json();
    if(!response.ok) throw new Error(draft.error || 'Unable to create draft.');
    result.replaceChildren(node('span','Human review required','tag'),node('p',draft.summary));
    for(const [label,value] of [['Reported damage',draft.reported.join(', ') || 'None identified'],['Observed damage',draft.observed.join(', ') || 'None confirmed'],['Review notes',draft.reasons.join(' ')]]) {
      const d=node('div',null,'detail'); d.append(node('b',label),node('span',value)); result.append(d);
    }
    const d=node('div',null,'detail'); d.append(node('b','Reviewer priority'));
    const select=node('select'); ['unassigned','low','medium','high'].forEach(v=>{const o=node('option',v);o.value=v;select.append(o);});
    const save=node('button','Save review in this session','primary');
    const status=node('p','');
    save.onclick=()=>{sessionStorage.setItem('parcel-review',JSON.stringify({...draft,priority:select.value}));status.textContent='Review saved in this browser session.';};
    d.append(select,save,status);result.append(d);
  } catch(e) {error.textContent=e.message || 'Request failed. Try again.';}
  finally {this.disabled=false;}
};
