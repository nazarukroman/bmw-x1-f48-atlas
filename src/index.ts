const root = document.querySelector('#app')!;

async function mount() {
  if (new URLSearchParams(location.search).has('study')) {
    await import('./study');
    return;
  }
  const legacy = new URLSearchParams(location.hash.slice(1)).has('mode');
  const tag = legacy ? 'atlas-app' : 'atlas-exhibit';
  if (root.firstElementChild?.localName === tag) return;
  root.replaceChildren();
  if (legacy) await import('./main');
  else await import('./exhibit');
  const current = new URLSearchParams(location.hash.slice(1)).has('mode');
  if (current === legacy && !root.firstElementChild) root.append(document.createElement(tag));
}

function start() {
  void mount().catch(() => {
    const error = document.createElement('p');
    error.textContent = 'Не удалось загрузить атлас.';
    const button = document.createElement('button');
    button.textContent = 'Повторить загрузку';
    button.addEventListener('click', () => location.reload());
    root.replaceChildren(error, button);
  });
}

window.addEventListener('hashchange', start);
start();
