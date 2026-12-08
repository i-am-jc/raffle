// Full-screen draw page. The winner is picked server-side (POST /draw); Reveal only animates it.
const panel = document.getElementById('panel');
const csrf = document.querySelector('meta[name=csrf-token]').content;
let state = null;
let drawing = false;
let shown = null;     // {id, round, name}: a pick awaiting Mark winner / Skip
let lastWinner = null; // name to keep on screen after confirming

function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'class') el.className = v;
    else el[k] = v;
  }
  el.append(...kids.flat().filter(k => k != null && k !== false));
  return el;
}

const wantedId = Number(new URLSearchParams(location.search).get('raffle')) || null;

async function api(method, path) {
  const res = await fetch('/admin/api' + path, {method, headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf}});
  const data = await res.json().catch(() => ({}));
  if (!res.ok) { alert(data.error || 'Request failed'); return null; }
  return data;
}

// Size the name so the longest scrambled string (~1.25x the real length) fits the width.
function fit(stage, text) {
  const chars = Math.max(8, Math.ceil(text.length * 1.25) + 1);
  const byWidth = (stage.clientWidth || window.innerWidth) / (chars * 0.62);
  stage.style.setProperty('--fs', Math.min(byWidth, window.innerHeight * 0.3) + 'px');
}

function toggleFullscreen() {
  if (document.fullscreenElement) document.exitFullscreen();
  else document.documentElement.requestFullscreen?.();
}

function currentRaffle() {
  return state.raffles.find(x => x.id === wantedId) || (wantedId ? null : state.raffles[0]) || null;
}

function render() {
  const r = currentRaffle();
  document.body.dataset.theme = r?.theme || 'classic';
  const bar = h('div', {class: 'bar'},
    h('a', {class: 'tool', href: '/admin/'}, '← Admin'),
    r ? h('span', {class: 'pill name'}, r.name) : null,
    r ? h('span', {class: 'pill'}, 'Code ', h('b', {}, r.code)) : null,
    r ? h('span', {class: 'pill'}, `${r.eligible} eligible`) : null,
    h('span', {class: 'spacer'}),
    h('button', {class: 'tool', onclick: toggleFullscreen}, '⛶ Full screen'));

  if (!r) {
    panel.replaceChildren(bar, h('div', {class: 'stage-wrap'},
      h('div', {class: 'stage idle', style: '--fs:5vw'}, 'No open raffle')), h('div'), h('div'));
    return;
  }

  const stage = h('div', {class: 'stage idle'}, 'Ready to draw');
  const round = h('div', {class: 'round'});
  const controls = h('div', {class: 'controls'});

  const showName = (name, cls = '') => { stage.className = 'stage ' + cls; fit(stage, name); stage.textContent = name; };

  const pending = (d) => {
    round.textContent = `Round ${d.round}`;
    controls.replaceChildren(
      h('button', {class: 'btn gold', onclick: async () => {
        const s = await api('POST', `/draw/${d.id}/confirm`);
        if (!s) return;
        state = s; shown = null; lastWinner = d.name; render();
      }}, `Mark winner`),
      h('button', {class: 'btn', onclick: async () => {
        const s = await api('POST', `/draw/${d.id}/discard`);
        if (!s) return;
        state = s; shown = null; lastWinner = null; render();
      }}, 'Skip'));
  };

  const drawBtn = h('button', {class: 'btn primary', disabled: r.eligible === 0 || drawing, onclick: start}, 'Draw winner');
  async function start() {
    if (drawing || drawBtn.disabled) return;
    const d = await api('POST', `/raffles/${r.id}/draw`);
    if (!d) return;
    drawing = true; shown = null; lastWinner = null;
    stage.className = 'stage'; fit(stage, d.name);
    round.textContent = `Round ${d.round}`;
    controls.replaceChildren(drawBtn); drawBtn.disabled = true;
    Reveal.run(stage, d.name, d.animation_seconds, () => {
      drawing = false; shown = {id: d.id, round: d.round, name: d.name};
      pending(shown);
    });
  }
  render.start = start;

  if (!shown && r.shown) shown = r.shown;
  if (shown) { showName(shown.name); pending(shown); }
  else {
    if (lastWinner) { showName(lastWinner, 'won'); round.textContent = '🎉 Winner'; }
    controls.replaceChildren(drawBtn);
  }

  const winners = r.entrants.filter(e => e.won_round).sort((a, b) => a.won_round - b.won_round);
  panel.replaceChildren(bar,
    h('div', {class: 'stage-wrap'}, round, stage),
    controls,
    h('div', {class: 'winners'}, winners.map(w => h('span', {class: 'chip'}, h('i', {}, `#${w.won_round}`), `${w.first} ${w.last}`))));
}

document.addEventListener('keydown', e => {
  if (e.target.matches('input, textarea')) return;
  if (e.key === 'f' || e.key === 'F') toggleFullscreen();
  else if ((e.key === ' ' || e.key === 'Enter') && !drawing && !shown && render.start) { e.preventDefault(); render.start(); }
});
window.addEventListener('resize', () => { if (!drawing && state) render(); });

(async () => {
  const res = await fetch('/admin/api/state');
  if (res.ok) { state = await res.json(); render(); } else panel.textContent = 'Sign in as an admin to use the draw screen.';
})();
