(() => {
  const review = document.querySelector('#score-review');
  document.querySelectorAll('.game-form').forEach(form => {
    const a = form.elements.score_a, b = form.elements.score_b, date = form.elements.played_at;
    if (!a || !b || !date) return;
    const tools = form.querySelector('.score-tools');
    const names = [...form.querySelectorAll('.score-name')].map(el => el.textContent);
    const summary = form.querySelector('.score-summary');
    const swap = form.querySelector('.swap-score');
    const update = () => {
      const removing = !!form.elements.reason && !a.value && !b.value;
      a.required = b.required = date.required = !removing;
      date.setCustomValidity(!removing && !date.value ? 'Preencha a data do jogo antes de salvar.' : '');
      const ready = !!a.value && !!b.value && a.validity.valid && b.validity.valid;
      const x = a.valueAsNumber, y = b.valueAsNumber;
      swap.disabled = !ready || x === y;
      summary.textContent = !ready ? (removing ? 'Ao confirmar, você removerá o resultado.' : '')
        : x === y ? 'Partida empatada em '+x+' × '+y+'.'
        : 'Vitória de '+names[x > y ? 0 : 1]+' por '+Math.max(x,y)+' a '+Math.min(x,y)+'.';
      [a,b].forEach((input,i) => input.closest('label').classList.toggle('winning',ready && (i ? y > x : x > y)));
      return removing;
    };
    tools.hidden = false;
    swap.addEventListener('click', () => {
      [a.value, b.value] = [b.value, a.value];
      update();
    });
    form.addEventListener('input', update);
    form.addEventListener('change', update);
    let confirmed = false;
    form.addEventListener('submit', event => {
      if (confirmed) return;
      event.preventDefault();
      const removing = update();
      if (!form.reportValidity()) return;
      const meta = form.closest('article').querySelector('.game-meta span').textContent;
      const scores = removing ? [a.defaultValue,b.defaultValue] : [a.value,b.value];
      const day = (removing ? date.defaultValue : date.value).split('-').reverse().join('/');
      const submit = () => {
        confirmed = true;
        try { form.requestSubmit(); } finally { confirmed = false; }
      };
      const title = removing ? 'Remover este resultado?' : 'Confira o resultado';
      if (!review?.showModal) {
        if (window.confirm([title,meta,names[0]+' '+scores.join(' × ')+' '+names[1],summary.textContent,day].join('\n'))) submit();
        return;
      }
      review.querySelector('h2').textContent = title;
      review.querySelector('#review-game').textContent = meta;
      review.querySelectorAll('.score-pair > div').forEach((el,i) => {
        el.querySelector('span').textContent = names[i];
        el.querySelector('strong').textContent = scores[i];
      });
      review.querySelector('#review-outcome').textContent = summary.textContent;
      review.querySelector('#review-date').textContent = 'Data do jogo • '+(day || 'Sem data');
      review.querySelector('.button-outline-dark').onclick = () => { review.close(); a.focus(); };
      const accept = review.querySelector('.button-primary');
      accept.textContent = removing ? 'Confirmar remoção' : 'Confirmar resultado';
      accept.onclick = () => {
        if (!review.open) return;
        review.close();
        submit();
      };
      review.showModal();
    });
    update();
  });
  const turn = document.querySelector('#turn');
  const round = document.querySelector('#round');
  if (turn && round) {
    const syncRounds = () => {
      for (const option of round.options) option.hidden = option.disabled = !!option.value && !!turn.value && (Number(option.value) <= 25 ? 1 : 2) !== Number(turn.value);
      if (round.selectedOptions[0]?.disabled) round.value = '';
    };
    turn.addEventListener('change', syncRounds);
    syncRounds();
  }
  const player = document.querySelector('#player');
  const opponent = document.querySelector('#opponent');
  if (!player || !opponent) return;
  const sync = () => {
    for (const [select, peer] of [[player, opponent], [opponent, player]]) {
      for (const option of select.options) option.disabled = !!option.value && option.value === peer.value;
    }
  };
  player.addEventListener('change', sync);
  opponent.addEventListener('change', sync);
  sync();
})();
