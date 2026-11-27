<?php
declare(strict_types=1);
session_start();require dirname(__DIR__).'/db.php';require dirname(__DIR__).'/commitments.php';
initialiseDatabase();requirePanelAccess();
if(!hasFullAccess()){http_response_code(403);exit('Acesso exclusivo da administração.');}
initialiseCommitments();header('Cache-Control: no-store');header('Referrer-Policy: no-referrer');header('X-Robots-Tag: noindex, nofollow');
function h(mixed $v): string{return htmlspecialchars((string)$v,ENT_QUOTES,'UTF-8');}
$csrf=$_SESSION['commitment_admin_csrf']??=bin2hex(random_bytes(32));$error='';
$body=commitmentDefaultText();$deadline=date('Y-m-d').'T23:59';
if($_SERVER['REQUEST_METHOD']==='POST'){
    try{
        if(!is_string($_POST['csrf']??null)||!hash_equals($csrf,$_POST['csrf']))throw new InvalidArgumentException('Solicitação inválida. Reabra o painel.');
        $action=$_POST['action']??'';$id=is_string($_POST['id']??null)?$_POST['id']:'';
        if($action==='create'){
            $body=is_string($_POST['body']??null)?$_POST['body']:'';$deadline=is_string($_POST['deadline']??null)?$_POST['deadline']:'';
            if(($_POST['reviewed']??'')!=='1')throw new InvalidArgumentException('Confira o texto e confirme o início da coleta.');
            $id=commitmentCreate($body,$deadline);
        }elseif($action==='issue'){
            $token=commitmentIssue($id,is_string($_POST['full_name']??null)?$_POST['full_name']:'');$r=commitmentGet($id);$_SESSION['commitment_new_link']=['token'=>$token,'name'=>commitmentName($r),'campaign'=>$r['campaign_id']];$id=$r['campaign_id'];
        }elseif($action==='close'){commitmentClose($id);}else throw new InvalidArgumentException('Ação inválida.');
        header('Location: compromissos.php?id='.rawurlencode($id));exit;
    }catch(InvalidArgumentException $e){$error=$e->getMessage();}catch(Throwable $e){$error='Não foi possível concluir. Confira a situação antes de tentar novamente.';}
}
$campaigns=db()->query('SELECT * FROM commitment_campaigns ORDER BY version DESC,created_at DESC')->fetchAll();
$id=is_string($_GET['id']??null)?$_GET['id']:($campaigns[0]['id']??'');$campaign=null;
foreach($campaigns as $c)if($c['id']===$id)$campaign=$c;
$rows=[];if($campaign){$q=db()->prepare('SELECT * FROM commitment_signers WHERE campaign_id=? ORDER BY player_name');$q->execute([$id]);$rows=$q->fetchAll();}
$signed=count(array_filter($rows,static fn($r)=>$r['signed_at']!==null && $r['response']!=='no'));
$declined=count(array_filter($rows,static fn($r)=>$r['response']==='no'));
$pending=count($rows)-$signed-$declined;
$link=$_SESSION['commitment_new_link']??null;unset($_SESSION['commitment_new_link']);$excluded=withdrawnIds();
?>
<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Compromisso do returno</title><link rel="stylesheet" href="admin.css"><link rel="stylesheet" href="commitments.css?v=<?= copaVersion() ?>"><script src="confirmations.js" defer></script></head><body><main class="admin commitment-page">
<a class="button button-outline-dark" href="admin.php">Voltar ao painel</a><h1>Compromisso do returno</h1><p>Prepare a carta, envie os links em conversa privada e acompanhe as respostas. Pendências não significam abandono e não alteram jogos, resultados ou pontuação.</p>
<?php if($error):?><p class="error" role="alert"><?= h($error) ?></p><?php endif ?>
<details class="admin-card"<?= !$campaign || $error?' open':'' ?>><summary><strong>Preparar nova carta</strong></summary><form method="post"><input type="hidden" name="csrf" value="<?= h($csrf) ?>"><label>Texto para os participantes<textarea name="body" rows="3" maxlength="3000" required><?= h($body) ?></textarea></label><label>Prazo para responder (horário de São Paulo)<input type="datetime-local" name="deadline" value="<?= h($deadline) ?>" required></label><p>O texto e o prazo ficam preservados ao iniciar. Confira o nome completo ao gerar cada link; após a resposta, ele também fica preservado. Uma nova versão encerra a coleta anterior, preserva seu histórico e exige novas respostas. Entram os participantes sem abandono registrado na data da criação.</p><label class="commitment-consent"><input type="checkbox" name="reviewed" value="1" required>Conferi o texto e o prazo e autorizo iniciar esta coleta.</label><button class="button button-primary" name="action" value="create">Iniciar coleta desta carta</button></form></details>
<?php if($campaign): ?>
<form method="get"><label>Consultar versão<select name="id"><?php foreach($campaigns as $c):?><option value="<?= h($c['id']) ?>"<?= $c['id']===$id?' selected':'' ?>>Versão <?= h($c['version']) ?> — <?= h(date('d/m/Y H:i',strtotime($c['created_at']))) ?></option><?php endforeach ?></select></label><button class="button button-outline-dark">Consultar</button></form>
<section class="admin-card"><h2>Carta versão <?= h($campaign['version']) ?></h2><div class="commitment-body"><?= h($campaign['body']) ?></div><p>Prazo: <?= h(date('d/m/Y H:i',(int)$campaign['deadline'])) ?> — horário de São Paulo.<br><?= !$campaign['active']?'Coleta encerrada':((int)$campaign['deadline']<time()?'Prazo encerrado':'Coleta aberta') ?></p><strong><?= $signed ?> confirmaram · <?= $declined ?> não poderão continuar · <?= $pending ?> ainda não responderam.</strong><p>Responder Não ou não responder não registra abandono nem altera resultados. Respostas e cartas antigas ficam reservadas à administração. Para usar o texto simplificado em uma coleta antiga, prepare uma nova carta; o texto anterior permanece preservado.</p>
<?php if($campaign['active']):?><form method="post"><input type="hidden" name="csrf" value="<?= h($csrf) ?>"><input type="hidden" name="id" value="<?= h($id) ?>"><button class="button button-outline-dark" name="action" value="close">Encerrar coleta e invalidar links pendentes</button></form><?php endif ?></section>
<?php if($link && $link['campaign']===$id):$url=rtrim(config()['base_url'],'/').'/assinar-compromisso.php?t='.$link['token'];?><section class="admin-card"><h2>Link de <?= h($link['name']) ?></h2><p>Copie agora: o link completo aparece somente após a emissão. Envie apenas ao participante indicado. Quem possui o link pode responder em seu nome; não o publique no grupo.</p><input id="commitment-link" value="<?= h($url) ?>" readonly aria-label="Link individual"><button type="button" class="button button-primary" data-copy="commitment-link">Copiar link</button><p id="copy-status" role="status"></p></section><?php endif ?>
<div class="commitment-list"><?php foreach($rows as $r):?><article class="admin-card"><h3><?= h(commitmentName($r)) ?></h3><?php if($r['full_name']!==null && $r['full_name']!==$r['player_name']): ?><p>Na classificação: <?= h($r['player_name']) ?></p><?php endif ?><?php if($r['signed_at']):?><p><?= $r['response']==='no'?'Não poderá continuar':'Confirmou' ?> em <?= h(date('d/m/Y H:i',strtotime($r['signed_at']))) ?>.</p><a class="button button-outline-dark" href="carta-compromisso.php?id=<?= h($r['id']) ?>">Ver resposta / salvar PDF</a><?php else:?><p>Ainda não respondeu<?= in_array((int)$r['player_id'],$excluded,true)?' — participante com abandono registrado':'' ?>.</p><?php if($campaign['active'] && (int)$campaign['deadline']>=time() && !in_array((int)$r['player_id'],$excluded,true)):?><form method="post"><input type="hidden" name="csrf" value="<?= h($csrf) ?>"><input type="hidden" name="id" value="<?= h($r['id']) ?>"><label>Nome completo do participante<input name="full_name" required minlength="3" maxlength="100" autocomplete="off" value="<?= h(($_SERVER['REQUEST_METHOD']==='POST' && ($_POST['action']??'')==='issue' && ($_POST['id']??'')===$r['id'] && is_string($_POST['full_name']??null)) ? $_POST['full_name'] : ($r['full_name'] ?? commitmentSuggestedName((int)$r['player_id']))) ?>"></label><small>Confira ou corrija o nome que aparecerá na resposta e no PDF. Esta correção vale apenas para esta coleta. Ao substituir o link, o anterior deixa de funcionar.</small><button class="button button-primary" name="action" value="issue"><?= $r['token_hash']?'Substituir link anterior':'Gerar link individual' ?></button></form><?php endif ?><?php endif ?></article><?php endforeach ?></div><?php endif ?><?= copaHelpFooter() ?></main></body></html>
