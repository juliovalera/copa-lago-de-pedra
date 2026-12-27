<?php

declare(strict_types=1);

session_start();
require dirname(__DIR__) . '/db.php';
initialiseDatabase();
require_once dirname(__DIR__).'/attachments.php';
initialiseAttachments();

function h(string|int|null $value): string { return htmlspecialchars((string) $value, ENT_QUOTES, 'UTF-8'); }
function csrf(): string { return $_SESSION['csrf'] ??= bin2hex(random_bytes(32)); }
function redirect(string $message, string $location = 'admin.php'): never { $_SESSION['flash'] = $message; header('Location: ' . $location); exit; }
function searchText(string $value): string
{
    return strtolower(strtr($value, [
        'Á'=>'A', 'À'=>'A', 'Ã'=>'A', 'Â'=>'A', 'Ä'=>'A', 'á'=>'a', 'à'=>'a', 'ã'=>'a', 'â'=>'a', 'ä'=>'a',
        'É'=>'E', 'È'=>'E', 'Ê'=>'E', 'Ë'=>'E', 'é'=>'e', 'è'=>'e', 'ê'=>'e', 'ë'=>'e',
        'Í'=>'I', 'Ì'=>'I', 'Î'=>'I', 'Ï'=>'I', 'í'=>'i', 'ì'=>'i', 'î'=>'i', 'ï'=>'i',
        'Ó'=>'O', 'Ò'=>'O', 'Õ'=>'O', 'Ô'=>'O', 'Ö'=>'O', 'ó'=>'o', 'ò'=>'o', 'õ'=>'o', 'ô'=>'o', 'ö'=>'o',
        'Ú'=>'U', 'Ù'=>'U', 'Û'=>'U', 'Ü'=>'U', 'ú'=>'u', 'ù'=>'u', 'û'=>'u', 'ü'=>'u', 'Ç'=>'C', 'ç'=>'c',
    ]));
}

if (isset($_POST['logout'])) { session_destroy(); header('Location: admin.php'); exit; }
$loggedUser = currentUser();
if ($loggedUser === null && !isMasterAdmin()) {
    $error = '';
    if ($_SERVER['REQUEST_METHOD'] === 'POST') {
        $login = is_string($_POST['login'] ?? null) ? trim($_POST['login']) : '';
        $password = is_string($_POST['password'] ?? null) ? $_POST['password'] : '';
        try {
            $attempt = authenticateWithLimit($login, $password, 'Painel');
            $user = $attempt['user'];
            if ($user) {
                session_regenerate_id(true);
                if ($login === '') {
                    unset($_SESSION['user_id']); $_SESSION['legacy_admin'] = true;
                } else {
                    unset($_SESSION['legacy_admin']); $_SESSION['user_id'] = (int) $user['id'];
                }
                redirect('Acesso liberado.');
            }
            $error = $attempt['message'];
            if ($attempt['retry_after']) {
                http_response_code(429); header('Retry-After: ' . $attempt['retry_after']);
            }
        } catch (Throwable $exception) {
            http_response_code(503);
            $error = 'Não foi possível verificar o acesso agora. Tente novamente em instantes.';
        }
    }
    ?>
<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#123e32"><title>Entrar · Painel Copa Lago de Pedra</title><link rel="stylesheet" href="admin.css?v=<?= filemtime(__DIR__.'/admin.css') ?>"></head><body><a class="skip" href="#login-access">Pular para o acesso</a><main class="login-shell"><section class="login" id="login-access" aria-labelledby="login-title"><p class="eyebrow">PAINEL DE CONTROLE</p><h1 id="login-title">Atualizar resultados</h1><p>Entre com seu login ou e-mail e a senha cadastrada.</p><?php if ($error): ?><p class="error" role="alert"><?= h($error) ?></p><?php endif ?><form method="post"><label for="login">Login ou e-mail<input id="login" name="login" type="text" autocomplete="username" autofocus></label><label for="password">Senha<input id="password" name="password" type="password" autocomplete="current-password" required></label><p><button class="button button-primary" type="submit">Entrar no painel</button></p></form><a class="button button-outline-dark login-back" href="index.php">← Voltar à área pública</a><?= copaHelpFooter() ?></section></main>
<script src="game-filters.js?v=<?= filemtime(__DIR__.'/game-filters.js') ?>" defer></script></body></html>
<?php exit; }

