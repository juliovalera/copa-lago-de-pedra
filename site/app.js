// Seasonal decoration uses Brasilia dates, independently of the device timezone.
(() => {
  const header=document.querySelector('.topbar');
  if(!header)return;
  const banner=document.createElement('aside');
  banner.className='season-banner';banner.hidden=true;banner.setAttribute('aria-label','Mensagem de festas');
  header.after(banner);
  const calendar=new Intl.DateTimeFormat('en-US',{timeZone:'America/Sao_Paulo',year:'numeric',month:'numeric',day:'numeric'});
  let timer,displayed='',dismissed='';
  function updateSeason() {
    clearTimeout(timer);
    if(document.hidden)return;
    const now=new Date(),parts=Object.fromEntries(calendar.formatToParts(now).map(p=>[p.type,p.value]));
    const year=Number(parts.year),month=Number(parts.month),day=Number(parts.day);
    const phase=month===12?(day<=25?'christmas':'countdown'):month===1&&day===1?'newyear':'';
    const season=String(month===1?year-1:year),key='copa-festive-dismissed';
    try {dismissed=localStorage.getItem(key)||dismissed;}catch{}
    const visible=phase && dismissed!==season;
    banner.hidden=!visible;
    if(visible) {
      const identity=season+phase;
      if(displayed!==identity) {
        displayed=identity;banner.dataset.phase=phase;
        const title=phase==='christmas'?'Boas festas!':phase==='countdown'?`Contagem regressiva para ${year+1}`:`Feliz ${year}!`;
        const message=phase==='christmas'?'Que não faltem amizade e bons encontros nesta época de Natal.':phase==='countdown'?'Para a virada, pelo horário de Brasília.':'Um novo ano de amizade, saúde e bons jogos para todos!';
        banner.innerHTML=`<div class="season-art" aria-hidden="true">${phase==='christmas'?'<span class="season-tree">🎄</span>':phase==='newyear'?'<span class="season-confetti">✦ · ✧ · ✦</span>':'<span>✦</span>'}</div><div class="season-copy"><strong>${title}</strong><p>${message}</p>${phase==='countdown'?'<p class="season-countdown" role="timer" aria-live="off"></p>':''}</div><button type="button" class="season-close" aria-label="Fechar mensagem de festas até a próxima temporada">×</button>`;
        banner.querySelector('button').addEventListener('click',()=>{
          dismissed=season;try{localStorage.setItem(key,season);}catch{}
          banner.hidden=true;header.querySelector('a')?.focus();updateSeason();
        });
      }
      if(phase==='countdown') {
        const remaining=Math.max(0,Math.floor((new Date(`${year+1}-01-01T00:00:00-03:00`)-now)/1000));
        const days=Math.floor(remaining/86400),hours=Math.floor(remaining%86400/3600),minutes=Math.floor(remaining%3600/60),seconds=remaining%60;
        banner.querySelector('.season-countdown').textContent=`${days}d · ${String(hours).padStart(2,'0')}h · ${String(minutes).padStart(2,'0')}min · ${String(seconds).padStart(2,'0')}s`;
      }
    }
    timer=setTimeout(updateSeason,visible&&phase==='countdown'?1000:60000);
  }
  document.addEventListener('visibilitychange',updateSeason);
  updateSeason();
})();

