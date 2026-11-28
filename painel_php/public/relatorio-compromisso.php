<?php
declare(strict_types=1);
session_start();require dirname(__DIR__).'/db.php';require dirname(__DIR__).'/commitments.php';
initialiseDatabase();requirePanelAccess();
if(!hasFullAccess()){http_response_code(403);exit('Acesso exclusivo da administração.');}
initialiseCommitments();header('Cache-Control: no-store');header('Referrer-Policy: no-referrer');header('X-Robots-Tag: noindex, nofollow');
function h(mixed $v): string{return htmlspecialchars((string)$v,ENT_QUOTES,'UTF-8');}
$id=is_string($_GET['id']??null)?$_GET['id']:'';
$q=db()->prepare('SELECT c.*,'.commitmentDeadlineSql().' AS current_deadline FROM commitment_campaigns c WHERE c.id=?');$q->execute([$id]);$campaign=$q->fetch();
if(!$campaign){http_response_code(404);exit('Coleta não encontrada.');}
$q=db()->prepare('SELECT player_name,full_name,signed_at,response FROM commitment_signers WHERE campaign_id=? ORDER BY COALESCE(full_name,player_name) COLLATE NOCASE');$q->execute([$id]);$rows=$q->fetchAll();
$groups=['yes'=>[],'no'=>[],'pending'=>[]];
foreach($rows as $r)$groups[$r['signed_at']===null?'pending':($r['response']==='no'?'no':'yes')][]=$r;
$total=count($rows);$answered=count($groups['yes'])+count($groups['no']);$percent=$total?round(100*$answered/$total,1):0;
$labels=['yes'=>'Confirmaram','no'=>'Não poderão continuar','pending'=>'Aguardando resposta'];
$symbols=['yes'=>'✓','no'=>'×','pending'=>'…'];
$generated=date('d/m/Y H:i');$deadline=date('d/m/Y H:i',(int)$campaign['current_deadline']);
$state=!$campaign['active']?'Coleta encerrada':((int)$campaign['current_deadline']<time()?'Prazo encerrado':'Coleta aberta');
$message="*Copa Lago de Pedra - Compromisso com o campeonato*\n\n";
foreach($labels as $key=>$label)$message.=$label.': '.count($groups[$key])."\n";
$message.="\nResponderam: $answered de $total (".number_format($percent,1,',','.')."%).\nPrazo: $deadline (São Paulo).\n$state.\n\nQuem ainda não respondeu está pendente; isso não significa abandono.\nResumo de $generated (São Paulo).";
?>
<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Resumo do compromisso - Copa Lago de Pedra</title><link rel="stylesheet" href="admin.css"><link rel="stylesheet" href="commitment-report.css?v=<?= copaVersion() ?>"><script src="commitment-report.js" defer></script></head><body>
<nav class="report-actions" aria-label="Ações do relatório"><a class="button button-outline-dark" href="compromissos.php?id=<?= h($id) ?>">Voltar</a><button class="button button-primary" type="button" data-report-print>Imprimir / salvar PDF</button><p>Para baixar o documento, escolha <strong>Salvar como PDF</strong> na janela de impressão. Use papel A4 e desative os cabeçalhos e rodapés do navegador.</p><details><summary>Compartilhar resumo no WhatsApp</summary><p>Confira o texto abaixo. O envio só acontece quando você escolher o contato ou grupo e confirmar no WhatsApp.</p><textarea id="report-message" rows="12" readonly aria-label="Resumo para compartilhar"><?= h($message) ?></textarea><div class="report-buttons"><button class="button button-outline-dark" type="button" data-report-copy>Copiar mensagem</button><a class="button button-primary" href="https://wa.me/?text=<?= h(rawurlencode($message)) ?>" target="_blank" rel="noopener noreferrer">Abrir WhatsApp</a></div><p id="report-copy-status" role="status"></p></details><p id="report-print-status" role="status"></p></nav>
<main class="report-paper"><table class="report-table"><thead><tr><td colspan="2"><header class="report-header"><img src="asset.php?file=lago_de_pedra_256.png" alt="Copa Lago de Pedra"><div><strong>I COPA LAGO DE PEDRA</strong><span>Futebol de botão</span><h1>Compromisso com o campeonato</h1></div><img src="asset.php?file=liga_mogiana_256.png" alt="Liga Mogiana"></header></td></tr></thead><tbody>
<tr><td colspan="2" class="report-overview"><p class="report-meta">Carta versão <?= h($campaign['version']) ?> · <?= h($state) ?></p><div class="report-cards"><?php foreach($labels as $key=>$label):?><div class="report-card report-<?= $key ?>"><span><?= $symbols[$key] ?> <?= h($label) ?></span><strong><?= count($groups[$key]) ?></strong></div><?php endforeach ?></div><p><strong><?= h(number_format($percent,1,',','.')) ?>% responderam</strong> · <?= $answered ?> de <?= $total ?> participantes</p><progress max="100" value="<?= $percent ?>" aria-label="Percentual de participantes que responderam"><?= $percent ?>%</progress><p class="report-note">Aguardando resposta não significa abandono. O percentual considera respostas Sim e Não.</p><p><strong>Prazo atual:</strong> <?= h($deadline) ?> (São Paulo)<br><strong>Relatório emitido:</strong> <?= h($generated) ?> (São Paulo)</p></td></tr>
<?php foreach($labels as $key=>$label):?><tr class="report-group"><th colspan="2" scope="colgroup"><?= $symbols[$key] ?> <?= h($label) ?> <span>(<?= count($groups[$key]) ?>)</span></th></tr>
<?php if(!$groups[$key]):?><tr><td colspan="2">Nenhum participante nesta situação.</td></tr><?php else:?><tr class="report-columns"><th scope="col">Participante</th><th scope="col">Resposta em (São Paulo)</th></tr><?php foreach($groups[$key] as $r):?><tr class="report-player"><td><?= h(commitmentName($r)) ?></td><td><?= $r['signed_at']?h(date('d/m/Y H:i',strtotime($r['signed_at']))):'Ainda não respondeu' ?></td></tr><?php endforeach ?><?php endif ?><?php endforeach ?>
<tr><td colspan="2" class="report-note">Retrato da coleta na data de emissão. Registros antigos mantêm o nome informado na época. Para consultar novas respostas, abra o relatório novamente.</td></tr>
</tbody></table></main></body></html>
