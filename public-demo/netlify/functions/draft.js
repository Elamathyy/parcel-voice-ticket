exports.handler = async function(event) {
  const reply = (statusCode, body) => ({statusCode, headers:{'Content-Type':'application/json','Cache-Control':'no-store'}, body:JSON.stringify(body)});
  if(event.httpMethod !== 'POST') return reply(405,{error:'Use POST.'});
  if((event.body || '').length > 5000) return reply(413,{error:'Request too large.'});
  let data;
  try { data = JSON.parse(event.body || '{}'); } catch { return reply(400,{error:'Invalid JSON.'}); }
  const text = typeof data.transcript === 'string' ? data.transcript.trim() : '';
  if(!text || text.length > 1200) return reply(400,{error:'Enter a transcript of up to 1200 characters.'});
  const patterns = {torn:/\b(torn|tear|ripped|rip)\b/i, crushed:/\b(crushed|crush|dented|squashed)\b/i, wet:/\b(wet|soaked|waterlogged)\b/i};
  const reported = Object.keys(patterns).filter(k=>patterns[k].test(text));
  const observed = Array.isArray(data.observed) ? [...new Set(data.observed.filter(k=>Object.hasOwn(patterns,k)))] : [];
  const reasons = ['A reviewer must confirm the draft.'];
  if(!observed.length) reasons.push('No visual damage has been confirmed.');
  if(reported.length && observed.length && (reported.some(k=>!observed.includes(k)) || observed.some(k=>!reported.includes(k)))) reasons.push('Reported and observed damage differ.');
  return reply(200,{summary:text.slice(0,500),reported,observed,priority:'unassigned',needs_human_review:true,reasons,method:'Rule-based demo'});
};
