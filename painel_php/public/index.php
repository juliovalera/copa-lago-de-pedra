<?php

declare(strict_types=1);
require_once dirname(__DIR__) . '/version.php';
require_once dirname(__DIR__) . '/export_ui.php';

/* O visual público usa os mesmos HTML, CSS, JS e imagens do site estático atual. */
$html = file_get_contents(dirname(__DIR__, 2) . '/site/index.html');
if ($html === false) {
    http_response_code(500);
    exit('Não foi possível carregar o modelo do site público.');
}
$html = preg_replace('/(?:src|href)="data\.js(?:\?v=[^"]*)?"/', 'src="data.php"', $html);
$assets = [
    'styles.css' => 'styles.css',
    'app.js' => 'app.js',
    'icon.svg' => 'icon.svg',
    'lago_de_pedra.png' => 'lago_de_pedra_256.png',
    'liga_mogiana.png' => 'liga_mogiana_256.png',
];
$html = preg_replace_callback(
    '/(src|href)="(styles\.css|app\.js|icon\.svg|lago_de_pedra\.png|liga_mogiana\.png)(?:\?v=[^"]*)?"/',
    function (array $m) use ($assets): string {
        $asset = $assets[$m[2]];
        $file = dirname(__DIR__, 2) . '/site/' . $asset;
        return $m[1] . '="asset.php?file=' . $asset . '&v=' . filemtime($file) . '"';
    },
    $html
);
$install = require __DIR__ . '/install-ui.php';
$html = str_replace('<p id="import-date"></p>', '<div class="public-freshness"><p id="import-date"></p><div id="public-refresh" data-endpoint="data.php?format=json"><span id="refresh-status" role="status" aria-live="polite">Conferindo dados…</span><span aria-hidden="true"> · </span><button id="refresh-now" type="button" aria-label="Atualizar resultados agora">↻ Atualizar</button></div></div>', $html);
$html = str_replace('</head>', $install['head'].'</head>', $html);
$html = str_replace('<main id="conteudo">', '<main id="conteudo">'.$install['body'], $html);
$html = str_replace('Fonte: tabela de jogos da competição', 'Fonte: resultados registrados no sistema da competição.', $html);
$downloadLink = '<a class="secondary" data-export-open href="baixar.php" aria-haspopup="dialog" aria-controls="export-dialog">↓ Baixar tabela</a>';
$html = str_replace('<button class="secondary" id="download">↓ Baixar tabela</button>', str_replace('data-export-open', 'id="download" data-export-open', $downloadLink), $html);
$gamesHeading = '<div class="panel-heading"><div><h2 id="games-title">Tabela de jogos</h2><p>Turno e returno. Consulte os placares e os confrontos de cada botonista.</p></div>';
$html = str_replace($gamesHeading.'</div>', $gamesHeading.$downloadLink.'</div>', $html);
$html = str_replace('</head>', exportAssets().'</head>', $html);
$html = str_replace('</body>', '<dialog class="export-dialog" id="export-dialog" aria-labelledby="export-title"><div class="dialog-top"><h2 id="export-title">Baixar tabela</h2><button class="icon-button" type="button" data-export-close aria-label="Fechar opções de download" autofocus>×</button></div>'.exportForm().'</dialog></body>', $html);
$html = str_replace('</footer>', '<a class="panel-access" href="denuncia.php">Ouvidoria</a><a class="panel-access" href="admin.php">Painel</a><a class="panel-access" href="guia.php">Ajuda</a>' . copaVersionButton() . '</footer>', $html);
$sumulaModal = <<<'HTML'
<dialog id="sumula-login-dialog" aria-labelledby="sumula-login-title"><div class="dialog-top"><span class="eyebrow dark">SÚMULA DA PARTIDA</span><button id="close-sumula-login" class="icon-button" type="button" aria-label="Fechar">×</button></div><h2 id="sumula-login-title">Gerar súmula com QR</h2><p id="sumula-login-game" class="player-subtitle"></p><p class="player-subtitle">Informe seu login ou e-mail e senha. O acesso será liberado somente se sua conta tiver permissão para este jogo.</p><p id="sumula-login-error" class="sumula-login-error" role="alert" hidden></p><form id="sumula-login-form"><input id="sumula-login-game-id" name="game_id" type="hidden"><label>Login ou e-mail<input id="sumula-login-name" name="login" type="text" autocomplete="username" required autofocus></label><label>Senha<input id="sumula-login-password" name="password" type="password" autocomplete="current-password" required></label><div class="dialog-actions"><button class="primary" type="submit">Gerar súmula</button></div></form></dialog>
HTML;
$html = str_replace('</body>', '<script>window.COPA_SUMULA_LOGIN = { endpoint: "sumula-login.php" };</script>' . $sumulaModal . copaCredits() . '</body>', $html);
header('Content-Type: text/html; charset=utf-8');
$html = str_replace('</head>', '<link rel="stylesheet" href="notices.css?v='.COPA_VERSION_NUMBER.'"><script defer src="notices.js?v='.COPA_VERSION_NUMBER.'"></script></head>', $html);
echo $html;