$currentUser = requirePanelAccess();
$limitedPlayerId = hasFullAccess() ? null : (int) $currentUser['player_id'];
$accessLabel = isMasterAdmin() ? 'Administrador máximo' : ($limitedPlayerId === null ? 'Administrador' : 'Jogos de ' . $currentUser['player_name']);

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    if (!hash_equals(csrf(), (string) ($_POST['csrf'] ?? ''))) { http_response_code(400); exit('Solicitação inválida.'); }
    $returnUrl = panelReturnUrl();
    $id = filter_input(INPUT_POST, 'game_id', FILTER_VALIDATE_INT);
    $date = (string) ($_POST['played_at'] ?? '');
    $a = $_POST['score_a'] === '' ? null : filter_var($_POST['score_a'], FILTER_VALIDATE_INT, ['options' => ['min_range' => 0]]);
    $b = $_POST['score_b'] === '' ? null : filter_var($_POST['score_b'], FILTER_VALIDATE_INT, ['options' => ['min_range' => 0]]);
    if ($id && gameIsAccessible($id, $limitedPlayerId) && $a !== false && $b !== false && $a !== null && $b !== null && $date === '') {
        $_SESSION['panel_date_draft'] = [
            'id' => $id, 'score_a' => $a, 'score_b' => $b,
            'result_token' => is_string($_POST['result_token'] ?? null) ? $_POST['result_token'] : '',
            'reason' => is_string($_POST['reason'] ?? null) ? $_POST['reason'] : '',
        ];
        redirect('Preencha a data do jogo antes de salvar. Os placares digitados foram mantidos.', $returnUrl);
    }
    if (!$id || !gameIsAccessible($id, $limitedPlayerId) || $a === false || $b === false || (($a === null) !== ($b === null)) || ($a !== null && !validGameDate($date))) {
        redirect('Informe os dois gols e uma data válida, ou deixe os dois gols vazios para remover o resultado.', $returnUrl);
    }
    try {
        savePanelResult($id, $a, $b, $date, is_string($_POST['result_token'] ?? null) ? $_POST['result_token'] : '', is_string($_POST['reason'] ?? null) ? $_POST['reason'] : '');
    } catch (ResultConflict $exception) {
        redirect($exception->getMessage(), $returnUrl);
    } catch (InvalidArgumentException $exception) {
        redirect($exception->getMessage(), $returnUrl);
    } catch (PDOException $exception) {
        redirect('Não foi possível salvar agora. Recarregue a página, confira o resultado atual e tente novamente.', $returnUrl);
    }
    $_SESSION['saved_game'] = $id;
    redirect('Resultado salvo. A classificação pública foi recalculada automaticamente.', $returnUrl);
}

$dateDraft = $_SESSION['panel_date_draft'] ?? null;
unset($_SESSION['panel_date_draft']);
$flash = $_SESSION['flash'] ?? '';
unset($_SESSION['flash']);
$savedGameId = (int) ($_SESSION['saved_game'] ?? 0);
unset($_SESSION['saved_game']);
$savedGame = $savedGameId && gameIsAccessible($savedGameId, $limitedPlayerId) ? gameById($savedGameId) : null;
$summary = publicData();
$round = filter_input(INPUT_GET, 'round', FILTER_VALIDATE_INT) ?: 0;
$turn = in_array($_GET['turn'] ?? '', ['1', '2'], true) ? (int)$_GET['turn'] : 0;
if ($turn && $round && ($round <= 25 ? 1 : 2) !== $turn) $round = 0;
$status = in_array($_GET['status'] ?? '', ['played', 'pending', 'excluded'], true) ? $_GET['status'] : '';
$search = is_string($_GET['q'] ?? null) ? trim($_GET['q']) : '';
$filterPlayers = db()->query('SELECT id, name FROM players ORDER BY name COLLATE NOCASE')->fetchAll();
$playerFilter = $limitedPlayerId ?? (filter_input(INPUT_GET, 'player', FILTER_VALIDATE_INT) ?: 0);
$opponentFilter = filter_input(INPUT_GET, 'opponent', FILTER_VALIDATE_INT) ?: 0;

