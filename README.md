# ⚽ Copa Lago de Pedra

**Classificação, jogos e súmulas de futebol de botão — em um site pensado para o celular.**

![PHP 8.2+](https://img.shields.io/badge/PHP-8.2%2B-777BB4)
![SQLite](https://img.shields.io/badge/Banco-SQLite-003B57)
![Licença MIT](https://img.shields.io/badge/Licen%C3%A7a-MIT-green)

Sistema da I Copa Lago de Pedra, desenvolvido por **Júlio César Valera**. A versão PHP reúne consulta pública, registro de resultados, súmulas com QR Code, contas de usuários e auditoria. Não exige Node.js, Composer ou um servidor MySQL.

> Este repositório contém código e uma demonstração com nomes fictícios. Não contém o banco da competição, resultados reais, contas de usuários, senhas ou configurações da hospedagem.

## 🧭 Por onde começar

- **Quero testar:** siga [Executar no computador](#-executar-no-computador).
- **Quero hospedar:** veja [Publicação](#-publicação).
- **Quero aprender a usar:** abra o **Ajuda** (guia de uso) pelo link no site ou painel.
- **Quero desenvolver:** consulte [Estrutura](#-estrutura) e [Testes](#-testes).
- **Quero ver o que mudou:** leia o [histórico de versões](CHANGELOG.md).

## ✨ O que o sistema faz

| Recurso | Como ajuda |
| --- | --- |
| Classificação automática | Vitória vale 3 pontos e empate vale 1. Critérios: pontos, vitórias, saldo de gols e gols marcados. |
| Tabela de jogos | Filtros por botonista, rodada e situação; favoritos ficam no próprio dispositivo, vinculados ao identificador do jogador(a) para resistir a correções de nome. |
| Evolução | Gráfico e tabela de posições e pontos ao final de cada data com jogos. |
| Súmula imprimível | Permite escolher a data da partida e gerar um QR para registrar o resultado nessa data. |
| Contas e permissões | Botonistas cuidam de seus jogos; administradores têm responsabilidades distintas. |
| E-mails | Convites, avisos de resultados aos jogadores e cópias configuráveis ao organizador. |
| Auditoria | Histórico das alterações, autoria, dados anteriores e novos; controle de falhas de e-mail. |
| Acessibilidade | Layout responsivo, aumento de fonte, contraste, navegação por teclado e guia em linguagem simples. |

```mermaid
flowchart LR
    A[Consulta pública] --> B[Classificação e jogos]
    C[Painel ou QR da súmula] --> D[Resultado salvo no SQLite]
    D --> B
    D --> E[Evolução por data]
    D --> F[Auditoria e avisos por e-mail]
```

## 🛠 Requisitos

- PHP **8.2 ou superior**, com **PDO SQLite**, **SQLite3** e **OpenSSL** habilitados.
- Permissão de escrita na pasta `painel_php/data/` para o processo do PHP.
- Serviço SMTP para enviar convites e notificações.
- Navegador atualizado. O front-end usa HTML, CSS e JavaScript sem etapa de compilação.

Confira as extensões com `php -m`. Configure certificados confiáveis no PHP para conexões SMTP com TLS; não desative a verificação de certificados.

## 🚀 Executar no computador

### 1. Baixe o código

```bash
git clone https://github.com/juliovalera/copa-lago-de-pedra.git
cd copa-lago-de-pedra
```

### 2. Crie sua configuração privada

Copie `painel_php/config.example.php` para `painel_php/config.php`. No PowerShell:

```powershell
Copy-Item painel_php/config.example.php painel_php/config.php
$env:COPA_ADMIN_PASSWORD = "SUBSTITUA-POR-UMA-SENHA-FORTE-E-EXCLUSIVA"
$env:COPA_BASE_URL = "http://localhost:8080"
```

No Linux/macOS, use `cp` para copiar o arquivo e `export COPA_ADMIN_PASSWORD='sua-senha'` para definir a variável. Também é possível preencher os valores diretamente no `config.php`, que está excluído do Git.

**Não utilize o texto de exemplo como senha real.** Sem uma senha configurada, o acesso principal não é liberado.

### 3. Crie uma demonstração opcional

Em uma instalação nova e vazia:

```bash
php painel_php/seed-demo.php --demo
```

Esse comando cria **26 botonistas fictícios e 650 jogos**, em turno e returno. Não cria usuários, resultados nem envia e-mails. Recusa a execução se encontrar jogadores, jogos, usuários ou auditoria no banco. Não execute em produção.

### 4. Inicie o site

```bash
php -S localhost:8080 -t painel_php/public
```

| Endereço local | Tela |
| --- | --- |
| `http://localhost:8080/` | Consulta pública |
| `http://localhost:8080/admin.php` | Painel |
| `http://localhost:8080/guia.php` | Guia de uso |

No primeiro acesso ao painel, **deixe “Login ou e-mail” vazio** e informe a senha principal que configurou. Depois, use **Usuários** para cadastrar contas e enviar convites.

> A pasta `site/` fornece os recursos visuais usados pelo PHP. Abrir `site/index.html` diretamente não substitui o site PHP; os dados são fornecidos por `painel_php/public/data.php`.

## 👥 Quem pode fazer o quê?

| Perfil | Acesso |
| --- | --- |
| Visitante | Consulta classificação, jogos, evolução e guia. |
| Botonista | Registra resultados e gera súmulas dos jogos vinculados; corrige seu nome. |
| Administrador | Gerencia resultados e nomes, consulta auditoria permitida e cria/baixa backups. |
| Administrador máximo | Usa a senha principal da configuração; gerencia usuários, privilégios, restauração, reenvio de avisos e logs de autenticação. |

Cinco tentativas incorretas em 15 minutos causam bloqueio temporário de 15 minutos para a combinação de conta e IP. Desativar uma conta cancela seus convites pendentes.

## 📧 Configurar os e-mails

Preencha o bloco `smtp` do arquivo privado ou use estas variáveis:

| Variável | Exemplo ou finalidade |
| --- | --- |
| `COPA_SMTP_HOST` | Servidor do seu provedor |
| `COPA_SMTP_PORT` | `587` para STARTTLS, ou `465` para SSL |
| `COPA_SMTP_ENCRYPTION` | `tls` ou `ssl` |
| `COPA_SMTP_USERNAME` | Usuário SMTP |
| `COPA_SMTP_PASSWORD` | Senha SMTP |
| `COPA_SMTP_FROM_EMAIL` | Remetente autorizado pelo provedor |
| `COPA_SMTP_FROM_NAME` | Nome que aparece como remetente |
| `COPA_NOTIFY_EMAIL` | Destinatário das cópias ao organizador; opcional |

Os avisos aos jogadores usam o e-mail da conta vinculada a cada participante. Desde a versão 1.38, o campo `users.role` separa permissão de acesso de `users.player_id`: um administrador também pode ser vinculado ao seu botonista sem perder acesso aos demais jogos. A migração preserva os níveis existentes; o acesso principal escolhe explicitamente os novos vínculos em **Usuários → Alterar privilégios**. A organização também recebe avisos de ações administrativas, no endereço configurado. Um mesmo destinatário recebe apenas uma mensagem por evento. A Auditoria apresenta endereço, status e tentativas de cada envio, sem garantir entrega na caixa de entrada. Gerar ou reemitir uma súmula também avisa os dois jogadores, com confronto e data, sem divulgar o token do QR. Resultados novos, corrigidos ou removidos geram avisos; salvar sem mudança não gera outro envio. Falhas de SMTP não desfazem o resultado e podem ser tratadas na Auditoria pelo administrador máximo. Os avisos são enviados logo após salvar, com o SMTP configurado, sem precisar de tarefas agendadas. Se o envio falhar, o administrador máximo pode tentar novamente pela Auditoria. A resposta pode demorar enquanto o servidor de e-mail é consultado.

**Atualização de instalações anteriores:** configure `notification_email` no `config.php` ou `COPA_NOTIFY_EMAIL` para manter as cópias ao organizador. O endereço deixou de ficar fixo no código. Sem esse valor, apenas as cópias ao organizador ficam desativadas.

### Avisos de alteração de cadastro

O titular recebe aviso ao alterar nome, e-mail ou definir/redefinir senha pelo convite. O administrador máximo edita nome e e-mail em **Usuários**. A troca de e-mail avisa o endereço antigo e o novo e cancela convites antigos. Correções do nome do botonista também avisam as contas vinculadas. Senhas e tokens não aparecem nos avisos.

## 🌐 Publicação

1. Faça backup dos dados e da configuração da instalação existente.
2. Envie o código mantendo `painel_php/` e `site/` como pastas irmãs.
3. Configure a raiz pública do servidor para **`painel_php/public/`**. Os recursos de `site/` são servidos por uma lista permitida em `asset.php`.
4. Crie o `config.php` privado e configure a senha, SMTP, diretório do banco e `base_url` com o endereço HTTPS completo, incluindo o subdiretório quando houver.
5. Permita escrita apenas onde necessário para o banco e backups. Em hospedagens usuais, arquivos de código usam `0644` e diretórios `0755`; as pastas de dados dependem do usuário do servidor. Não utilize `0777` como solução padrão.
6. Abra o site e confira login, classificação e e-mails com contas de teste.

**Atualizações:** substitua o código preservando `config.php` e `data/`. As mudanças de estrutura do SQLite são aplicadas pela aplicação ao inicializar. Nunca sobrescreva o banco de produção com a demonstração.

Se a hospedagem não permitir definir a raiz pública, configure regras específicas para negar acesso HTTP a configurações, bancos, backups, testes e scripts privados. O `.htaccess` de `data/` protege esse diretório no Apache quando permitido; Nginx exige configuração equivalente.

GitHub armazena o código. **GitHub Pages não executa PHP nem SQLite**: utilize hospedagem com suporte a PHP para o sistema funcionar.

## 🧩 Estrutura

```text
painel_php/
├── config.example.php    # Modelo sem credenciais
├── db.php                # Banco, migrações, classificação e evolução
├── audit.php             # Operações auditadas
├── notifications.php     # Fila e envio de avisos
├── login_security.php    # Proteção de autenticação
├── seed-demo.php         # Demonstração fictícia, apenas via terminal
├── version.php           # Versão e créditos
├── public/               # Única raiz pública do servidor
├── tests/                # Testes com dados isolados
└── data/                 # Banco e backups privados, fora do Git
site/                     # HTML, CSS, JavaScript e identidade visual
scripts/check_publication.py # Conferência dos arquivos preparados no Git
```

## ✅ Testes

Com PHP e as extensões configurados, a partir da raiz:

```bash
php painel_php/tests/run.php
php painel_php/tests/queue_and_dates.php
php painel_php/tests/history.php
php painel_php/tests/notifications.php
php painel_php/tests/match_notifications.php
php painel_php/tests/audit.php
php painel_php/tests/login_security.php
```

Crie antes o `config.php` a partir do exemplo. Esses testes usam bancos em memória/temporários; os testes de notificações simulam SMTP e não enviam e-mails reais. Não use bancos da competição para testar.

O teste HTTP completo requer também Python 3:

```bash
python painel_php/tests/audit_http.py
```

Ele monta uma aplicação temporária e gera prévias fictícias em `previews/`, excluídas do Git. Não depende das planilhas originais.

## 🔒 Dados e limites conhecidos

- `.gitignore` usa uma lista de inclusão para impedir publicação acidental de bancos, configurações, planilhas, resultados, ZIPs e prévias.
- Execute `python scripts/check_publication.py` depois de preparar os arquivos com `git add`. A verificação ajuda, mas não substitui a revisão do conteúdo.
- O QR da súmula é gerado no navegador por uma biblioteca local, sem enviar o link a serviços externos. O JavaScript deve estar habilitado para gerar o QR; o botão de impressão aguarda sua geração. O portador do QR pode enviar o resultado na data escolhida e uma única vez.
- Botonistas podem fazer o primeiro lançamento de seus jogos sem placar. Depois de salvo, somente administradores podem corrigir gols, data ou remover resultados, com justificativa obrigatória registrada na auditoria. O bloqueio é validado no servidor; resultados existentes ficam somente para consulta pelo botonista.
- O histórico representa os resultados atualmente registrados por data; corrigir um placar recalcula a evolução. A auditoria guarda as alterações.
- A demonstração e a validação de restauração de backup seguem o formato de 26 participantes e 650 jogos. Adaptar para outro campeonato exige revisar essas regras e os textos.

## 👨‍🏫 Autoria e licença

**Júlio César Valera** — Professor de Matemática, Programação e Robótica da rede pública de ensino do Estado de São Paulo.

Contato público: **julio@projetos.tec.br**.

Código e documentação distribuídos sob a [licença MIT](LICENSE). Preserve o aviso de autoria ao redistribuir. A licença do software não concede direitos sobre marcas e logotipos da Copa Lago de Pedra ou da Liga Mogiana; consulte seus titulares antes de reutilizá-los em outra identidade visual.

A geração local de QR usa [QR Code Generator, de Kazuhiko Arase](painel_php/public/vendor/qrcode-generator/README.md), com sua licença MIT preservada.

### Proteção contra edições simultâneas

Desde a versão 1.40, o painel verifica a revisão do jogo antes de salvar placar, data ou remoção. Se outro acesso ou QR atualizou o resultado, o formulário antigo é recusado e o usuário deve conferir os dados atuais antes de tentar novamente. A migração adiciona `games.result_revision`; mudanças reais incrementam a revisão dentro da mesma transação. Conflitos não geram aviso de resultado nem alteram a classificação.

### Súmula digital (1.41)

A geração oferece impressão com QR ou preenchimento no celular. O QR também abre a ficha digital na data da partida. O rascunho guarda campos; a finalização exige gols dos dois tempos, horário, nome do árbitro, concordância e três assinaturas desenhadas. Alterar dados limpa as assinaturas no navegador.

Os traços são validados no servidor e guardados em `digital_sheets`, no próprio SQLite. Não há upload de imagens, serviço externo ou agendamento. O salvamento exige internet. Ficha final, placar, consumo dos QR e auditoria são gravados atomicamente; avisos do resultado seguem após o commit. Controle de revisão impede sobrescrita de rascunhos e resultados.

Documentos finalizados são imutáveis. Correções administrativas do placar preservam o original. Administradores e contas dos participantes consultam as fichas no painel; o portador do QR recebe acesso ao comprovante na sessão em que finalizou. As assinaturas não são publicadas nem incluídas nos e-mails ou logs. O desenho registra concordância, sem autenticar a identidade do signatário.

O botão de PDF usa a impressão nativa do navegador (opção Salvar como PDF do dispositivo). Os backups SQLite incluem as fichas e a restauração mantém documentos atuais, importando os ausentes sem substituir originais. Não existe editor de fichas assinadas.

Teste isolado: `php painel_php/tests/digital_sheets.php`; os testes HTTP também cobrem a escolha dos formatos, CSRF, acesso privado e finalização.

O teste `painel_php/tests/run.php` funciona somente pela linha de comando e prepara sua própria configuração temporária, banco em memória e dados fictícios. Não carrega o `config.php` da instalação e não envia e-mails. As cópias automáticas anteriores à restauração podem ser baixadas no painel, assim como os backups comuns.

### Downloads em Excel, Word e PDF (1.46)

Nas abas **Classificação** e **Jogos** da área pública PHP, **Baixar tabela** abre a escolha de formato e conteúdo: **Classificação**, **Jogos e resultados** ou **ambos**. O download usa o mesmo retrato do banco, independentemente dos filtros da tela. Excel mantém abas separadas, datas e percentuais tipados e nomes como texto literal (nunca fórmulas). Placares pendentes ficam vazios; 0 × 0 permanece um empate registrado.

Word (`.docx`) e PDF têm cabeçalho com os dois logos, data/hora da geração, tabelas em A4 horizontal, títulos de colunas repetidos nas páginas seguintes e numeração. Quando ambos são escolhidos, os jogos começam em uma nova página. Word é editável; PDF está pronto para compartilhar e imprimir.

`documents.php` monta somente os campos públicos e gera WordprocessingML com imagens incorporadas. `public/exportar.php?format=pdf` retorna o retrato público em JSON para `public/export.js`, que gera o PDF no navegador usando **pdfmake 0.3.11** e fontes Roboto locais. Inclua **toda a pasta `public/vendor/pdfmake/`** ao publicar. As licenças MIT e Apache 2.0 dos componentes acompanham os arquivos; a licença MIT do projeto permanece. Não há CDN, envio de dados para terceiros, Composer ou tarefas agendadas. PDF exige JavaScript; Excel e Word também funcionam pelo formulário em `public/baixar.php` sem JavaScript.

`spreadsheet.php` gera SpreadsheetML e o pacote ZIP em memória, sem exigir ZipArchive, Composer, acesso a serviços externos ou arquivos temporários no servidor. A exportação inclui apenas campos esportivos públicos, sem e-mails, credenciais, auditoria ou assinaturas. O horário de geração usa o fuso configurado. Não há atualização automática do arquivo baixado.

O teste HTTP valida o download anônimo, as duas abas e todas as linhas. `tests/spreadsheet.php` produz uma amostra binária fictícia na saída padrão para leitores de XLSX validarem acentos, segurança de texto, datas, empates e jogos pendentes; não depende de banco ou configuração.

O teste HTTP também confere as três seleções de conteúdo, todos os valores do Word contra o retrato público, imagens incorporadas, paginação configurada, parâmetros inválidos e ausência de campos privados. A verificação visual usa apenas arquivos fictícios.

No ambiente Windows de desenvolvimento, após `python painel_php/tests/audit_http.py`, `python scripts/check_exports_browser.py` usa Chrome, os módulos Python `websockets` e `PyMuPDF` e as amostras em `previews/`. Confere o modal em diferentes larguras, teclado, falhas de download, PDFs paginados, logos e texto dentro das páginas. Essas ferramentas de teste não são necessárias na hospedagem.

### Filtro de confrontos (1.48)

A consulta pública e o painel oferecem Botonista e Adversário. Dois nomes restringem a lista aos confrontos entre ambos, em qualquer ordem, junto aos filtros de rodada e situação. No painel, a busca textual continua disponível e a paginação preserva as seleções. Contas de botonista têm o próprio jogador(a) fixado no servidor, mesmo diante de parâmetros manipulados. Nenhuma migração de banco é necessária. Testes HTTP isolados cobrem os confrontos e permissões; `scripts/check_exports_browser.py --filters-only` verifica os controles no navegador com as amostras fictícias.

### Canal reservado de denúncias (1.49)

O rodapé público oferece **Ouvidoria** (`public/denuncia.php`). Nome, e-mail, telefone com DDD, identificação dos envolvidos e relato são obrigatórios. Não exige conta. O telefone é apenas contato, sem SMS ou WhatsApp. Confirmar o e-mail prova acesso à caixa, não identidade nem veracidade do relato.

O link de confirmação dura 48 horas e exige confirmação por botão (POST com CSRF); abrir o e-mail não encaminha o caso. Depois, o denunciante recebe protocolo e link reservado por 90 dias. Tokens de acesso são aleatórios, verificados por hash e trocados por acesso de sessão com redirecionamento que remove o token da URL. Páginas privadas usam no-store, no-referrer e noindex. Não compartilhe links de acesso.

Em **Painel > Denúncias**, administradores consultam casos confirmados, solicitam esclarecimentos, convidam a pessoa citada por e-mail e definem prazo (até 90 dias). O texto da defesa é preparado pelo administrador: contatos do denunciante e relato original não são expostos automaticamente. Mensagens podem ser destinadas a uma ou ambas as partes. Anexos ficam com remetente e administração até compartilhamento explícito. Não há promessa de anonimato. A organização deve definir suas regras e evitar que administradores envolvidos conduzam seus próprios casos; o sistema registra autoria, mas não determina impedimentos automaticamente.

Conclusão exige justificativa e defesa recebida ou prazo encerrado; arquivamento sem punição pode ocorrer antes. Não altera resultados nem aplica sanções. Link de defesa expira no prazo concedido; a conclusão também vai por e-mail. Administradores podem renovar o acesso do denunciante ou reenviar convite de defesa com novo prazo enquanto o caso está aberto; links anteriores ficam inválidos.

`complaints.php` cria as quatro tabelas automaticamente no primeiro acesso ao canal. Anexos são BLOBs no SQLite, nunca arquivos públicos. Aceita PDF/JPG/PNG, até dois arquivos de 2 MB por envio e oito por caso. Downloads exigem autorização e usam attachment/nosniff; não há varredura antivírus incorporada. Limite de três registros por contato ou conexão em 24 horas e 20 eventos por caso/hora para mensagens das partes. O IP é registrado por HMAC para esse limite.

SMTP usa configuração existente. Avisos de casos confirmados seguem para contas admin ativas e `notification_email`, com destinatários duplicados removidos. Falhas ficam em `complaint_mail`; o botão de reenvio tenta apenas avisos falhos ou envios parados há mais de dez minutos. Sem agendamentos ou serviços externos. Os corpos de e-mail contêm links reservados: proteja o banco e seus backups. Auditoria geral registra somente a ação, protocolo e autor, sem relato ou tokens.

Backups incluem contatos, relatos, anexos e mensagens. A restauração preserva casos atuais e importa os que só existem no backup, sem sobrescrever os atuais. Administradores com acesso aos backups também têm acesso a esses dados reservados. Não publique bancos ou backups no GitHub. Testes HTTP usam banco e SMTP fictícios.

Após o teste HTTP, `python scripts/check_complaints_browser.py` confere as telas fictícias do canal no Chrome em larguras de 320 a 1280 pixels (Windows, módulo Python websockets).

## Confirmação posterior de partidas sem árbitro

Em **Confirmar partidas**, administradores filtram jogos com placar e data já ocorrida pelos dois jogadores e pela data. Cada participante recebe um link individual (3/7/14/30 dias), confere os dados e assina. Somente o administrador que gerou os links pode dar o aval final, depois das duas assinaturas. Acesso principal compartilha a identidade administrativa `master`.

- A coleta não altera o placar. Divergências bloqueiam a conclusão. Correções exigem nova coleta e aval, preservando o documento anterior.
- Links são capacidades de acesso: posse não comprova identidade. Devem ser enviados individualmente, sem divulgação em grupos. Tokens aleatórios de 32 bytes, apenas hashes no banco; troca por sessão e redirecionamento retiram o token da URL antes de carregar recursos. Os logs de acesso da hospedagem ainda podem registrar a URL inicial e devem ser protegidos.
- CSRF, consumo individual, prazo e verificação transacional da revisão do resultado. Documentos finais imutáveis, consulta e impressão restritas aos administradores. Assinaturas não são publicadas nem copiadas para a auditoria geral.
- Sem cron e sem envio automático de e-mails nesta coleta. Links aparecem apenas após geração; administradores copiam e enviam. Cancelar e gerar novamente exige duas novas assinaturas.
- Migração automática ao abrir a nova área; tabela `match_confirmations`, independente dos resultados. Restauração preserva documentos atuais, importa ausentes e cancela pendentes para não reativar links.

A impressão das confirmações concluídas usa `public/sumula-confirmada.php`, com o CSS da súmula oficial e complementos para as assinaturas salvas. Acesso somente administrativo; documentos pendentes não podem ser impressos nessa rota. Placar/data corrigidos marcam o documento anterior como histórico.

## Anexos de súmulas em disco

Fotos JPG/PNG acima de 2 MB são preparadas no navegador por `public/attachments.js`, com prévia antes de enviar. A cópia reduzida usa JPEG, com fundo branco para transparência; o original não é alterado. Canvas e DataTransfer são necessários para essa redução. Sem suporte, o usuário recebe orientação para escolher outro arquivo/navegador. Fotos de entrada: até 40 MB e 80 megapixels, sujeitas à memória do aparelho. PDFs e arquivos enviados ao servidor continuam limitados a 2 MB. Não exige serviço externo, agendamento ou extensão PHP adicional.

O painel oferece **Anexar súmula** em cada jogo, inclusive com placar já registrado. Dois arquivos ativos de 2 MB (PDF/JPG/PNG), sem modificar resultado. Participantes acessam somente seus jogos; administradores podem substituir/remover com auditoria.

- Metadados em `game_attachments`; bytes fora do SQLite. Diretório padrão: `sumulas` ao lado do banco configurado. Pode ser alterado pela chave opcional `attachment_directory` para um caminho privado fora da raiz pública.
- Pasta criada com `.htaccess` negando acesso. Arquivos aleatórios `.php` contêm um prefixo que encerra execução e compilação antes dos bytes; acesso autenticado remove esse prefixo na resposta. A hospedagem precisa executar PHP corretamente. Nginx deve negar também acesso direto à pasta privada.
- Validação de tamanho, extensão e cabeçalho PDF / estrutura de imagem; não substitui antivírus. Download com tipo controlado, `nosniff`, cache privado e sandbox. Não publicar a pasta dos anexos no GitHub.
- Remoção lógica: arquivos antigos preservados para histórico, consumindo armazenamento. Não há purga automática.
- Backup novo guarda `.sqlite` e pasta correspondente `.sqlite.files`. **Baixar completo (ZIP)** transmite ambos, sem carregar o conjunto em memória nem exigir ZipArchive. Inclui versões removidas. Limite do ZIP: aproximadamente 4 GB.
- Para restaurar noutra hospedagem: extrair ambos na pasta de backups configurada e usar a restauração pelo acesso principal. A rotina verifica hashes, recupera arquivos ausentes, preserva metadados atuais e importa ausentes. Não reativa anexos removidos. Falhas de integridade impedem a restauração.
- Pacotes de atualização incluem somente código. Não substituem config, banco ou arquivos enviados; não exigem tarefa agendada.

## Acesso pelo ícone do celular

A página PHP inclui `manifest.webmanifest` com caminhos relativos ao diretório `public/`, ícones locais de 192/512 pixels e apple-touch-icon de 180 pixels. O botão Colocar no celular usa `beforeinstallprompt` quando disponível e oferece instruções manuais nos demais casos. Requer HTTPS em produção; localhost permite testes. A oferta de instalação depende do navegador e da interação do usuário. Sem service worker, cache offline, tarefas agendadas ou alteração no banco. O ícone abre `index.php` e requer internet.

O convite oferece **Não mostrar novamente**, salvo em `localStorage` por caminho da aplicação. A preferência vale no navegador/aparelho atual e pode desaparecer ao limpar os dados do site. Se o armazenamento estiver bloqueado, o convite fica oculto apenas durante a visita.

### Atualização da consulta pública

A página PHP consulta `data.php?format=json` a cada 60 segundos enquanto visível e ao retornar. Usa `no-store`, timeout de 15 segundos e uma requisição por vez. O hash dos dados públicos evita retransmitir a tabela sem mudanças (o servidor ainda calcula os dados para compará-los). Formulários em uso e diálogos abertos adiam a consulta. O painel administrativo não recebe esse temporizador. Nenhuma alteração no banco.

### Abandonos e comparação de impactos

No painel administrativo, **Abandonos** permite selecionar participantes e revisar uma prévia antes da confirmação. A regra aprovada exclui todos os confrontos dos participantes retirados por abandono no turno e returno, sem W.O. Os placares originais não são substituídos: `withdrawn_players` controla a exclusão, e `withdrawal_operations` guarda snapshots imutáveis da classificação e dos jogos afetados. Os arquivos de súmulas permanecem no lugar.

Cada operação tem backup JSON privado e relatório PDF com logos, antes/depois/diferenças, jogos e justificativa. A restauração administrativa remove apenas o abandono selecionado e recalcula com os demais vigentes. Não importa arquivos JSON enviados pelo usuário nem sobrescreve jogos posteriores. Prévias expiram em 30 minutos e são rejeitadas se os dados mudarem. Escritas nos resultados excluídos são bloqueadas no servidor e no SQLite. Operação, backup e auditoria são atômicos; avisos consolidados são enviados depois do commit. Não há tarefa agendada.

Atualizar o código cria apenas a estrutura; nenhum abandono é aplicado automaticamente. Testes adicionais: `php -c painel_php/php.ini painel_php/tests/withdrawals.php` (banco temporário e e-mails simulados).

A consulta de súmulas digitais finalizadas usa o modelo oficial com logos e os dados/assinaturas do snapshot original. O PDF é salvo pela impressão do navegador. O template `digital-final.php` só é renderizado após as verificações de acesso de `sumula-digital.php`; não altera os registros salvos.

A nomenclatura **abandono** usa como referência os arts. 21 e 22 (p. 15) do [regulamento do Campeonato Brasileiro Individual, 12 Toques, disponibilizado pela CBFM](https://www.cbfm.com.br/download/16851/#page=15). É um regulamento esportivo, não uma lei estatal. A referência não incorpora automaticamente sanções nem regras de pontuação: permanece a decisão aprovada para esta Copa. Rotas, identificadores internos e eventos históricos da auditoria conservam os nomes anteriores por compatibilidade.

### Estatísticas

A aba pública Estatísticas reúne desempenho individual, comparação e evolução, além de curiosidades da Copa. As contas usam os resultados ativos do mesmo conjunto público, ignorando pendentes e confrontos excluídos. Médias trazem o tamanho da amostra; marcas empatadas são apresentadas juntas. Não infere sequências cronológicas de jogos sem horário. As atualizações automáticas recalculam os indicadores mantendo a seleção de jogadores. O endereço `#evolucao` segue compatível com `#estatisticas`.

### Compartilhar jogos

Na aba Jogos, o botão Compartilhar no WhatsApp prepara texto com todos os resultados dos filtros atuais, antes da paginação. Há prévia, divisão em partes e cópia com alternativa manual. A abertura do WhatsApp usa somente o texto público; o usuário escolhe o destinatário e confirma. O link final remove parâmetros da URL e aponta para a aba Jogos, sem transportar filtros. Nenhuma mensagem é enviada pelo servidor.

Em **Quem falta enfrentar?**, o compartilhamento usa as partidas pendentes do jogador(a) e o turno selecionado. Todos separa os adversários por turno. A prévia permite copiar ou abrir o WhatsApp, sem envio automático.

**Organizar encontro** (aba Jogos) cruza participantes ativos e partidas pendentes por turno, sem depender dos filtros da listagem. A simulação ocorre apenas no navegador, não usa armazenamento persistente nem grava no banco e é descartada ao fechar. Permite campos opcionais de data, horário e local, contagem por participante e prévia de texto para WhatsApp em partes.

O filtro Turno funciona na consulta pública e administrativa, limita as opções de rodada e é preservado na paginação, no salvamento e no retorno dos anexos. O compartilhamento de jogos respeita esse filtro.

O encontro oferece relatório PDF local via pdfmake, com logos incorporados, fontes de 14 pontos, tabelas por turno e paginação. O arquivo pode ser baixado ou aberto para imprimir. Mudanças e fechamento revogam a URL temporária; gerações anteriores em andamento são descartadas. Nenhum dado da simulação é enviado ao servidor.

### Compromisso do returno

`public/compromissos.php` exige acesso administrativo. A carta possui texto, prazo e lista de nomes preservados por versão. `public/assinar-compromisso.php` troca o token individual por uma autorização de sessão; somente hashes SHA-256 ficam no banco. A resposta exige escolha explícita Sim/Não, CSRF e link vigente, sem assinatura desenhada. A coluna response (yes/no) é adicionada automaticamente, sem modificar cartas já assinadas (response nulo). signed_at registra o horário da resposta ou assinatura histórica. Rotação de links, vencimento, encerramento e nova versão revogam o acesso anterior. O link identifica o convite, sem verificação adicional de identidade.

As tabelas `commitment_campaigns` e `commitment_signers` são criadas automaticamente ao acessar o recurso. Respostas e assinaturas históricas ficam no SQLite, com documentos HTML para imprimir/salvar PDF reservados aos administradores. Triggers preservam cartas e assinaturas concluídas. Auditoria e operações são transacionais; não mudam jogos, pontos ou abandonos. A restauração importa registros históricos ausentes, preserva os existentes, encerra as coletas e revoga os tokens pendentes. Não há agendamento. Os links individuais são enviados manualmente.

Na coleta de compromisso, o administrador confere o nome completo antes de emitir cada link. A sugestão vem de `users.name` por vínculo `player_id`, apenas quando há um único nome distinto (inclusive contas convidadas). Sem vínculo ou com nomes diferentes, o campo fica vazio. `commitment_signers.full_name` guarda a identificação aprovada apenas nessa coleta; apelidos da classificação e contas não mudam. Correção e rotação do token são atômicas e auditadas, inclusive com o nome anterior. Respostas concluídas e documentos históricos são imutáveis. Backups anteriores sem a coluna continuam compatíveis.

Desde a versão 1.90, `Compromisso respondido` agenda o aviso na mesma transação da resposta e tenta enviar após o commit pelo SMTP existente. Destinatários: contas administrativas ativas e `notification_email`/`COPA_NOTIFY_EMAIL`, normalizados e sem duplicação. Conteúdo usa o retrato da auditoria (nome, resposta, versão e horário); link apenas para o painel com autenticação. Falhas não desfazem respostas, ficam na Auditoria e podem ser reenviadas pelo administrador principal, sem reenviar avisos já aceitos. Não há cron nem notificações retroativas.

Desde a versão 1.91, administradores podem prorrogar coletas ativas (inclusive com prazo vencido) sem trocar tokens nem alterar respostas. `commitment_extensions` mantém os novos prazos em registros imutáveis; o prazo original e o texto da carta permanecem preservados. O prazo efetivo é o maior entre o original e as prorrogações. Exige data futura, aumento do prazo, pendências elegíveis, CSRF e conferência do prazo anterior. A auditoria registra antes/depois e autoria na mesma transação. Restaurações preservam/importam o histórico de prorrogações, mas continuam encerrando todas as coletas. Nenhum aviso automático é disparado apenas por prorrogar; novas respostas seguem notificando a administração.

A versão 1.92 acrescenta cartões e percentual de respostas (Sim + Não / total), com relatório administrativo em `public/relatorio-compromisso.php`. A impressão HTML em A4 inclui logos, cabeçalho repetido e numeração por CSS de páginas, listas por situação e prazo efetivo. O PDF é salvo pela impressão do navegador. Compartilhamento manual no WhatsApp usa somente um resumo agregado, sem tokens ou nomes. O relatório é uma consulta, não altera a coleta e não dispara notificações. Registros históricos usam o nome preservado quando o nome completo não estava disponível.

Desde a versão 1.93, Organizar encontro gera um PDF local de súmulas compactas (quatro por A4, grade 2 × 2), para todos os confrontos pendentes da seleção. Data e local são exigidos apenas nessa ação. Mesa, horário, árbitro, placares e assinaturas ficam vazios; não há QR, gravação de resultados, geração de tokens ou e-mails. O PDF usa os logos e fontes locais, preserva nomes completos na ficha e deixa vazios os quadrantes restantes da última página. Alterações/fechamento invalidam URLs e gerações pendentes, como no relatório do encontro.

## Avisos na página pública

No **Painel → Avisos**, administradores podem publicar até dois avisos simultâneos com negrito, links HTTPS e emojis. O prazo segue o horário de Brasília. A tabela SQLite é criada automaticamente e o vencimento dispensa tarefas agendadas.
