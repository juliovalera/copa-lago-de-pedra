<?php
declare(strict_types=1);
session_start();
require dirname(__DIR__).'/db.php';
require dirname(__DIR__).'/notices.php';
initialiseDatabase();
requirePanelAccess();
if (!hasFullAccess()) { http_response_code(403); exit('Acesso exclusivo da administração.'); }
header('Cache-Control: no-store');
initNotices();
function h(mixed $v): string { return htmlspecialchars((string)$v, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8'); }
$csrf = $_SESSION['notice_csrf'] ??= bin2hex(random_bytes(32));
$error = '';
$edit = [];
if ($_SERVER['REQUEST_METHOD']==='POST') {
    if (!is_string($_POST['csrf']??null) || !hash_equals($csrf,$_POST['csrf'])) {
        http_response_code(400); exit('Solicitação inválida. Reabra a página.');
    }
    $end = isset($_POST['end']);
    $edit = array_filter($_POST,'is_string');
    try {
        saveNotice((int)($edit['id']??0),(int)($edit['revision']??0),trim($edit['title']??''),
            trim($edit['body']??''),$edit['until']??'', $end);
        $_SESSION['notice_success'] = $end ? 'Aviso encerrado.' : 'Aviso publicado.';
        header('Location: avisos.php',true,303); exit;
    } catch (InvalidArgumentException $e) { $error = $e->getMessage(); }
    if ($end) $edit = [];
} elseif (isset($_GET['edit'])) {
    $query = db()->prepare('SELECT * FROM notices WHERE id=?');
    $query->execute([(int)$_GET['edit']]);
    $edit = $query->fetch(PDO::FETCH_ASSOC);
    if (!$edit) { http_response_code(404); exit('Aviso não encontrado.'); }
    if ($edit['expires']>time() && !$edit['ended']) $edit['until']=noticeDate((int)$edit['expires'],'Y-m-d\TH:i');
}
$rows = db()->query('SELECT * FROM notices ORDER BY id DESC')->fetchAll(PDO::FETCH_ASSOC);
$active = count(publicNotices());
?>
<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Avisos · Copa Lago de Pedra</title><link rel="stylesheet" href="admin.css"><link rel="stylesheet" href="notices.css">
<script defer src="notices.js"></script></head>
<body><main class="admin notice-admin">
<header class="admin-header"><div><p class="eyebrow">ADMINISTRAÇÃO</p><h1>Avisos</h1>
<p><?= $active ?> de 2 avisos ativos na página pública</p></div><a class="button button-outline" href="admin.php">Voltar ao painel</a></header>
<?php if ($error): ?><p role="alert"><?= h($error) ?></p><?php endif ?>
<?php if (isset($_SESSION['notice_success'])): ?><p role="status"><?= h($_SESSION['notice_success']) ?></p><?php unset($_SESSION['notice_success']); endif ?>
<section class="admin-card"><h2><?= empty($edit['id'])?'Novo aviso':'Editar aviso' ?></h2>
<form method="post" id="notice-editor">
<input type="hidden" name="csrf" value="<?= h($csrf) ?>">
<input type="hidden" name="id" value="<?= (int)($edit['id']??0) ?>">
<input type="hidden" name="revision" value="<?= (int)($edit['revision']??0) ?>">
<label>Título (até 100 caracteres)<input name="title" maxlength="100" required value="<?= h($edit['title']??'') ?>"></label>
<label for="message">Mensagem (até 1.500 caracteres)</label>
<div class="notice-actions"><button class="button button-outline-dark" type="button" id="bold">Negrito</button>
<button class="button button-outline-dark" type="button" id="link">Inserir link</button></div>
<small>Selecione um trecho para formatar. Você também pode digitar ou colar emojis. 😊</small>
<textarea id="message" name="body" rows="5" maxlength="1500" required><?= h($edit['body']??'') ?></textarea>
<label>Exibir até (horário de Brasília)<input name="until" type="datetime-local" required value="<?= h($edit['until']??'') ?>"></label>
<h3>Prévia</h3><div id="notice-preview"></div>
<div class="notice-actions"><button class="button button-primary">Publicar agora</button>
<?php if (!empty($edit['id'])): ?><a class="button button-outline-dark" href="avisos.php">Cancelar</a><?php endif ?></div>
</form></section>
<section class="admin-card"><h2>Avisos e histórico</h2>
<?php if (!$rows): ?><p>Nenhum aviso publicado.</p><?php endif ?>
<?php foreach ($rows as $row): $summary=noticeSummary($row); ?>
<article><h3><?= h($row['title']) ?></h3>
<p><?= $summary['status'] ?> · <?= $row['ended']?'Encerrado em '.noticeDate((int)$row['ended']):'Prazo de exibição até '.$summary['prazo'] ?></p>
<div class="notice-actions"><a class="button button-outline-dark" href="?edit=<?= (int)$row['id'] ?>"><?= $summary['status']==='Ativo'?'Editar':'Editar e republicar' ?></a>
<?php if ($summary['status']==='Ativo'): ?><form method="post">
<input type="hidden" name="csrf" value="<?= h($csrf) ?>"><input type="hidden" name="id" value="<?= (int)$row['id'] ?>">
<input type="hidden" name="revision" value="<?= (int)$row['revision'] ?>">
<button class="button button-outline-dark" name="end" value="1">Encerrar agora</button></form><?php endif ?></div></article>
<?php endforeach ?></section>
<?= copaHelpFooter() ?>
</main></body></html>
