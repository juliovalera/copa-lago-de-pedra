<?php
declare(strict_types=1);
session_start();require dirname(__DIR__).'/db.php';require dirname(__DIR__).'/commitments.php';
initialiseDatabase();initialiseCommitments();header('Cache-Control: no-store');header('Referrer-Policy: no-referrer');header('X-Robots-Tag: noindex, nofollow');header('X-Content-Type-Options: nosniff');
function h(mixed $v): string{return htmlspecialchars((string)$v,ENT_QUOTES,'UTF-8');}
$row=null;$error='';$done=false;
try{
    if(isset($_GET['t'])){
        $grant=commitmentGrant(is_string($_GET['t'])?$_GET['t']:'');session_regenerate_id(true);$_SESSION['commitment_grants'][$grant['id']]=$grant;
        header('Location: assinar-compromisso.php?id='.$grant['id']);exit;
    }
    if(isset($_GET['done']) && !empty($_SESSION['commitment_done'])){$done=true;unset($_SESSION['commitment_done']);}
    else{
        $id=is_string($_GET['id']??null)?$_GET['id']:'';$grant=$_SESSION['commitment_grants'][$id]??null;
        if(!$grant)throw new InvalidArgumentException('Abra o link individual enviado pela organização.');
        $row=commitmentCheck($grant);
    }
}catch(InvalidArgumentException $e){http_response_code(403);$error=$e->getMessage();}
$csrf=$_SESSION['commitment_sign_csrf']??=bin2hex(random_bytes(32));
if($row && $_SERVER['REQUEST_METHOD']==='POST'){
    try{
        if(!is_string($_POST['csrf']??null)||!hash_equals($csrf,$_POST['csrf']))throw new InvalidArgumentException('Solicitação inválida. Reabra o link.');
        commitmentSign($grant,is_string($_POST['signature']??null)?$_POST['signature']:'',($_POST['consent']??'')==='1');
        unset($_SESSION['commitment_grants'][$id]);$_SESSION['commitment_done']=true;header('Location: assinar-compromisso.php?done=1');exit;
    }catch(InvalidArgumentException $e){$error=$e->getMessage();}catch(Throwable $e){$error='Não foi possível salvar. Reabra o link para conferir a situação.';}
}
?>
<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Compromisso com o returno</title><link rel="stylesheet" href="admin.css"><link rel="stylesheet" href="digital.css"><link rel="stylesheet" href="commitments.css?v=<?= copaVersion() ?>"><script src="confirmations.js" defer></script></head><body><main class="admin commitment-page"><h1>Compromisso com o segundo turno</h1>
<?php if($done):?><p class="flash" role="status">Seu compromisso foi registrado. Obrigado por participar! A organização poderá consultar sua carta assinada.</p><?php endif ?>
<?php if($error):?><p class="error" role="alert"><?= h($error) ?></p><?php endif ?>
<?php if($row):?><article class="admin-card"><h2><?= h($row['player_name']) ?></h2><p>Este link é pessoal. Se este não é seu nome, não assine e avise a organização.</p><p>Carta versão <?= h($row['version']) ?> · Prazo: <?= h(date('d/m/Y H:i',(int)$row['deadline'])) ?> (São Paulo).</p><div class="commitment-body"><?= h($row['body']) ?></div><p>A administração terá acesso à sua carta e à sua assinatura.</p>
<form method="post" id="confirmation-sign"><input type="hidden" name="csrf" value="<?= h($csrf) ?>"><input type="hidden" name="signature" value="[]"><div class="signature-grid"><fieldset><legend>Sua assinatura</legend><canvas width="1000" height="500" aria-label="Assine com o dedo ou mouse"></canvas><button type="button" class="button button-outline-dark" data-clear-signature>Limpar assinatura</button></fieldset></div><p id="signature-status" role="status">Assine com o dedo ou mouse. Se precisar, peça ajuda à organização.</p><label class="commitment-consent"><input type="checkbox" name="consent" value="1" required>Li a carta e confirmo meu compromisso.</label><button class="button button-primary">Confirmar e salvar assinatura</button></form></article><?php endif ?><?= copaHelpFooter() ?></main></body></html>
