const app = document.getElementById('app');
const csrf = document.querySelector('meta[name=csrf-token]').content;
let state = null;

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

async function api(method, path, body) {
  const res = await fetch('/admin/api' + path, {
    method,
    headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
    body: body && JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) { alert(data.error || 'Request failed'); return null; }
  return data;
}

async function act(method, path, body) {
  const data = await api(method, path, body);
  if (data) { state = data; render(); }
  return data;
}

const similarNote = e => e.similar.length
  ? h('div', {class: 'similar'}, '⚠ similar to ' + e.similar.map(s => `${s.name} (${s.score}%)`).join(', '))
  : null;

function nameRow(e) {
  const edit = () => {
    const first = prompt('First name', e.first); if (first == null) return;
    const last = prompt('Last name', e.last); if (last == null) return;
    act('PUT', `/entrants/${e.id}`, {first, last});
  };
  return h('li', {},
    h('span', {}, `${e.last}, ${e.first}`, e.won_round ? h('span', {class: 'badge'}, `won #${e.won_round}`) : null),
    similarNote(e),
    h('span', {class: 'actions'},
      h('button', {class: 'link', onclick: edit}, 'edit'),
      h('button', {class: 'link', onclick: () => confirm(`Delete ${e.first} ${e.last}?`) && act('DELETE', `/entrants/${e.id}`)}, 'delete')));
}

function pendingRow(e) {
  return h('li', {},
    h('span', {}, `${e.last}, ${e.first}`), similarNote(e),
    h('span', {class: 'actions'},
      h('button', {class: 'primary', onclick: () => act('POST', `/entrants/${e.id}/approve`)}, 'Approve'),
      h('button', {onclick: () => act('POST', `/entrants/${e.id}/reject`)}, 'Reject')));
}

function rafflePanel(r) {
  if (!r) {
    const name = h('input', {placeholder: 'Raffle name (optional)'});
    return h('section', {}, h('h2', {}, 'Raffle'), h('div', {class: 'register'}, name,
      h('button', {class: 'primary', onclick: () => act('POST', '/raffle', {name: name.value})}, 'Start a raffle')));
  }
  const secs = h('input', {type: 'number', min: 2, max: 30, step: 1, value: r.animation_seconds});
  return h('section', {},
    h('h2', {}, r.name),
    h('div', {class: 'code'}, r.code), h('p', {class: 'muted'}, 'Share this code to join'),
    h('div', {class: 'register'},
      h('label', {}, 'Animation seconds ', secs),
      h('button', {onclick: () => act('POST', '/raffle/settings', {animation_seconds: secs.value})}, 'Set'),
      h('button', {onclick: () => confirm('Close this raffle?') && act('POST', '/raffle/close')}, 'Close raffle')),
    h('div', {class: 'themes'}, h('span', {class: 'muted'}, 'Draw screen theme '),
      state.themes.map(t => h('button', {
        class: t.id === r.theme ? 'primary' : '', title: t.label,
        style: `border-left:1.2em solid ${t.colors[0]};border-right:1.2em solid ${t.colors[1]}`,
        onclick: () => act('POST', '/raffle/theme', {theme: t.id}),
      }, t.label))));
}

function drawPanel(r) {
  if (!r) return null;
  return h('section', {}, h('h2', {}, `Draw (${r.eligible} eligible)`),
    h('a', {class: 'button primary big', href: '/admin/draw'}, 'Open draw screen'),
    h('p', {class: 'muted'}, 'Full-screen page for projecting the draw.'));
}

function addPanel() {
  const first = h('input', {placeholder: 'First name'}), last = h('input', {placeholder: 'Last name'});
  const submit = async () => {
    if (await act('POST', '/entrants', {first: first.value, last: last.value})) { first.value = last.value = ''; first.focus(); }
  };
  last.addEventListener('keydown', e => e.key === 'Enter' && submit());
  return h('section', {}, h('h2', {}, 'Add a name'),
    h('div', {class: 'register'}, first, last, h('button', {class: 'primary', onclick: submit}, 'Add')));
}

function usersPanel() {
  const role = (u, r) => act('POST', '/users/role', {email: u.email, role: r});
  return h('section', {}, h('h2', {}, 'Signed-in users'),
    h('ul', {class: 'plain'}, state.users.map(u => h('li', {},
      h('span', {}, `${u.name || ''} <${u.email}> `, h('span', {class: 'badge'}, u.super ? 'super-admin' : u.status === 'revoked' ? 'revoked' : u.role)),
      u.super ? null : h('span', {class: 'actions'},
        u.role === 'admin' && u.status === 'active'
          ? h('button', {onclick: () => role(u, 'user')}, 'Remove admin')
          : h('button', {class: 'primary', onclick: () => role(u, 'admin')}, 'Make admin'),
        u.status !== 'revoked' ? h('button', {onclick: () => role(u, 'revoked')}, 'Revoke') : null)))));
}

function render() {
  const r = state.raffle;
  const pending = r ? r.entrants.filter(e => e.status === 'pending') : [];
  const approved = r ? r.entrants.filter(e => e.status === 'approved') : [];
  app.replaceChildren(
    rafflePanel(r), drawPanel(r),
    pending.length ? h('section', {}, h('h2', {}, `Pending approval (${pending.length})`), h('ul', {class: 'plain'}, pending.map(pendingRow))) : null,
    r ? addPanel() : null,
    r ? h('section', {}, h('h2', {}, `Names (${approved.length})`), h('ul', {class: 'plain'}, approved.map(nameRow))) : null,
    usersPanel(),
    h('section', {}, h('h2', {}, 'Past winners'), h('ul', {class: 'plain'},
      state.winners.map(w => h('li', {}, `${w.first_name} ${w.last_name} `, h('span', {class: 'muted'}, `${w.raffle} · ${w.day} · #${w.round}`))))));
}

async function poll() {
  const res = await fetch('/admin/api/state');
  if (res.ok) { state = await res.json(); render(); }
}

poll();
setInterval(() => { if (!document.activeElement?.matches('input')) poll(); }, 8000);
