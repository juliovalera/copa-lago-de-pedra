(() => {
  function banner(item, close) {
    const box = document.createElement('aside');
    box.className = 'copa-notice';
    const title = document.createElement('h2');
    title.textContent = item.title || 'Título do aviso';
    const message = document.createElement('div');
    const body = item.body || 'Sua mensagem aparecerá aqui.';
    let offset = 0;
    for (const match of body.matchAll(/\*\*([^*\n]+)\*\*|\[([^\]\r\n]+)\]\(([^)]*)\)/gu)) {
      message.append(body.slice(offset, match.index));
      offset = match.index + match[0].length;
      if (match[1]) {
        const strong = document.createElement('strong');
        strong.textContent = match[1];
        message.append(strong);
      } else {
        try {
          const url = new URL(match[3]);
          if (url.protocol !== 'https:' || url.username || url.password) throw Error();
          const a = document.createElement('a');
          a.href = url.href;
          a.rel = 'noopener noreferrer';
          a.target = '_blank';
          a.textContent = match[2];
          message.append(a);
        } catch { message.append(match[0]); }
      }
    }
    message.append(body.slice(offset));
    box.append(title, message);
    if (close) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = '×';
      button.setAttribute('aria-label','Fechar aviso '+item.title);
      button.onclick = close;
      box.append(button);
    }
    return box;
  }

  const form = document.querySelector('#notice-editor');
  if (form) {
    const body = form.elements.body;
    function preview() {
      document.querySelector('#notice-preview').replaceChildren(banner({
        title: form.elements.title.value, body: body.value
      }));
    }
    function insert(link) {
      const selected = body.value.slice(body.selectionStart, body.selectionEnd);
      const label = selected || prompt(link ? 'Texto do link' : 'Trecho em negrito');
      if (!label) return;
      let value = '**'+label+'**';
      if (link) {
        const url = prompt('Endereço do link (HTTPS)', 'https://');
        if (!url) return;
        try {
          const parsed = new URL(url);
          if (!/^https:\/\//i.test(url) || parsed.username || parsed.password) throw Error();
          value = '['+label+']('+parsed.href.replaceAll(')', '%29')+')';
        } catch { alert('Informe um endereço HTTPS válido.'); return; }
      }
      if (body.value.length + value.length - selected.length > body.maxLength) {
        alert('O texto ultrapassa o limite da mensagem.'); return;
      }
      body.setRangeText(value,body.selectionStart,body.selectionEnd,'end');
      body.focus();
      preview();
    }
    document.querySelector('#bold').onclick = () => insert(false);
    document.querySelector('#link').onclick = () => insert(true);
    form.addEventListener('input',preview);
    preview();
    return;
  }

  const header = document.querySelector('.topbar');
  if (!header) return;
  const area = document.createElement('div');
  area.className = 'copa-notices';
  header.after(area);
  const closed = new Set();
  let timer, previous;
  function refresh() {
    clearTimeout(timer);
    const now = Date.now();
    const active = (window.COPA_DATA?.notices || []).filter(n => n.expires*1000 > now);
    document.documentElement.toggleAttribute('data-notices', active.length > 0);
    if (active.length) {
      timer = setTimeout(refresh, Math.min(2147483647, ...active.map(n => n.expires*1000-now)));
    }
    const visible = active.filter(n => {
      const key = 'copa-notice-'+n.id+'-'+n.revision;
      try { if (localStorage.getItem(key)) return false; } catch {}
      return !closed.has(key);
    });
    const snapshot = JSON.stringify(visible);
    if (previous === snapshot) return;
    previous = snapshot;
    area.replaceChildren(...visible.map(n => banner(n, () => {
      const key = 'copa-notice-'+n.id+'-'+n.revision;
      closed.add(key);
      try { localStorage.setItem(key,'1'); } catch {}
      refresh();
    })));
  }
  window.addEventListener('copa-data',refresh);
  window.addEventListener('pageshow',refresh);
  document.addEventListener('visibilitychange',refresh);
  refresh();
})();
