const form = document.getElementById('register');
const msg = document.getElementById('msg');
const list = document.getElementById('names');
const find = document.getElementById('find');
const csrf = document.querySelector('meta[name=csrf-token]').content;

function render(names) {
  list.replaceChildren(...names.map(n => {
    const li = document.createElement('li');
    li.textContent = `${n.last}, ${n.first}`;
    return li;
  }));
  document.getElementById('count').textContent = names.length;
  applyFilter();
}

function applyFilter() {
  const q = find.value.trim().toLowerCase();
  for (const li of list.children) li.hidden = q && !li.textContent.toLowerCase().includes(q);
}

async function refresh() {
  const res = await fetch('/room/names');
  if (res.status === 404) return location.assign('/');
  render((await res.json()).names);
}

form.addEventListener('submit', async e => {
  e.preventDefault();
  const body = Object.fromEntries(new FormData(form));
  const res = await fetch('/room/register', {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
    body: JSON.stringify(body),
  });
  const data = await res.json();
  msg.className = res.ok ? 'ok' : 'error';
  msg.textContent = data.message || data.error;
  if (res.ok) form.reset();
});

find.addEventListener('input', applyFilter);
setInterval(refresh, 10000);