(() => {
  'use strict';
  let data = window.COPA_DATA;
  const $ = (selector) => document.querySelector(selector);
  const escape = (value) => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const normalize = (value) => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const percentage = p => p.played ? p.points / (p.played * 3) * 100 : null;
  const formatPercentage = p => percentage(p) === null ? '—' : percentage(p).toLocaleString('pt-BR', {maximumFractionDigits:1}) + '%';
  const formatGameDate = value => value ? new Date(`${value}T12:00:00`).toLocaleDateString('pt-BR') : '';
  const initials = name => name.split(/\s+/).slice(0,2).map(n => n[0]).join('');
  const signed = value => value > 0 ? '+' + value : String(value);
  const favoriteKey = 'copa-lago-de-pedra-favorites-v2';
  const textSizeKey = 'copa-lago-de-pedra-text-size';
  const textScales = [1, 1.12, 1.25];
  let textSize = 0;
  try {
    const storedSize = Number(localStorage.getItem(textSizeKey));
    if (Number.isInteger(storedSize) && storedSize >= 0 && storedSize < textScales.length) textSize = storedSize;
  } catch {}
  function applyTextSize() {
    document.documentElement.style.setProperty('--text-zoom', textScales[textSize]);
    $('#decrease-text').disabled = textSize === 0;
    $('#increase-text').disabled = textSize === textScales.length - 1;
  }
  applyTextSize();
  $('#decrease-text').addEventListener('click', () => {
    if (textSize === 0) return;
    textSize--;
    try { localStorage.setItem(textSizeKey, textSize); } catch {}
    applyTextSize();
    toast(`Texto reduzido para ${Math.round(textScales[textSize] * 100)}%.`);
  });
  $('#increase-text').addEventListener('click', () => {
    if (textSize === textScales.length - 1) return;
    textSize++;
    try { localStorage.setItem(textSizeKey, textSize); } catch {}
    applyTextSize();
    toast(`Texto aumentado para ${Math.round(textScales[textSize] * 100)}%.`);
  });
  let saved = [];
  try {
    const stored = localStorage.getItem(favoriteKey);
    if (stored !== null) {
      const value = JSON.parse(stored);
      if (Array.isArray(value)) saved = value.filter(v => typeof v === 'string');
    } else {
      const legacy = JSON.parse(localStorage.getItem('copa-lago-de-pedra-favorites') || '[]');
      if (Array.isArray(legacy)) saved = data.players.filter(p => legacy.includes(p.name)).map(p => p.id);
      localStorage.setItem(favoriteKey, JSON.stringify(saved));
    }
  } catch {}
  const favorites = new Set(saved);
  let filter = 'all';
  let dialogPlayer = null;
  let toastTimer;
  let players = data.players;
  function renderSummary() {
  const leader = [...players].sort((a,b) => a.position-b.position)[0] || {name:'Sem participantes ativos',points:0};
  const scorers = [...players].sort((a,b) => b.goalsFor-a.goalsFor || a.position-b.position);
  const bestScorers = scorers.filter(p => p.goalsFor === (scorers[0]?.goalsFor || 0));
  $('#competition-players').textContent = players.length;
  $('#competition-games').textContent = data.games.length;
  const gamesPerPlayer=players.map(p=>data.games.filter(g=>g.a===p.name || g.b===p.name).length);
  const minGames=gamesPerPlayer.length?Math.min(...gamesPerPlayer):0;
  const maxGames=gamesPerPlayer.length?Math.max(...gamesPerPlayer):0;
  const playerGameLabel=minGames===maxGames?String(minGames):`${minGames} a ${maxGames}`;
  $('#competition-rounds').textContent=`50 rodadas · ${playerGameLabel} ${maxGames===1?'partida':'partidas'} por jogador(a)`;
  $('#import-date').textContent = data.source === 'SQLite'
    ? 'Classificação baseada nos resultados registrados'
    : 'Dados importados em ' + new Date(data.importedAt).toLocaleDateString('pt-BR');
  $('#summary').innerHTML = [
    ['PARTICIPANTES', players.length, `${players.filter(p => p.played > 0).length} já entraram em jogo`, '◉', false],
    ['NA LIDERANÇA', leader.name, `${leader.points} pontos · classificação recalculada`, '⚑', true],
    ['ARTILHEIRO', bestScorers.length > 1 ? `${bestScorers.length} empatados` : (bestScorers[0]?.name.split(' ')[0] || '—'), `${(scorers[0]?.goalsFor || 0)} gols · placares registrados`, '◎', true],
    ['PONTOS DISTRIBUÍDOS', data.totals.points, '3 por vitória · 1 por empate', '↗', false]
  ].map(([label,value,sub,symbol,name]) => `<article class="stat"><span class="stat-label">${label}</span><span class="stat-symbol" aria-hidden="true">${symbol}</span><strong class="stat-value${name?' name':''}">${escape(value)}</strong><span class="stat-sub">${escape(sub)}</span></article>`).join('');
  }
  renderSummary();

  function toast(text) {
    $('#toast').textContent = text;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { $('#toast').textContent = ''; }, 3500);
  }
  function toggleFavorite(p) {
    if (favorites.has(p.id)) favorites.delete(p.id); else favorites.add(p.id);
    try { localStorage.setItem(favoriteKey, JSON.stringify([...favorites])); }
    catch { toast('Favoritos disponíveis apenas enquanto esta página estiver aberta.'); }
    renderRanking();
    if (dialogPlayer) renderProfile(dialogPlayer);
  }
  function currentPlayers() {
    const query = normalize($('#search').value.trim());
    const list = players.filter(p => normalize(p.name).includes(query) && (filter !== 'favorites' || favorites.has(p.id)) && (filter !== 'played' || p.played > 0));
    const sort = $('#sort').value;
    return list.sort((a,b) => {
      if (sort === 'name') return a.name.localeCompare(b.name,'pt-BR');
      if (sort === 'percentage') return (percentage(b) ?? -1) - (percentage(a) ?? -1) || a.position-b.position;
      return sort === 'position' ? a.position-b.position : b[sort]-a[sort] || a.position-b.position;
    });
  }
  function renderRanking() {
    const list = currentPlayers();
    $('#result-count').textContent = `${list.length} de ${players.length} botonistas`;
    $('#ranking-body').innerHTML = list.map(p => {
      const differenceIssue = data.issues.some(i => i.cell === `K${p.sourceRow}`);
      const flag = '<span class="flag" aria-label="Valor a conferir" title="Valor a conferir; veja o perfil">*</span>';
      return `<tr><td><span class="rank ${p.position===1?'first':p.position<=3?'top':''}">${p.position}</span></td><td><button class="player-button" data-player="${p.id}" aria-label="Ver perfil de ${escape(p.name)}"><span class="avatar" aria-hidden="true">${escape(initials(p.name))}</span><span class="player-name">${escape(p.name)}</span></button></td><td>${p.points}</td><td>${p.played}</td><td>${p.wins}</td><td>${p.draws}</td><td>${p.losses}</td><td>${p.goalsFor}</td><td>${p.goalsAgainst}</td><td>${signed(p.goalDifference)}${differenceIssue?flag:''}</td><td class="percent">${formatPercentage(p)}<span class="percent-bar" aria-hidden="true"><i style="width:${Math.min(100,Math.max(0,percentage(p) || 0))}%"></i></span></td><td><button class="fav" data-favorite="${p.id}" aria-pressed="${favorites.has(p.id)}" aria-label="${favorites.has(p.id)?'Remover':'Adicionar'} ${escape(p.name)} ${favorites.has(p.id)?'dos':'aos'} favoritos">${favorites.has(p.id)?'★':'☆'}</button></td></tr>`;
    }).join('');
    $('#empty').hidden = list.length > 0;
    $('.table-wrap').hidden = list.length === 0;
    $('#empty-message').textContent = filter === 'favorites' ? 'Marque a estrela ao lado de um nome na lista de todos, ou ajuste a busca.' : 'Tente outro nome ou remova os filtros da busca.';
  }
  $('#search').addEventListener('input', renderRanking);
  $('#sort').addEventListener('change', renderRanking);
  $('.chips').addEventListener('click', event => {
    const button = event.target.closest('[data-filter]');
    if (!button) return;
    filter = button.dataset.filter;
    document.querySelectorAll('[data-filter]').forEach(b => { b.classList.toggle('active', b === button); b.setAttribute('aria-pressed', String(b === button)); });
    renderRanking();
  });
  $('#clear-filters').addEventListener('click', () => { $('#search').value=''; $('[data-filter="all"]').click(); $('#search').focus(); });
  $('#ranking-body').addEventListener('click', event => {
    const favorite = event.target.closest('[data-favorite]');
    const profile = event.target.closest('[data-player]');
    if (favorite) {
      const id = favorite.dataset.favorite;
      toggleFavorite(players.find(p => p.id === id));
      (document.querySelector(`[data-favorite="${id}"]`) || $('[data-filter="favorites"]')).focus();
    }
    if (profile) openProfile(players.find(p => p.id === profile.dataset.player));
  });

  function renderProfile(p) {
    const issues = data.issues.filter(i => i.player === p.name);
    const fields = [['Pontos',p.points],['Jogos',p.played],['Aproveitamento',formatPercentage(p)],['Vitórias',p.wins],['Empates',p.draws],['Derrotas',p.losses],['Gols marcados',p.goalsFor],['Gols sofridos',p.goalsAgainst],['Saldo de gols',signed(p.goalDifference)]];
    $('#player-content').innerHTML = `<h2 id="player-title">${escape(p.name)}</h2><p class="player-subtitle">${p.position}º na classificação · ${p.played ? `${p.played} jogos registrados` : 'Ainda sem jogos registrados'}</p><div class="player-stats">${fields.map(([name,value]) => `<div class="player-stat"><strong>${escape(value)}</strong><span>${name}</span></div>`).join('')}</div>${issues.length?`<div class="profile-warning"><strong>Valores a conferir</strong>${issues.map(i => `<p>${escape(i.message)}</p>`).join('')}</div>`:''}<p class="player-subtitle">${p.history.length ? `${p.history.length} posições registradas no histórico.` : 'Ainda não há resultados com data para exibir a evolução.'}</p><div class="dialog-actions"><button class="primary" id="profile-favorite" aria-pressed="${favorites.has(p.id)}">${favorites.has(p.id)?'★ Remover favorito':'☆ Adicionar favorito'}</button><button class="secondary" id="profile-games">Ver jogos</button><button class="secondary" id="profile-history">Ver evolução</button><button class="secondary" id="profile-pending">Quem falta enfrentar?</button></div>`;
    $('#profile-favorite').addEventListener('click', () => { toggleFavorite(p); $('#profile-favorite').focus(); });
    $('#profile-games').addEventListener('click', () => { $('#game-player').value=p.name; $('#game-opponent').value=''; syncGamePlayers(); $('#game-turn').value=''; syncGameRounds(); $('#game-round').value=''; $('#game-status').value=''; $('#game-date').value=''; gamePage=1; renderGames(); $('#player-dialog').close(); location.hash='jogos'; });
    $('#profile-pending').addEventListener('click', () => renderPendingOpponents(p));
    $('#profile-history').addEventListener('click', () => { $('#history-player').value = p.id; renderHistory(); $('#player-dialog').close(); location.hash = 'evolucao'; });
  }
  function renderPendingOpponents(p) {
    $('#player-content').innerHTML = `<h2 id="player-title">Quem falta enfrentar?</h2><p class="pending-player">${escape(p.name)}</p><p>Esta lista considera partidas sem resultado registrado. Se você já jogou, confira se o placar foi informado.</p><div class="pending-turns" role="group" aria-label="Filtrar por turno"><button class="secondary" data-pending-turn="" aria-pressed="true">Todos</button><button class="secondary" data-pending-turn="1" aria-pressed="false">1º turno</button><button class="secondary" data-pending-turn="2" aria-pressed="false">2º turno — returno</button></div><p id="pending-summary" role="status" aria-live="polite"></p><ul id="pending-opponents" class="pending-opponents"></ul><button class="secondary" id="share-pending">Compartilhar no WhatsApp</button><button class="secondary" id="pending-back">Voltar ao perfil</button>`;
    const pending = data.games.filter(g => g.status === 'pending' && (g.a === p.name || g.b === p.name));
    let selectedTurn='';
    const render = turn => {
      selectedTurn=turn;
      const games = pending.filter(g => !turn || String(g.turn) === turn);
      $('#share-pending').disabled=games.length===0;
      const opponents = new Map();
      for (const game of games) {
        const name = game.a === p.name ? game.b : game.a;
        if (!opponents.has(name)) opponents.set(name, new Set());
        opponents.get(name).add(Number(game.turn));
      }
      $('#pending-summary').textContent = games.length
        ? `${games.length === 1 ? 'Falta 1 partida' : `Faltam ${games.length} partidas`} contra ${opponents.size} ${opponents.size === 1 ? 'adversário' : 'adversários'}${turn ? ` no ${turn}º turno` : ''}.`
        : turn ? 'Nenhuma partida pendente neste turno.' : 'Todos os seus jogos têm resultado registrado!';
      $('#pending-opponents').innerHTML = [...opponents].sort(([a],[b])=>a.localeCompare(b,'pt-BR')).map(([name, turns]) => `<li><strong>${escape(name)}</strong><span>${[...turns].sort().map(t=>t === 1 ? '1º turno' : '2º turno — returno').join(' e ')}</span></li>`).join('');
      document.querySelectorAll('[data-pending-turn]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.pendingTurn === turn)));
    };
    document.querySelectorAll('[data-pending-turn]').forEach(button=>button.addEventListener('click',()=>render(button.dataset.pendingTurn)));
    $('#share-pending').addEventListener('click',()=>sharePendingOpponents(p,pending,selectedTurn));
    $('#pending-back').addEventListener('click',()=>{renderProfile(p);$('#profile-pending').focus();});
    render('');
    $('#player-dialog').scrollTop = 0;
    $('[data-pending-turn]').focus();
  }
  function openProfile(p) { dialogPlayer=p; renderProfile(p); $('#player-dialog').showModal(); }
  $('#close-dialog').addEventListener('click', () => $('#player-dialog').close());
  $('#player-dialog').addEventListener('close', () => { dialogPlayer=null; });
  $('#player-dialog').addEventListener('click', event => {
    if (event.target === $('#player-dialog')) { const rect = event.target.getBoundingClientRect(); if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) event.target.close(); }
  });

  const historyPlaceholder = '<option value="">Selecione um botonista</option>';
  $('#history-player').innerHTML = historyPlaceholder + [...players].sort((a,b)=>a.name.localeCompare(b.name,'pt-BR')).map(p => `<option value="${p.id}">${escape(p.name)}</option>`).join('');

  // Only valid, completed matches from the active public competition count.
  function statisticsGames() {
    return data.games.filter(g => g.status === 'played' && Number.isInteger(g.scoreA) && Number.isInteger(g.scoreB) && g.scoreA >= 0 && g.scoreB >= 0);
  }
  const statNumber = value => value.toLocaleString('pt-BR', {maximumFractionDigits: 2});
  const statMean = (total, count) => count ? statNumber(total / count) : '—';
  function playerNumbers(p, games) {
    const matches=games.filter(g=>g.a===p.name || g.b===p.name);
    let goals=0, conceded=0, wins=0, draws=0, clean=0;
    const scores=new Map();
    matches.forEach(g=>{
      const a=g.a===p.name ? g.scoreA : g.scoreB, b=g.a===p.name ? g.scoreB : g.scoreA;
      goals+=a; conceded+=b; wins+=a>b?1:0; draws+=a===b?1:0; clean+=b===0?1:0;
      const key=`${a} × ${b}`; scores.set(key,(scores.get(key)||0)+1);
    });
    return {matches, goals, conceded, wins, draws, clean, scores};
  }
  function commonScores(scores) {
    if (!scores.size) return 'Ainda sem placares registrados.';
    const max=Math.max(...scores.values());
    const tied=[...scores].filter(([,n])=>n===max).map(([score])=>score);
    return `${tied.join('; ')} — ${max} ocorrência(s) cada${tied.length>1?' (empatados)':''}.`;
  }
  function statCards(items) {
    return `<div class="statistics-grid">${items.map(([label,value,note])=>`<article class="statistics-card"><h4>${escape(label)}</h4><strong>${escape(value)}</strong><p>${escape(note)}</p></article>`).join('')}</div>`;
  }
  function renderStatistics() {
    const games=statisticsGames();
    const selectedIds=[$('#history-player').value,...($('#history-compare').checked?comparisonSelects.map(s=>s.value):[])];
    const selected=[...new Set(selectedIds)].map(id=>players.find(p=>p.id===id)).filter(Boolean);
    const main=selected[0];
    const priorMore=$('#statistics-player details')?.open || false;
    if (!main) $('#statistics-player').innerHTML=players.length ? '<p>Selecione um botonista para consultar seu desempenho e sua evolução.</p>' : '<p>Nenhum participante ativo para consultar.</p>';
    else {
      const n=playerNumbers(main,games), count=n.matches.length;
      $('#statistics-player').innerHTML=`<h3>Desempenho de ${escape(main.name)}</h3><p>${count} partida(s) com resultado válido. Médias devem ser lidas junto da quantidade de jogos.</p>${statCards([
        ['Gols marcados por jogo',statMean(n.goals,count),`${n.goals} gols em ${count} partidas`],
        ['Gols sofridos por jogo',statMean(n.conceded,count),`${n.conceded} gols em ${count} partidas`],
        ['Aproveitamento',count?statNumber((n.wins*3+n.draws)/(count*3)*100)+'%':'—','Pontos conquistados sobre os pontos disputados']
      ])}<details${priorMore?' open':''}><summary>Ver mais números</summary>${statCards([
        ['Sem sofrer gols',count?String(n.clean):'—','Inclui empates em 0 × 0'],
        ['Partidas empatadas',count?statNumber(n.draws/count*100)+'%':'—',`${n.draws} empates em ${count} partidas`],
        ['Vitórias',count?String(n.wins):'—',`${count-n.wins-n.draws} derrotas em ${count} partidas`]
      ])}<h4>Placar mais frequente</h4><p>${escape(commonScores(n.scores))}</p><p>Seu placar aparece primeiro, independentemente do lado da tabela.</p></details>`;
      if(selected.length>1) $('#statistics-player').innerHTML+=`<div class="history-comparison-scroll" tabindex="0" role="region" aria-label="Comparação das estatísticas"><table class="history-comparison-table"><caption>Comparar desempenho atual</caption><thead><tr><th scope="col">Botonista</th><th scope="col">Jogos</th><th scope="col">Gols por jogo</th><th scope="col">Sofridos por jogo</th><th scope="col">Aproveitamento</th></tr></thead><tbody>${selected.map(p=>{const n=playerNumbers(p,games), c=n.matches.length;return `<tr><th scope="row">${escape(p.name)}</th><td>${c}</td><td>${statMean(n.goals,c)}</td><td>${statMean(n.conceded,c)}</td><td>${c?statNumber((n.wins*3+n.draws)/(c*3)*100)+'%':'—'}</td></tr>`;}).join('')}</tbody></table></div>`;
    }
    const priorCopa=$('#statistics-copa details')?.open || false;
    const total=games.reduce((sum,g)=>sum+g.scoreA+g.scoreB,0), draws=games.filter(g=>g.scoreA===g.scoreB).length;
    const scores=new Map();
    games.forEach(g=>{const key=`${Math.max(g.scoreA,g.scoreB)} × ${Math.min(g.scoreA,g.scoreB)}`;scores.set(key,(scores.get(key)||0)+1);});
    const record=(title,measure)=>{
      if(!games.length) return `<h4>${title}</h4><p>Ainda sem partidas com resultado.</p>`;
      const highest=Math.max(...games.map(measure)), tied=games.filter(g=>measure(g)===highest);
      return `<h4>${title}: ${highest} gol(s)</h4><p>${tied.length} partida(s) com essa marca.</p><ul>${tied.map(g=>`<li>${escape(g.a)} ${g.scoreA} × ${g.scoreB} ${escape(g.b)} · Rodada ${escape(g.round)} · ${g.turn===1?'Turno':'Returno'}</li>`).join('')}</ul>`;
    };
    $('#statistics-copa').innerHTML=`<h3>Números da Copa</h3><p>${games.length} partida(s) com resultado. Cada partida entra uma vez nesta conta.</p>${statCards([
      ['Total de gols',String(total),'Soma dos gols dos dois jogadores'],
      ['Gols por partida',statMean(total,games.length),'Média dos gols dos dois adversários juntos'],
      ['Empates',games.length?statNumber(draws/games.length*100)+'%':'—',`${draws} partidas empatadas`]
    ])}<details${priorCopa?' open':''}><summary>Curiosidades da Copa</summary><h4>Placar mais frequente</h4><p>${escape(commonScores(scores))}</p><p>O maior placar vem primeiro: 2 × 1 e 1 × 2 contam juntos.</p>${record('Partidas com mais gols',g=>g.scoreA+g.scoreB)}${record('Maior diferença de placar',g=>Math.abs(g.scoreA-g.scoreB))}</details><p class="statistics-note">Jogos pendentes e confrontos excluídos por abandono não entram nas estatísticas. Resultados sem data contam nestes números, mas não no gráfico de evolução. Não calculamos sequências de vitórias, pois a ordem de jogos no mesmo dia pode ser desconhecida.</p>`;
  }

  function renderHistory() {
    syncHistoryPlayers();
    renderStatistics();
    if ($('#history-compare').checked && comparisonSelects.some(s => s.value)) { renderComparison(); return; }
    const p = players.find(p => p.id === $('#history-player').value);
    if (!p) { $('#history-content').innerHTML=players.length ? '' : '<p>Nenhum participante ativo para mostrar.</p>'; return; }
    const history = [...p.history].sort((a,b) => (a.date || '').localeCompare(b.date || ''));
    const dateLabel = date => date ? date.split('-').reverse().join('/') : '';
    const warning = data.historyUndatedGames ? `<p role="note">Histórico parcial: ${data.historyUndatedGames} jogo(s) com resultado estão sem data válida e não entram neste gráfico. Eles continuam contando na classificação atual.</p>` : '';
    if (!history.length) {
      $('#history-content').innerHTML = `<div class="history-empty"><h3>A história está começando</h3><p>A evolução aparecerá quando houver resultados com a data do jogo registrada.</p>${warning}</div>`;
      return;
    }
    const x = i => history.length === 1 ? 310 : 65 + i / (history.length - 1) * 490;
    const y = position => 20 + (position-1) / Math.max(1,players.length-1) * 200;
    $('#history-content').innerHTML = `${warning}<p>Posição ao final de cada data com jogos, considerando os resultados registrados. ${history.length === 1 ? 'Esta é a primeira data registrada; novas datas mostrarão a evolução.' : ''}</p><svg class="history-chart" viewBox="0 0 620 260" role="img" aria-label="Evolução de ${escape(p.name)} por data. Posições menores ficam no alto. Valores na tabela abaixo."><path d="M45 20 V220 H575" fill="none" stroke="#ced8c3"/><text x="10" y="24">1º</text><text x="5" y="220">${players.length}º</text>${history.map((h,i) => `${i ? `<line x1="${x(i-1)}" y1="${y(history[i-1].position)}" x2="${x(i)}" y2="${y(h.position)}" stroke="#347758" stroke-width="3"/>` : ''}<circle cx="${x(i)}" cy="${y(h.position)}" r="5" fill="#123e32"><title>${escape(dateLabel(h.date))}: ${h.position}º</title></circle>`).join('')}<text x="${x(0)}" y="246" text-anchor="middle">${escape(dateLabel(history[0].date))}</text>${history.length > 1 ? `<text x="555" y="246" text-anchor="middle">${escape(dateLabel(history[history.length-1].date))}</text>` : ''}</svg><table class="history-table"><caption>Posições de ${escape(p.name)} por data dos jogos</caption><thead><tr><th scope="col">Data</th><th scope="col">Posição</th><th scope="col">Pontos</th></tr></thead><tbody>${history.map(h => `<tr><td>${escape(dateLabel(h.date))}</td><td>${h.position}º</td><td>${h.points}</td></tr>`).join('')}</tbody></table>`;
  }
  $('#history-player').addEventListener('change', renderHistory);
  const comparisonSelects = [...document.querySelectorAll('[data-history-peer]')];
  comparisonSelects.forEach(select => {
    select.innerHTML = '<option value="">Não comparar</option>' + [...$('#history-player').options].filter(o=>o.value).map(o=>o.outerHTML).join('');
    select.addEventListener('change', renderHistory);
  });
  function syncHistoryPlayers() {
    const hasPlayer=players.some(p=>p.id===$('#history-player').value);
    $('.history-comparison-controls').hidden=!hasPlayer;
    $('#history-evolution-title').hidden=!hasPlayer;
    $('#history-compare').disabled=!hasPlayer;
    if (!hasPlayer) { $('#history-compare').checked=false; comparisonSelects.forEach(select=>select.value=''); }
    const used = new Set([$('#history-player').value]);
    comparisonSelects.forEach(select => {
      if (used.has(select.value)) select.value = '';
      if (select.value) used.add(select.value);
    });
    comparisonSelects.forEach(select => {
      for (const option of select.options) option.disabled = !!option.value && option.value !== select.value && used.has(option.value);
    });
    $('#history-comparisons').hidden = !$('#history-compare').checked;
  }
  $('#history-compare').addEventListener('change', renderHistory);
  function renderComparison() {
    const ids = [$('#history-player').value, ...comparisonSelects.map(s => s.value)].filter(Boolean);
    const selected = ids.map(id => players.find(p => p.id === id)).filter(Boolean);
    const dates = [...new Set(selected.flatMap(p => p.history.map(h => h.date).filter(Boolean)))].sort();
    const label = date => date.split('-').reverse().join('/');
    const colors = ['#123e32', '#155c9e', '#9b3b12', '#753e91'];
    const dashes = ['', '9 4', '2 4', '10 3 2 3'];
    const warning = data.historyUndatedGames ? `<p role="note">Histórico parcial: ${data.historyUndatedGames} jogo(s) com resultado estão sem data válida e não entram neste gráfico. Eles continuam contando na classificação atual.</p>` : '';
    if (!dates.length) {
      $('#history-content').innerHTML = `${warning}<div class="history-empty"><h3>A história está começando</h3><p>A evolução aparecerá quando houver resultados com a data do jogo registrada.</p></div>`;
      return;
    }
    const x = i => dates.length === 1 ? 310 : 65 + i / (dates.length - 1) * 490;
    const y = position => 20 + (position - 1) / Math.max(1, players.length - 1) * 200;
    const series = selected.map(p => new Map(p.history.map(h => [h.date, h])));
    const lines = selected.map((p, n) => `<g data-history-series="${escape(p.id)}">${dates.map((date, i) => {
      const h = series[n].get(date), previous = i ? series[n].get(dates[i-1]) : null;
      if (!h) return '';
      return `${previous ? `<line x1="${x(i-1)}" y1="${y(previous.position)}" x2="${x(i)}" y2="${y(h.position)}" stroke="${colors[n]}" stroke-width="3" stroke-dasharray="${dashes[n]}"/>` : ''}<circle cx="${x(i)}" cy="${y(h.position)}" r="${6-n}" fill="${colors[n]}" stroke="white" stroke-width="1"><title>${escape(p.name)} — ${label(date)}: ${h.position}º, ${h.points} pontos</title></circle>`;
    }).join('')}</g>`).join('');
    $('#history-content').innerHTML = `${warning}<p>Compare a posição ao final de cada data com jogos. Quanto mais alto no gráfico, melhor a posição. ${dates.length === 1 ? 'Esta é a primeira data registrada.' : ''}</p><ul class="history-legend">${selected.map((p,n) => `<li><svg viewBox="0 0 48 16" aria-hidden="true"><line x1="0" y1="8" x2="48" y2="8" stroke="${colors[n]}" stroke-width="3" stroke-dasharray="${dashes[n]}"/></svg>${escape(p.name)}</li>`).join('')}</ul><svg class="history-chart" viewBox="0 0 620 260" role="img" aria-label="Comparação das posições de ${escape(selected.map(p=>p.name).join(', '))}. Valores na tabela abaixo."><path d="M45 20 V220 H575" fill="none" stroke="#ced8c3"/><text x="10" y="24">1º</text><text x="5" y="220">${players.length}º</text>${lines}<text x="${x(0)}" y="246" text-anchor="middle">${label(dates[0])}</text>${dates.length > 1 ? `<text x="555" y="246" text-anchor="middle">${label(dates.at(-1))}</text>` : ''}</svg><div class="history-comparison-scroll" tabindex="0" role="region" aria-label="Tabela de comparação por data"><table class="history-comparison-table"><caption>Posição e pontos por data dos jogos</caption><thead><tr><th scope="col">Data</th>${selected.map(p=>`<th scope="col">${escape(p.name)}</th>`).join('')}</tr></thead><tbody>${dates.map(date=>`<tr><th scope="row">${label(date)}</th>${series.map(s=>{const h=s.get(date);return `<td>${h ? `${h.position}º · ${h.points} pontos` : 'Sem registro'}</td>`;}).join('')}</tr>`).join('')}</tbody></table></div><p class="history-comparison-note">As cores e os traços identificam cada botonista. Linhas podem se sobrepor em caso de empate. “Sem registro” indica ausência de histórico naquela data.</p>`;
  }
  let gamePage=1;
  const pageSize=26;
  function renderProgress() {
  const totalGames = data.games.length;
  const completedGames = data.games.filter(g => g.status === 'played').length;
  const progressPercent = totalGames ? completedGames / totalGames * 100 : 0;
  const progressLabel = progressPercent.toLocaleString('pt-BR', {maximumFractionDigits: 1}) + '%';
  $('#games-summary').innerHTML = `<div class="competition-progress-heading"><label for="competition-progress">Progresso do campeonato</label><strong>${progressLabel}</strong></div><progress id="competition-progress" max="${totalGames || 1}" value="${completedGames}" aria-valuetext="${progressLabel}: ${completedGames} de ${totalGames} jogos com resultado">${progressLabel}</progress><div>${totalGames} jogos previstos · ${completedGames} com resultado · ${totalGames-completedGames} sem resultado</div><p class="competition-progress-note">Baseado nos resultados registrados de todo o campeonato, independentemente dos filtros.</p>`;
  const pendingFirst=data.games.filter(g=>g.status==='pending' && Number(g.turn)===1).length;
  const pendingSecond=data.games.filter(g=>g.status==='pending' && Number(g.turn)===2).length;
  const turn=pendingFirst?1:pendingSecond?2:null;
  const remaining=turn===1?pendingFirst:pendingSecond;
  const headline=turn ? `${remaining===1?'Falta':'Faltam'} <span class="turn-pending-number">${remaining}</span> ${remaining===1?'jogo':'jogos'} para concluir ${turn===1?'o 1º turno':'o returno'}` : totalGames?'Todos os jogos têm resultado registrado!':'Nenhum jogo previsto no momento.';
  $('#games-summary').insertAdjacentHTML('beforeend',`<div class="turn-pending"><div><strong class="turn-pending-title">${headline}</strong><p class="competition-progress-note">Contagem baseada nos jogos válidos e nos resultados registrados.</p></div>${turn?`<button type="button" class="primary" data-progress-turn="${turn}">Ver jogos pendentes</button>`:''}</div>`);
  }
  renderProgress();
  $('#games-summary').addEventListener('click',event=>{
    const button=event.target.closest('[data-progress-turn]');
    if(!button)return;
    ['#game-player','#game-opponent','#game-round','#game-date'].forEach(id=>$(id).value='');
    $('#game-turn').value=button.dataset.progressTurn;
    $('#game-status').value='pending';
    syncGamePlayers();syncGameRounds();gamePage=1;renderGames();
    const count=$('#games-count');count.tabIndex=-1;count.focus();count.scrollIntoView({block:'center'});
  });
  $('#game-player').insertAdjacentHTML('beforeend', [...players].sort((a,b)=>a.name.localeCompare(b.name,'pt-BR')).map(p=>`<option value="${escape(p.name)}">${escape(p.name)}</option>`).join(''));
  $('#game-opponent').insertAdjacentHTML('beforeend', [...$('#game-player').options].slice(1).map(o=>o.outerHTML).join(''));
  function syncGamePlayers() {
    for (const [id,peer] of [['#game-player','#game-opponent'],['#game-opponent','#game-player']]) {
      for (const option of $(id).options) option.disabled=!!option.value && option.value===$(peer).value;
    }
  }
  $('#game-round').insertAdjacentHTML('beforeend',Array.from({length:50},(_,i)=>`<option value="${i+1}">Rodada ${i+1} · ${i<25?'Turno':'Returno'}</option>`).join(''));
  function syncGameRounds() {
    const turn=$('#game-turn').value;
    for(const option of $('#game-round').options) {
      option.hidden=option.disabled=!!option.value && !!turn && (Number(option.value)<=25?1:2)!==Number(turn);
    }
    if($('#game-round').selectedOptions[0]?.disabled) $('#game-round').value='';
  }
  const validPlayedDate = g => {
    if (g.status !== 'played' || typeof g.playedAt !== 'string' || !/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(g.playedAt) || g.playedAt.startsWith('0000')) return false;
    const date = new Date(g.playedAt + 'T12:00:00Z');
    return Number.isFinite(date.getTime()) && date.toISOString().slice(0,10) === g.playedAt;
  };
  const gameDates = [...new Set(data.games.filter(validPlayedDate).map(g=>g.playedAt))].sort().reverse();
  $('#game-date').insertAdjacentHTML('beforeend',gameDates.map(date=>`<option value="${date}">${date.split('-').reverse().join('/')}</option>`).join(''));
  function filteredGames() {
    const name=$('#game-player').value, opponent=$('#game-opponent').value, round=$('#game-round').value, turn=$('#game-turn').value, status=$('#game-status').value, date=$('#game-date').value;
    return data.games.filter(g=>(!name || g.a===name || g.b===name) && (!opponent || g.a===opponent || g.b===opponent) && (!name || !opponent || name!==opponent) && (!turn || Number(g.turn)===Number(turn)) && (!round || g.round===Number(round)) && (!status || g.status===status) && (!date || (validPlayedDate(g) && g.playedAt===date)));
  }
  function renderGames() {
    const name=$('#game-player').value, opponent=$('#game-opponent').value, round=$('#game-round').value, turn=$('#game-turn').value, status=$('#game-status').value, date=$('#game-date').value;
    const filtered=filteredGames();
    $('#share-games').disabled=filtered.length===0;
    const pages=Math.max(1,Math.ceil(filtered.length/pageSize));
    gamePage=Math.min(gamePage,pages);
    $('#games-count').textContent=date ? `${filtered.length} ${filtered.length === 1 ? 'jogo realizado' : 'jogos realizados'} em ${date.split('-').reverse().join('/')}${name || opponent || round || turn || status ? ' com os filtros selecionados' : ''}` : `${filtered.length} de ${data.games.length} jogos`;
    $('#games-list').innerHTML=filtered.slice((gamePage-1)*pageSize,gamePage*pageSize).map(g=>`<article class="game-card"><div class="game-meta"><span>Rodada ${g.round} · ${g.turn===1?'Turno':'Returno'} · Jogo ${g.game}${g.status==='played' ? ` · ${formatGameDate(g.playedAt)}` : ''}</span><span class="game-status ${g.status}">${g.status==='played'?'Com resultado':'Sem resultado'}</span></div><div class="game-match"><span>${escape(g.a)}</span><strong aria-label="${g.status==='played'?`${g.scoreA} a ${g.scoreB}`:'Placar não informado'}">${g.status==='played'?`${g.scoreA} <small>×</small> ${g.scoreB}`:'— <small>×</small> —'}</strong><span>${escape(g.b)}</span></div>${window.COPA_SUMULA_LOGIN && g.status==='pending' ? `<div class="sumula-controls"><button class="game-sumula" type="button" data-sumula-game="${g.databaseId}" data-sumula-title="${escape(g.a)} × ${escape(g.b)}">▦ Gerar súmula</button><button class="sumula-help-button" type="button" data-sumula-help aria-expanded="false" aria-controls="sumula-help-${g.id}" aria-label="Para que serve a súmula e por que é preciso autorização?">?</button></div><div class="sumula-help" id="sumula-help-${g.id}" hidden><p><strong>Para que serve?</strong> A súmula é a ficha da partida. Escolha imprimir com QR ou preencher e assinar no celular. Ela traz os jogadores e um QR Code para o árbitro registrar o placar pelo celular.</p><p><strong>Por que pede login e senha?</strong> O QR Code permite enviar um resultado que altera a classificação. Por isso, somente a organização ou um usuário autorizado para este jogo pode gerar a súmula. Assim, evitamos registros feitos por pessoas sem permissão.</p><p>O QR vale na data do jogo escolhida ao gerar a súmula e aceita um único envio. Depois que o resultado é salvo, correções são feitas pelo painel. Para apenas consultar os jogos e a classificação, não é preciso login.</p></div>` : ''}</article>`).join('') || '<div class="empty"><h3>Nenhum jogo com esses filtros</h3><p>Altere a data, a rodada, a situação ou os jogadores.</p></div>';
    $('#games-page').textContent=`Página ${gamePage} de ${pages}`;
    $('#games-prev').disabled=gamePage===1;
    $('#games-next').disabled=gamePage===pages;
    $('.games-pagination').hidden=filtered.length===0;
  }
  ['#game-player','#game-opponent','#game-turn','#game-round','#game-status','#game-date'].forEach(id=>$(id).addEventListener('change',()=>{syncGamePlayers();syncGameRounds();gamePage=1;renderGames();}));
  $('#clear-games').addEventListener('click',()=>{['#game-player','#game-opponent','#game-turn','#game-round','#game-status','#game-date'].forEach(id=>$(id).value='');syncGamePlayers();syncGameRounds();gamePage=1;renderGames();});
  $('#games-prev').addEventListener('click',()=>{gamePage--;renderGames();$('#games-count').scrollIntoView({block:'start'});});
  $('#games-next').addEventListener('click',()=>{gamePage++;renderGames();$('#games-count').scrollIntoView({block:'start'});});

  let shareParts=[], sharePart=0, shareReturnFocus=null;
  const shareDialog=$('#share-games-dialog');
  // Plain names cannot introduce WhatsApp markup or extra lines.
  const shareName=value=>String(value).replace(/[\u0000-\u001f\u007f*~_`]/g,' ').replace(/\s+/g,' ').trim();
  function renderSharePart() {
    const text=shareParts[sharePart];
    $('#share-games-text').value=text;
    $('#share-games-open').href='https://wa.me/?text='+encodeURIComponent(text);
    $('#share-games-part').textContent=`Mensagem ${sharePart+1} de ${shareParts.length}`;
    $('#share-games-prev').disabled=sharePart===0;
    $('#share-games-next').disabled=sharePart===shareParts.length-1;
    $('.share-games-parts').hidden=shareParts.length===1;
    $('#share-games-feedback').textContent='';
  }
  $('#share-games').addEventListener('click',()=>{
    const games=filteredGames();
    if(!games.length) return;
    shareReturnFocus=$('#share-games');
    $('#share-games-title').textContent='Compartilhar jogos';
    $('#share-games-help').textContent='A mensagem inclui todos os jogos encontrados, mesmo os de outras páginas. Confira a prévia. Você escolhe o contato ou grupo e confirma o envio no WhatsApp.';
    const filters=[['#game-player','Botonista'],['#game-opponent','Adversário'],['#game-turn','Turno'],['#game-round','Rodada'],['#game-status','Situação'],['#game-date','Data']]
      .filter(([id])=>$(id).value).map(([id,label])=>`${label}: ${shareName($(id).selectedOptions[0].textContent)}`);
    const header='*Copa Lago de Pedra*\n'+(filters.length?filters.join('\n'):'Todos os jogos')+`\n${games.length} jogo(s) encontrado(s)`;
    const publicUrl=new URL(location.href);publicUrl.search='';publicUrl.hash='jogos';
    const footer='\n\nConfira no site: '+publicUrl.href;
    const blocks=games.map(g=>`*${g.turn===1?'Turno':'Returno'} · Rodada ${g.round} · Jogo ${g.game}*\n${shareName(g.a)} ${g.status==='played'?`*${g.scoreA} × ${g.scoreB}*`:'×'} ${shareName(g.b)}\n${g.status==='played'?(validPlayedDate(g)?'Data: '+g.playedAt.split('-').reverse().join('/'):'Data não informada'):'Resultado ainda não informado'}`);
    const groups=[];let current=[];let length=header.length+footer.length+40;
    for(const block of blocks) {
      if(current.length && length+block.length+2>1500) {groups.push(current);current=[];length=header.length+footer.length+40;}
      current.push(block);length+=block.length+2;
    }
    if(current.length) groups.push(current);
    shareParts=groups.map((group,i)=>header+(groups.length>1?`\n*Parte ${i+1} de ${groups.length}*`:'')+'\n\n'+group.join('\n\n')+footer);
    sharePart=0;
    $('#share-games-summary').textContent=groups.length>1?`${games.length} jogos divididos em ${groups.length} mensagens. Envie ou copie uma parte por vez usando Anterior e Próxima.`:`${games.length} jogo(s) em uma mensagem.`;
    renderSharePart();shareDialog.showModal();shareDialog.scrollTop=0;
  });
  function sharePendingOpponents(player,pending,turn) {
    const games=pending.filter(g=>!turn || String(g.turn)===turn);
    if(!games.length) return;
    const header=`*Jogos que faltam \u2014 ${shareName(player.name)}*`;
    const publicUrl=new URL(location.href);publicUrl.search='';publicUrl.hash='jogos';
    const footer='\n\nQuem estiver dispon\u00edvel, vamos combinar! \ud83e\udd1d\n\n_Lista baseada nos jogos sem resultado registrado no site._\n'+publicUrl.href;
    shareParts=[];
    for(const t of [1,2]) {
      const names=[...new Set(games.filter(g=>Number(g.turn)===t).map(g=>g.a===player.name?g.b:g.a))].sort((a,b)=>a.localeCompare(b,'pt-BR'));
      if(!names.length) continue;
      const title=`*${t===1?'1\u00ba turno':'2\u00ba turno \u2014 returno'}*`;
      let lines=[];
      for(const name of names) {
        const line='\u2022 '+shareName(name);
        if(lines.length && (header+title+lines.join('\n')+line+footer).length>1400) {
          shareParts.push(header+'\n'+title+'\n\n'+lines.join('\n')+footer);lines=[];
        }
        lines.push(line);
      }
      shareParts.push(header+'\n'+title+'\n\n'+lines.join('\n')+footer);
    }
    // Combine both turns when the complete list fits in one message.
    if(shareParts.length===2 && (shareParts[0]+shareParts[1]).length<1500) {
      shareParts=[shareParts[0].slice(0,-footer.length)+'\n\n'+shareParts[1].slice(header.length+1)];
    }
    shareReturnFocus=$('#share-pending');sharePart=0;
    $('#share-games-title').textContent='Compartilhar quem falta enfrentar';
    $('#share-games-help').textContent='A lista respeita o turno escolhido. Confira a pr\u00e9via, escolha o contato ou grupo no WhatsApp e confirme o envio.';
    $('#share-games-summary').textContent=`${games.length} partida(s) pendente(s). ${shareParts.length} mensagem(ns) para copiar ou enviar.`;
    renderSharePart();shareDialog.showModal();shareDialog.scrollTop=0;
  }
  const meetingDialog=$('#meeting-dialog');
  let meetingPdfUrl=null, meetingPdfRevision=0, meetingPdfBusy=false;
  const meetingSheetFields=['#meeting-date','#meeting-location'];
  function setMeetingFieldError(field,invalid) {
    const message=$('#'+field.id+'-error');
    message.hidden=!invalid;
    if(invalid)field.setAttribute('aria-invalid','true');
    else field.removeAttribute('aria-invalid');
  }
  function resetMeetingFieldErrors() {
    meetingSheetFields.forEach(selector=>setMeetingFieldError($(selector),false));
  }
  function meetingFieldInvalid(field) {
    return !field.value.trim() || !field.validity.valid;
  }
  function clearMeetingPdf() {
    meetingPdfRevision++;
    if(meetingPdfUrl) URL.revokeObjectURL(meetingPdfUrl);
    meetingPdfUrl=null;$('#meeting-pdf-ready').hidden=true;$('#meeting-pdf-status').textContent='';
    $('#meeting-pdf-download').removeAttribute('href');$('#meeting-pdf-print').removeAttribute('href');
  }
  function meetingSelection() {
    const ids=new Set([...document.querySelectorAll('#meeting-players input:checked')].map(input=>input.value));
    const selected=players.filter(p=>ids.has(String(p.id)));
    const names=new Set(selected.map(p=>p.name));
    const turn=$('#meeting-turn').value;
    const games=data.games.filter(g=>g.status==='pending' && names.has(g.a) && names.has(g.b) && (!turn || String(g.turn)===turn))
      .sort((a,b)=>Number(a.turn)-Number(b.turn) || a.round-b.round || a.game-b.game);
    return {selected,games};
  }
  const meetingTurn=turn=>Number(turn)===1?'1\u00ba turno':'2\u00ba turno \u2014 returno';
  function renderMeeting() {
    const {selected,games}=meetingSelection();
    $('#meeting-summary').textContent=selected.length<2?'Selecione pelo menos dois participantes.':`${selected.length} participantes \u00b7 ${games.length} partidas pendentes entre eles.`;
    $('#meeting-counts').innerHTML=selected.length<2?'':selected.map(p=>`<li>${escape(p.name)}: ${games.filter(g=>g.a===p.name || g.b===p.name).length} partida(s)</li>`).join('');
    $('#meeting-games').innerHTML=games.map(g=>`<li><strong>${escape(g.a)} \u00d7 ${escape(g.b)}</strong><br>${meetingTurn(g.turn)} \u00b7 Rodada ${g.round}</li>`).join('');
    $('#meeting-share').disabled=games.length===0;
    $('#meeting-pdf').disabled=games.length===0 || meetingPdfBusy;
    $('#meeting-sheets').disabled=games.length===0 || meetingPdfBusy;
  }
  $('#organize-meeting').addEventListener('click',()=>{
    $('#meeting-form').reset();
    resetMeetingFieldErrors();
    $('#meeting-players').innerHTML=[...players].sort((a,b)=>a.name.localeCompare(b.name,'pt-BR')).map(p=>`<label><input type="checkbox" value="${escape(p.id)}"> <span>${escape(p.name)}</span></label>`).join('');
    renderMeeting();meetingDialog.showModal();meetingDialog.scrollTop=0;
  });
  $('#meeting-form').addEventListener('submit',event=>event.preventDefault());
  for(const eventName of ['input','change'])$('#meeting-form').addEventListener(eventName,event=>{
    if(meetingSheetFields.includes('#'+event.target.id) && event.target.hasAttribute('aria-invalid'))setMeetingFieldError(event.target,meetingFieldInvalid(event.target));
  });
  $('#meeting-form').addEventListener('input',()=>{clearMeetingPdf();renderMeeting();});
  $('#meeting-form').addEventListener('change',()=>{clearMeetingPdf();renderMeeting();});
  $('#meeting-close').addEventListener('click',()=>meetingDialog.close());
  meetingDialog.addEventListener('close',()=>{
    clearMeetingPdf();
    resetMeetingFieldErrors();
    $('#meeting-form').reset();$('#meeting-players').replaceChildren();$('#meeting-games').replaceChildren();$('#meeting-counts').replaceChildren();$('#meeting-summary').textContent='';
    if(shareReturnFocus?.id==='meeting-share') {shareParts=[];$('#share-games-text').value='';$('#share-games-open').removeAttribute('href');}
    $('#organize-meeting').focus();
  });
  async function generateMeetingPdf(sheets=false) {
    if(meetingPdfBusy) return;
    if(sheets) {
      const invalidFields=meetingSheetFields.map(selector=>$(selector)).filter(field=>{
        const invalid=meetingFieldInvalid(field);setMeetingFieldError(field,invalid);return invalid;
      });
      if(invalidFields.length) {
        clearMeetingPdf();
        $('#meeting-pdf-status').textContent='Confira os campos destacados para gerar as súmulas.';
        invalidFields[0].closest('details').open=true;
        invalidFields[0].focus();
        invalidFields[0].scrollIntoView({block:'center',behavior:'auto'});
        return;
      }
    }
    if(!sheets && !$('#meeting-form').reportValidity()) return;
    const {selected,games}=meetingSelection();if(!games.length)return;
    clearMeetingPdf();const revision=meetingPdfRevision;
    const details=[];
    if($('#meeting-date').value)details.push('Data: '+formatGameDate($('#meeting-date').value));
    if($('#meeting-time').value)details.push('Horário: '+$('#meeting-time').value);
    if($('#meeting-location').value.trim())details.push('Local: '+$('#meeting-location').value.trim());
    const report={date:formatGameDate($('#meeting-date').value),location:$('#meeting-location').value.trim(),players:selected.map(p=>({name:p.name})),games:games.map(g=>({...g})),details,turn:$('#meeting-turn').selectedOptions[0].textContent,generated:new Date().toLocaleString('pt-BR')};
    meetingPdfBusy=true;renderMeeting();$('#meeting-pdf-status').textContent=sheets?'Preparando as súmulas. Aguarde...':'Preparando o relatório. Aguarde...';
    try {
      const blob=await (sheets?window.copaMeetingSheetsPdf(report):window.copaMeetingPdf(report));
      if(revision!==meetingPdfRevision || !meetingDialog.open)return;
      meetingPdfUrl=URL.createObjectURL(blob);
      const link=$('#meeting-pdf-download');link.href=meetingPdfUrl;link.download=sheets?'sumulas-encontro-copa-lago-de-pedra.pdf':'encontro-copa-lago-de-pedra.pdf';
      $('#meeting-pdf-print').href=meetingPdfUrl;$('#meeting-pdf-ready').hidden=false;
      $('#meeting-pdf-status').textContent='PDF preparado. Se o download não iniciar, toque em Salvar PDF preparado.';link.click();
    } catch {
      if(revision===meetingPdfRevision && meetingDialog.open)$('#meeting-pdf-status').textContent='Não foi possível gerar o PDF. Confira sua conexão e tente novamente. Sua seleção foi mantida.';
    } finally {meetingPdfBusy=false;if(meetingDialog.open)renderMeeting();}
  }
  $('#meeting-pdf').addEventListener('click',()=>generateMeetingPdf());
  $('#meeting-sheets').addEventListener('click',()=>generateMeetingPdf(true));
  $('#meeting-share').addEventListener('click',()=>{
    if(!$('#meeting-form').reportValidity()) return;
    const {selected,games}=meetingSelection();if(!games.length)return;
    const details=[];
    if($('#meeting-date').value) details.push('Data: '+formatGameDate($('#meeting-date').value));
    if($('#meeting-time').value) details.push('Hor\u00e1rio: '+$('#meeting-time').value);
    if($('#meeting-location').value.trim()) details.push('Local: '+shareName($('#meeting-location').value));
    const header='*Vamos jogar! \u2014 Copa Lago de Pedra*\n'+details.join('\n');
    const blocks=['*Participantes:*',...selected.map(p=>'\u2022 '+shareName(p.name)),'*Confrontos poss\u00edveis:*',...games.map(g=>`${shareName(g.a)} \u00d7 ${shareName(g.b)} \u2014 ${meetingTurn(g.turn)}`)];
    const url=new URL(location.href);url.search='';url.hash='jogos';
    const footer=`\n\n${games.length} partidas pendentes entre os participantes.\n_Simula\u00e7\u00e3o baseada nos jogos sem resultado registrado. Se j\u00e1 jogou, avise para conferirmos._\n${url.href}`;
    const groups=[];let lines=[];let length=header.length+footer.length+40;
    for(const block of blocks) {
      if(lines.length && length+block.length+1>1500) {groups.push(lines);lines=[];length=header.length+footer.length+40;}
      lines.push(block);length+=block.length+1;
    }
    if(lines.length)groups.push(lines);
    shareParts=groups.map((group,i)=>header+(groups.length>1?`\n*Parte ${i+1} de ${groups.length}*`:'')+'\n\n'+group.join('\n')+footer);
    sharePart=0;shareReturnFocus=$('#meeting-share');
    $('#share-games-title').textContent='Compartilhar encontro';
    $('#share-games-help').textContent='Confira a simula\u00e7\u00e3o. Escolha o contato ou grupo e confirme o envio no WhatsApp. Nenhum encontro ser\u00e1 salvo no site.';
    $('#share-games-summary').textContent=`${games.length} partidas em ${groups.length} mensagem(ns). Se houver partes, use Anterior e Pr\u00f3xima para enviar cada uma.`;
    renderSharePart();shareDialog.showModal();shareDialog.scrollTop=0;
  });
  $('#share-games-prev').addEventListener('click',()=>{if(sharePart>0){sharePart--;renderSharePart();}});
  $('#share-games-next').addEventListener('click',()=>{if(sharePart<shareParts.length-1){sharePart++;renderSharePart();}});
  $('#share-games-close').addEventListener('click',()=>shareDialog.close());
  shareDialog.addEventListener('close',()=>shareReturnFocus?.focus());
  $('#share-games-copy').addEventListener('click',async()=>{
    try {
      await navigator.clipboard.writeText($('#share-games-text').value);
      $('#share-games-feedback').textContent='Mensagem copiada. Cole na conversa do WhatsApp.';
    } catch {
      $('#share-games-text').focus();$('#share-games-text').select();
      $('#share-games-feedback').textContent='Selecione e copie o texto da prévia para colar no WhatsApp.';
    }
  });

  renderGames();
  if (window.COPA_SUMULA_LOGIN) {
    const sumulaDialog = $('#sumula-login-dialog');
    const sumulaError = $('#sumula-login-error');
    $('#games-list').addEventListener('click', event => {
      const helpButton = event.target.closest('[data-sumula-help]');
      if (helpButton) {
        const expanded = helpButton.getAttribute('aria-expanded') === 'true';
        helpButton.setAttribute('aria-expanded', String(!expanded));
        document.getElementById(helpButton.getAttribute('aria-controls')).hidden = expanded;
        return;
      }
      const button = event.target.closest('[data-sumula-game]');
      if (!button) return;
      $('#sumula-login-form').reset();
      sumulaError.hidden = true;
      $('#sumula-login-game-id').value = button.dataset.sumulaGame;
      $('#sumula-login-game').textContent = button.dataset.sumulaTitle;
      sumulaDialog.showModal();
      sumulaDialog.scrollTop = 0;
    });
    $('#close-sumula-login').addEventListener('click', () => sumulaDialog.close());
    sumulaDialog.addEventListener('click', event => { if (event.target === sumulaDialog) sumulaDialog.close(); });
    $('#sumula-login-form').addEventListener('submit', async event => {
      event.preventDefault();
      const submit = event.currentTarget.querySelector('[type="submit"]');
      submit.disabled = true;
      sumulaError.hidden = true;
      try {
        const response = await fetch(window.COPA_SUMULA_LOGIN.endpoint, { method: 'POST', credentials: 'same-origin', body: new FormData(event.currentTarget) });
        const result = await response.json();
        if (!result.ok) throw new Error(result.message || 'Não foi possível autorizar a súmula.');
        window.open(result.url, '_blank', 'noopener');
        sumulaDialog.close();
      } catch (error) {
        sumulaError.textContent = error.message || 'Não foi possível validar o acesso. Tente novamente.';
        sumulaError.hidden = false;
      } finally { submit.disabled = false; }
    });
  }
  function route() {
    const hash = location.hash.slice(1) === 'estatisticas' ? 'evolucao' : location.hash.slice(1);
    const page = ['classificacao','jogos','evolucao'].includes(hash) ? hash : 'classificacao';
    document.querySelectorAll('.page').forEach(p => { p.hidden = p.id !== page; });
    document.querySelectorAll('[data-page]').forEach(link => { if (link.dataset.page===page) link.setAttribute('aria-current','page'); else link.removeAttribute('aria-current'); });
    document.title = `${{classificacao:'Classificação',jogos:'Jogos',evolucao:'Estatísticas'}[page]} · I Copa Lago de Pedra`;
  }
  window.addEventListener('hashchange', route);
  $('#download').addEventListener('click', () => {
    if ($('#download').tagName === 'A') return; // PHP downloads the complete workbook.
    const rows = [['Posição (PG, V, SG, GM)','Jogador(a)','J','V','E','D','PG','GM','GS','SG','Aproveitamento','Critérios'], ...currentPlayers().map(p => [p.position,p.name,p.played,p.wins,p.draws,p.losses,p.points,p.goalsFor,p.goalsAgainst,p.goalDifference,formatPercentage(p),'PG > V > SG > GM'])];
    const cell = value => { let text = String(value); if (/^[=+@\-\t\r]/.test(text)) text="'"+text; return '"'+text.replace(/"/g,'""')+'"'; };
    const blob = new Blob(['\uFEFF'+rows.map(row=>row.map(cell).join(';')).join('\r\n')],{type:'text/csv;charset=utf-8;'});
    const url = URL.createObjectURL(blob); const a = document.createElement('a'); a.href=url; a.download='copa-lago-de-pedra.csv'; document.body.append(a); a.click(); a.remove(); setTimeout(()=>URL.revokeObjectURL(url),1000); toast('Tabela exportada com os filtros atuais e os critérios de cálculo.');
  });
  renderRanking(); renderHistory(); route();
  const refreshControl = $('#public-refresh');
  if (refreshControl) {
    let busy = false, revision = '', lastCheck = '';
    const status = $('#refresh-status'), button = $('#refresh-now');
    const protectedView = () => document.hidden || !!$('dialog[open]') ||
      !!document.activeElement?.matches('input, select, textarea, #ranking-body button, #games-list button') ||
      !!$('#games-list [aria-expanded="true"]');
    function replaceOptions(select, options, selected) {
      select.innerHTML = options;
      if ([...select.options].some(o => o.value === selected)) select.value = selected;
    }
    function applyFreshData(next) {
      const x = scrollX, y = scrollY;
      const oldPlayers = players;
      data = next; players = next.players; window.COPA_DATA = next;
      window.dispatchEvent(new Event('copa-data'));
      const names = [...players].sort((a,b)=>a.name.localeCompare(b.name,'pt-BR'));
      const options = names.map(p=>`<option value="${escape(p.name)}">${escape(p.name)}</option>`).join('');
      for (const id of ['#game-player','#game-opponent']) {
        const select = $(id), old = oldPlayers.find(p=>p.name===select.value);
        const selected = old ? players.find(p=>p.id===old.id)?.name || select.value : select.value;
        replaceOptions(select, select.options[0].outerHTML + options, selected);
      }
      const historyOptions = names.map(p=>`<option value="${escape(p.id)}">${escape(p.name)}</option>`).join('');
      replaceOptions($('#history-player'), historyPlaceholder + historyOptions, $('#history-player').value);
      comparisonSelects.forEach(select=>replaceOptions(select, select.options[0].outerHTML+historyOptions, select.value));
      const dates = [...new Set(data.games.filter(validPlayedDate).map(g=>g.playedAt))].sort().reverse();
      const dateSelect = $('#game-date'), selectedDate = dateSelect.value;
      if (selectedDate && !dates.includes(selectedDate)) dates.push(selectedDate);
      replaceOptions(dateSelect, dateSelect.options[0].outerHTML + dates.map(date=>`<option value="${date}">${date.split('-').reverse().join('/')}</option>`).join(''), selectedDate);
      syncGamePlayers(); renderSummary(); renderProgress(); renderRanking(); renderGames(); renderHistory();
      window.scrollTo({left:x, top:y, behavior:'instant'});
    }
    async function checkUpdates() {
      if (busy || protectedView()) return;
      busy = true; button.disabled = true;
      const controller = new AbortController();
      const timeout = setTimeout(()=>controller.abort(), 15000);
      try {
        const url = new URL(refreshControl.dataset.endpoint, location.href);
        if (revision) url.searchParams.set('revision', revision);
        const response = await fetch(url, {cache:'no-store', credentials:'omit', signal:controller.signal});
        if (!response.ok) throw new Error('HTTP');
        const result = await response.json();
        if (typeof result.revision !== 'string' || !('data' in result)) throw new Error('Invalid response');
        // A dialog or form may have opened while the request was in flight.
        if (protectedView()) return;
        if (result.data !== null) {
          if (!Array.isArray(result.data.players) || !Array.isArray(result.data.games)) throw new Error('Invalid data');
          applyFreshData(result.data);
        }
        revision = result.revision;
        lastCheck = new Date().toLocaleTimeString('pt-BR', {hour:'2-digit',minute:'2-digit'});
        status.textContent = 'Atualizado às ' + lastCheck;
        status.title = 'Horário da última consulta bem-sucedida, mesmo quando não há novos resultados.';
      } catch {
        status.textContent = (lastCheck ? 'Última consulta às '+lastCheck+'. ' : '') + 'Sem atualização no momento.';
      } finally { clearTimeout(timeout); busy = false; button.disabled = false; }
    }
    button.addEventListener('click', checkUpdates);
    setInterval(checkUpdates, 60000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) checkUpdates(); });
    window.addEventListener('online', checkUpdates);
    checkUpdates();
  }
})();