$attachmentFilter = in_array($_GET['attachment'] ?? '', ['with', 'without'], true) ? $_GET['attachment'] : '';
$attachmentCounts=array_column(db()->query('SELECT game_id,COUNT(*) AS total FROM game_attachments WHERE removed_at IS NULL GROUP BY game_id')->fetchAll(),'total','game_id');

$dateFilter = is_string($_GET['date'] ?? null) && validGameDate($_GET['date']) ? $_GET['date'] : '';
$signedDocuments=signedGameDocuments();
foreach ($signedDocuments as $signedGameId=>$documents) $attachmentCounts[$signedGameId]=($attachmentCounts[$signedGameId]??0)+count($documents);
$withdrawn = withdrawnIds();
$allGames = gameRows();
foreach ($allGames as &$item) $item['excluded']=gameExcluded($item,$withdrawn);
unset($item);
$gameDates = [];
foreach ($allGames as $candidate) {
    if ($limitedPlayerId !== null && !in_array($limitedPlayerId, [(int)$candidate['player_a_id'], (int)$candidate['player_b_id']], true)) continue;
    if ($candidate['score_a'] !== null && $candidate['score_b'] !== null && validGameDate((string)$candidate['played_at'])) $gameDates[] = $candidate['played_at'];
}
// Keep an active date selectable even after its last result was corrected or removed.
if ($dateFilter !== '') $gameDates[] = $dateFilter;
$gameDates = array_unique($gameDates);
rsort($gameDates, SORT_STRING);
$games = array_values(array_filter($allGames, static function (array $game) use ($turn, $round, $status, $search, $limitedPlayerId, $playerFilter, $opponentFilter, $attachmentFilter, $attachmentCounts, $dateFilter): bool {
    $played = $game['score_a'] !== null && $game['score_b'] !== null;
    if ($dateFilter !== '' && (!$played || $game['played_at'] !== $dateFilter)) return false;
    $hasAttachment = !empty($attachmentCounts[$game['id']]);
    if ($attachmentFilter === 'with' && !$hasAttachment) return false;
    if ($attachmentFilter === 'without' && $hasAttachment) return false;
    if ($turn && (int)$game['turn_number'] !== $turn) return false;
    if ($round && (int) $game['round_number'] !== $round) return false;
    if ($status === 'excluded' && !$game['excluded']) return false;
    if (in_array($status,['played','pending'],true) && $game['excluded']) return false;
    if ($status === 'played' && !$played) return false;
    if ($status === 'pending' && $played) return false;
    if ($limitedPlayerId !== null && (int) $game['player_a_id'] !== $limitedPlayerId && (int) $game['player_b_id'] !== $limitedPlayerId) return false;
    if ($playerFilter && $opponentFilter && $playerFilter === $opponentFilter) return false;
    foreach ([$playerFilter, $opponentFilter] as $participant) {
        if ($participant && (int)$game['player_a_id'] !== $participant && (int)$game['player_b_id'] !== $participant) return false;
    }
    $query = searchText($search);
    return $query === '' || str_contains(searchText($game['a']), $query) || str_contains(searchText($game['b']), $query);
}));
$totalGames = count($games);
$gamesPerPage = 24;
$pageCount = max(1, (int) ceil($totalGames / $gamesPerPage));
$page = min($pageCount, max(1, filter_input(INPUT_GET, 'page', FILTER_VALIDATE_INT) ?: 1));
$games = array_slice($games, ($page - 1) * $gamesPerPage, $gamesPerPage);
function pageUrl(int $page, int $round, string $status, string $search, int $playerFilter, int $opponentFilter, string $attachmentFilter, string $dateFilter, int $turn): string
{
    $parameters = ['page' => $page];
    if ($turn) $parameters['turn'] = $turn;
    if ($round) $parameters['round'] = $round;
    if ($status !== '') $parameters['status'] = $status;
    if ($search !== '') $parameters['q'] = $search;
    if ($playerFilter) $parameters['player'] = $playerFilter;
    if ($opponentFilter) $parameters['opponent'] = $opponentFilter;
    if ($attachmentFilter !== '') $parameters['attachment'] = $attachmentFilter;
    if ($dateFilter !== '') $parameters['date'] = $dateFilter;
    return 'admin.php?' . http_build_query($parameters);
}
$panelFilterQuery = parse_url(panelReturnUrl(), PHP_URL_QUERY);
$attachmentFilterSuffix = $panelFilterQuery ? '&' . $panelFilterQuery : '';
?>
<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#123e32"><title>Painel · Copa Lago de Pedra</title><link rel="stylesheet" href="admin.css?v=<?= filemtime(__DIR__.'/admin.css') ?>"></head>
<body><a class="skip" href="#jogos">Pular para os jogos</a><main class="admin"><header class="admin-header"><div><p class="eyebrow">PAINEL DE CONTROLE</p><h1>Resultados da I Copa Lago de Pedra</h1><p><?= $limitedPlayerId === null ? 'Cadastre placares e datas. A classificação pública é atualizada no momento do salvamento.' : 'Você está visualizando apenas os jogos de ' . h($currentUser['player_name']) . '.' ?></p></div><div class="header-actions"><div class="signed-user"><span>Conectado como</span><strong><?= h($currentUser['name']) ?></strong><small><?= h($accessLabel) ?></small></div><a class="button button-light" href="index.php">Ver site público</a><a class="button button-outline" href="sumulas-digitais.php">Súmulas digitais</a><?php if (hasFullAccess()): ?><a class="button button-outline" href="avisos.php">Avisos</a><a class="button button-outline" href="desistencias.php">Abandonos</a><a class="button button-outline" href="compromissos.php">Compromisso do returno</a><a class="button button-outline" href="confirmacoes.php">Confirmar partidas</a><?php if (isMasterAdmin()): ?><a class="button button-outline" href="usuarios.php">Usuários</a><?php endif ?><a class="button button-outline" href="backup.php">Backup</a><a class="button button-outline" href="botonistas.php">Botonistas</a><a class="button button-outline" href="denuncias.php">Denúncias</a><a class="button button-outline" href="auditoria.php">Auditoria</a><?php else: ?><a class="button button-outline" href="botonistas.php">Meu nome</a><?php endif ?><form method="post"><button class="button button-outline" name="logout" type="submit">Sair</button></form></div></header>
<?php if ($flash): ?><p class="flash" role="status" aria-live="polite"><?= h($flash) ?></p><?php endif ?>
<?php if ($savedGame): ?><p class="flash"><a class="button button-outline-dark" href="anexos.php?game=<?= h($savedGameId) ?><?= h($attachmentFilterSuffix) ?>">Anexar / consultar súmula: <?= h($savedGame['a']) ?> × <?= h($savedGame['b']) ?></a></p><?php endif ?>
<section class="overview" aria-label="Resumo dos jogos"><article class="metric"><small>COM RESULTADO</small><strong><?= h($summary['playedGames']) ?></strong></article><article class="metric"><small>AGUARDANDO PLACAR</small><strong><?= h($summary['pendingGames']) ?></strong></article><article class="metric"><small>JOGOS NO CALENDÁRIO</small><strong><?= h(count($summary['games'])) ?></strong></article></section>
<section class="toolbar" id="jogos" aria-labelledby="games-title"><h2 id="games-title">Gerenciar jogos</h2><p>Preencha ambos os gols e a data. Depois de salvar, somente administradores podem corrigir ou remover o resultado, informando uma justificativa.</p><form class="filters match-filters" method="get"><label for="player">Botonista<select id="player" name="player"<?= $limitedPlayerId !== null ? ' disabled' : '' ?>><option value="">Todos os botonistas</option><?php foreach ($filterPlayers as $participant): ?><option value="<?= h($participant['id']) ?>"<?= $playerFilter === (int)$participant['id'] ? ' selected' : '' ?><?= $opponentFilter === (int)$participant['id'] && $playerFilter !== $opponentFilter ? ' disabled' : '' ?>><?= h($participant['name']) ?></option><?php endforeach ?></select></label><label for="opponent">Adversário<select id="opponent" name="opponent"><option value="">Todos os adversários</option><?php foreach ($filterPlayers as $participant): ?><option value="<?= h($participant['id']) ?>"<?= $opponentFilter === (int)$participant['id'] ? ' selected' : '' ?><?= $playerFilter === (int)$participant['id'] ? ' disabled' : '' ?>><?= h($participant['name']) ?></option><?php endforeach ?></select></label><label for="q">Buscar botonista<input id="q" name="q" type="search" value="<?= h($search) ?>" placeholder="Digite um nome"></label><label for="turn">Turno<select id="turn" name="turn"><option value="">Todos os turnos</option><option value="1"<?= $turn === 1 ? ' selected' : '' ?>>1º turno</option><option value="2"<?= $turn === 2 ? ' selected' : '' ?>>2º turno — returno</option></select></label><label for="round">Rodada<select id="round" name="round"><option value="">Todas</option><?php for ($i = 1; $i <= 50; $i++): ?><option value="<?= $i ?>"<?= $turn && ($i <= 25 ? 1 : 2) !== $turn ? ' hidden disabled' : '' ?><?= $round === $i ? ' selected' : '' ?>>Rodada <?= $i ?></option><?php endfor ?></select></label><label for="status">Situação<select id="status" name="status"><option value="">Todos</option><option value="pending"<?= $status === 'pending' ? ' selected' : '' ?>>Sem resultado</option><option value="excluded"<?= $status === 'excluded' ? ' selected' : '' ?>>Anulados / cancelados</option><option value="played"<?= $status === 'played' ? ' selected' : '' ?>>Com resultado</option></select></label><label for="attachment">Súmula<select id="attachment" name="attachment" aria-describedby="attachment-filter-help"><option value="">Todos os jogos</option><option value="with"<?= $attachmentFilter === 'with' ? ' selected' : '' ?>>Com súmula</option><option value="without"<?= $attachmentFilter === 'without' ? ' selected' : '' ?>>Sem súmula</option></select></label><label for="game-date">Data do jogo<select id="game-date" name="date"><option value="">Todas as datas</option><?php foreach ($gameDates as $gameDate): ?><option value="<?= h($gameDate) ?>"<?= $dateFilter === $gameDate ? ' selected' : '' ?>><?= h(date('d/m/Y', strtotime($gameDate))) ?></option><?php endforeach ?></select></label><div class="filter-submit"><button class="button button-primary" type="submit">Filtrar jogos</button><a class="button button-outline-dark" href="admin.php">Limpar filtros</a></div></form><p id="attachment-filter-help">Este filtro considera fotos e PDFs anexados, súmulas digitais finalizadas e confirmações com duas assinaturas e aval. Para localizar pendências, combine Com resultado e Sem súmula. Rascunhos não contam.</p></section>
<p class="games-count" role="status"><?= h($totalGames) ?> jogo(s) encontrado(s)<?= $dateFilter !== '' ? ' em ' . h(date('d/m/Y', strtotime($dateFilter))) : '' ?> · exibindo <?= h(count($games)) ?> por página.</p><section class="admin-grid" aria-label="Jogos filtrados"><?php if (!$games): ?><div class="empty">Nenhum jogo encontrado com os filtros informados.</div><?php endif ?><?php foreach ($games as $game): $draft = $dateDraft && (int)$dateDraft['id'] === (int)$game['id'] ? $dateDraft : null; $played = $game['score_a'] !== null && $game['score_b'] !== null; ?><article class="admin-card" id="game-<?= h($game['id']) ?>"><div class="game-meta"><span>Rodada <?= h($game['round_number']) ?> · Jogo <?= h($game['game_number']) ?></span><span class="status<?= $played ? ' played' : '' ?>"><?= $game['excluded'] ? ($played ? 'Anulado por abandono' : 'Cancelado por abandono') : ($played ? 'Com resultado' : 'Sem resultado') ?></span></div><div class="match<?= !$game['excluded'] && (!$played || hasFullAccess()) ? ' sr-only' : '' ?>"><?= h($game['a']) ?> <span aria-hidden="true">×</span> <?= h($game['b']) ?></div><?php if ($game['excluded']): ?><p>Fora dos cálculos por abandono. Registro original: <?= $played ? h($game['score_a'].' × '.$game['score_b']) : 'Sem resultado' ?>. Data: <?= h($game['played_at'] ?? 'Sem data') ?>.</p><p>Correções dependem da restauração administrativa do abandono. Súmulas e anexos foram preservados.</p><?php elseif ($played && !hasFullAccess()): ?><p><strong>Placar: <?= h($game['score_a']) ?> × <?= h($game['score_b']) ?></strong><br>Data: <?= h($game['played_at'] ? date('d/m/Y', strtotime($game['played_at'])) : '—') ?></p><p>Resultado registrado. Para corrigir o placar ou a data, procure a administração.</p><?php else: ?><form class="game-form" method="post"><input type="hidden" name="csrf" value="<?= h(csrf()) ?>"><input type="hidden" name="game_id" value="<?= h($game['id']) ?>"><input type="hidden" name="result_token" value="<?= h($draft ? $draft['result_token'] : panelResultToken($game)) ?>"><div class="score-pair"><label for="a-<?= h($game['id']) ?>"><span><span class="sr-only">Gols de </span><span class="score-name"><?= h($game['a']) ?></span></span><input id="a-<?= h($game['id']) ?>" name="score_a" type="number" min="0" inputmode="numeric" value="<?= h($draft ? $draft['score_a'] : $game['score_a']) ?>"></label><span class="score-cross" aria-hidden="true">×</span><label for="b-<?= h($game['id']) ?>"><span><span class="sr-only">Gols de </span><span class="score-name"><?= h($game['b']) ?></span></span><input id="b-<?= h($game['id']) ?>" name="score_b" type="number" min="0" inputmode="numeric" value="<?= h($draft ? $draft['score_b'] : $game['score_b']) ?>"></label></div><div class="score-tools" hidden><div role="status" class="score-summary"></div><button type="button" class="button button-outline-dark swap-score">⇄ Inverter placar</button></div><label for="date-<?= h($game['id']) ?>">Data do jogo<input id="date-<?= h($game['id']) ?>" name="played_at" type="date" value="<?= h($draft ? '' : $game['played_at']) ?>"></label><?php if ($played): ?><label class="result-reason" for="reason-<?= h($game['id']) ?>">Justificativa da correção ou remoção<textarea id="reason-<?= h($game['id']) ?>" name="reason" rows="2" maxlength="1000" required><?= h($draft ? $draft['reason'] : '') ?></textarea><small>Para remover o resultado, apague os dois gols e informe o motivo.</small></label><?php endif ?><div class="save"><button class="button button-primary" type="submit">Salvar resultado</button><?php if (!$played): ?><a class="button button-qr" href="sumula.php?game=<?= h($game['id']) ?>" target="_blank" aria-label="Escolher súmula impressa ou digital"><span aria-hidden="true">▦</span><span class="sr-only">Gerar </span>Súmula</a><?php endif ?></div></form><?php endif ?><p><a class="button button-outline-dark" href="anexos.php?game=<?= h($game['id']) ?><?= h($attachmentFilterSuffix) ?>"><?= !empty($signedDocuments[$game['id']]) ? 'Ver súmula assinada' : (!empty($attachmentCounts[$game['id']]) ? 'Súmula anexada — ver arquivos' : 'Anexar súmula') ?></a></p></article><?php endforeach ?></section><?php if ($totalGames > $gamesPerPage): ?><nav class="pagination" aria-label="Páginas de jogos"><a class="button button-outline-dark<?= $page === 1 ? ' disabled' : '' ?>"<?= $page === 1 ? ' aria-disabled="true"' : ' href="' . h(pageUrl($page - 1, $round, $status, $search, $playerFilter, $opponentFilter, $attachmentFilter, $dateFilter, $turn)) . '"' ?>>← Anterior</a><span>Página <?= h($page) ?> de <?= h($pageCount) ?></span><a class="button button-outline-dark<?= $page === $pageCount ? ' disabled' : '' ?>"<?= $page === $pageCount ? ' aria-disabled="true"' : ' href="' . h(pageUrl($page + 1, $round, $status, $search, $playerFilter, $opponentFilter, $attachmentFilter, $dateFilter, $turn)) . '"' ?>>Próxima →</a></nav><?php endif ?><?= copaHelpFooter() ?></main>
<dialog id="score-review" aria-labelledby="review-title" aria-describedby="review-outcome review-date">
<h2 id="review-title">Confira o resultado</h2>
<p id="review-game"></p>
<div class="score-pair"><div><span></span><strong></strong></div><span class="score-cross" aria-hidden="true">×</span><div><span></span><strong></strong></div></div>
<p id="review-outcome"></p><p id="review-date"></p>
<div class="review-actions"><button type="button" class="button button-outline-dark" autofocus>Corrigir</button><button type="button" class="button button-primary">Confirmar resultado</button></div>
</dialog>
<script src="game-filters.js?v=<?= filemtime(__DIR__.'/game-filters.js') ?>" defer></script></body></html>
