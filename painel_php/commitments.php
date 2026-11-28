<?php
declare(strict_types=1);

function initialiseCommitments(): void
{
    db()->exec("CREATE TABLE IF NOT EXISTS commitment_campaigns(id TEXT PRIMARY KEY,version INTEGER NOT NULL,body TEXT NOT NULL,deadline INTEGER NOT NULL,created_at TEXT NOT NULL,created_by TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1)");
    db()->exec("CREATE TABLE IF NOT EXISTS commitment_signers(id TEXT PRIMARY KEY,campaign_id TEXT NOT NULL,player_id INTEGER NOT NULL,player_name TEXT NOT NULL,token_hash TEXT,signature TEXT,signed_at TEXT,UNIQUE(campaign_id,player_id))");
    db()->exec('CREATE UNIQUE INDEX IF NOT EXISTS commitment_token ON commitment_signers(token_hash)');
    $columns=array_column(db()->query('PRAGMA table_info(commitment_signers)')->fetchAll(),'name');
    if (!in_array('response',$columns,true)) db()->exec("ALTER TABLE commitment_signers ADD COLUMN response TEXT CHECK(response IN ('yes','no'))");
    if (!in_array('full_name',$columns,true)) db()->exec('ALTER TABLE commitment_signers ADD COLUMN full_name TEXT');
    db()->exec("CREATE TRIGGER IF NOT EXISTS commitment_body_immutable BEFORE UPDATE OF id,version,body,deadline,created_at,created_by ON commitment_campaigns BEGIN SELECT RAISE(ABORT,'Carta preservada'); END");
    db()->exec("CREATE TRIGGER IF NOT EXISTS commitment_campaign_no_delete BEFORE DELETE ON commitment_campaigns BEGIN SELECT RAISE(ABORT,'Carta preservada'); END");
    db()->exec("CREATE TRIGGER IF NOT EXISTS commitment_signed_immutable BEFORE UPDATE ON commitment_signers WHEN OLD.signed_at IS NOT NULL BEGIN SELECT RAISE(ABORT,'Assinatura preservada'); END");
    db()->exec("CREATE TRIGGER IF NOT EXISTS commitment_signer_no_delete BEFORE DELETE ON commitment_signers BEGIN SELECT RAISE(ABORT,'Registro preservado'); END");
    db()->exec('CREATE TABLE IF NOT EXISTS commitment_extensions(id TEXT PRIMARY KEY,campaign_id TEXT NOT NULL REFERENCES commitment_campaigns(id),deadline INTEGER NOT NULL)');
    db()->exec("CREATE TRIGGER IF NOT EXISTS commitment_extension_no_update BEFORE UPDATE ON commitment_extensions BEGIN SELECT RAISE(ABORT,'Prorrogação preservada'); END");
    db()->exec("CREATE TRIGGER IF NOT EXISTS commitment_extension_no_delete BEFORE DELETE ON commitment_extensions BEGIN SELECT RAISE(ABORT,'Prorrogação preservada'); END");
}
function commitmentDeadlineSql(): string
{
    return 'MAX(c.deadline,COALESCE((SELECT MAX(e.deadline) FROM commitment_extensions e WHERE e.campaign_id=c.id),c.deadline))';
}
function commitmentExtend(string $id,string $deadline,string $previous): void
{
    commitmentAdmin();
    $date=DateTimeImmutable::createFromFormat('!Y-m-d\TH:i',$deadline,new DateTimeZone('America/Sao_Paulo'));
    if (!$date || $date->format('Y-m-d\TH:i')!==$deadline || $date->getTimestamp()<=time()) throw new InvalidArgumentException('Escolha uma data e um horário futuros válidos.');
    auditedTransaction(static function() use($id,$date,$previous): void {
        $q=db()->prepare('SELECT c.*,'.commitmentDeadlineSql().' AS current_deadline FROM commitment_campaigns c WHERE c.id=?');$q->execute([$id]);$r=$q->fetch();
        if (!$r || !$r['active']) throw new InvalidArgumentException('Esta coleta foi encerrada e não pode ser prorrogada.');
        if ((string)$r['current_deadline']!==$previous) throw new InvalidArgumentException('O prazo foi alterado por outro administrador. Recarregue a página e confira.');
        if ($date->getTimestamp()<=(int)$r['current_deadline']) throw new InvalidArgumentException('O novo prazo precisa ser posterior ao prazo atual.');
        $q=db()->prepare('SELECT COUNT(*) FROM commitment_signers s WHERE s.campaign_id=? AND s.signed_at IS NULL AND NOT EXISTS(SELECT 1 FROM withdrawn_players w WHERE w.player_id=s.player_id)');$q->execute([$id]);
        if (!(int)$q->fetchColumn()) throw new InvalidArgumentException('Não há participantes pendentes nesta coleta.');
        db()->prepare('INSERT INTO commitment_extensions(id,campaign_id,deadline) VALUES (?,?,?)')->execute([bin2hex(random_bytes(16)),$id,$date->getTimestamp()]);
        $before=(new DateTimeImmutable('@'.$r['current_deadline']))->setTimezone(new DateTimeZone('America/Sao_Paulo'));
        auditRecord('Prazo do compromisso prorrogado','Carta '.$id,['prazo'=>$before->format('c')],['prazo'=>$date->format('c'),'versao'=>$r['version']]);
    });
}
function commitmentDefaultText(): string
{
    return 'Você se compromete a jogar a Copa Lago de Pedra até o final do campeonato?';
}
function commitmentName(array $row): string
{
    return $row['full_name'] ?? $row['player_name'];
}
function commitmentSuggestedName(int $playerId): string
{
    $q=db()->prepare("SELECT DISTINCT trim(name) FROM users WHERE player_id=? AND trim(name)<>''");
    $q->execute([$playerId]);$names=$q->fetchAll(PDO::FETCH_COLUMN);
    // Do not guess which account represents the participant when names disagree.
    return count($names)===1 ? $names[0] : '';
}
function commitmentRespond(array $grant,string $response): void
{
    auditedTransaction(static function() use($grant,$response): void {
        $r=commitmentCheck($grant);
        if (!in_array($response,['yes','no'],true)) throw new InvalidArgumentException('Escolha Sim ou Não antes de confirmar.');
        db()->prepare('UPDATE commitment_signers SET response=?,signed_at=? WHERE id=?')->execute([$response,gmdate('c'),$r['id']]);
        auditRecord('Compromisso respondido','Carta '.$r['campaign_id'],[],['nome'=>commitmentName($r),'versao'=>$r['version'],'status'=>$response==='yes'?'Confirmou':'Não poderá continuar'],'Link individual','Portador do link de '.commitmentName($r));
    });
}
function commitmentAdmin(): void
{
    if (!hasFullAccess()) throw new InvalidArgumentException('Acesso exclusivo da administração.');
}
function commitmentGet(string $id): array
{
    $q=db()->prepare('SELECT s.*,c.body,c.version,'.commitmentDeadlineSql().' AS deadline,c.active,c.created_at,c.created_by FROM commitment_signers s JOIN commitment_campaigns c ON c.id=s.campaign_id WHERE s.id=?');$q->execute([$id]);
    return $q->fetch() ?: throw new InvalidArgumentException('Carta indisponível.');
}
function commitmentCreate(string $body,string $deadline): string
{
    commitmentAdmin();$body=trim($body);
    if ($body==='' || strlen($body)>12000 || preg_match('//u',$body)!==1 || preg_match_all('/./us',$body)>3000) throw new InvalidArgumentException('Informe o texto da carta em até 3000 caracteres.');
    $date=DateTimeImmutable::createFromFormat('!Y-m-d\TH:i',$deadline);
    if (!$date || $date->format('Y-m-d\TH:i')!==$deadline || $date->getTimestamp()<=time()) throw new InvalidArgumentException('Escolha uma data e um horário futuros para encerrar a coleta.');
    return auditedTransaction(static function() use($body,$date): string {
        $excluded=withdrawnIds();$players=array_filter(db()->query('SELECT id,name FROM players ORDER BY name')->fetchAll(),static fn($p)=>!in_array((int)$p['id'],$excluded,true));
        if (!$players) throw new InvalidArgumentException('Não há participantes ativos.');
        $version=1+(int)db()->query('SELECT COALESCE(MAX(version),0) FROM commitment_campaigns')->fetchColumn();
        db()->exec('UPDATE commitment_campaigns SET active=0 WHERE active=1');
        $id=bin2hex(random_bytes(16));
        db()->prepare('INSERT INTO commitment_campaigns(id,version,body,deadline,created_at,created_by) VALUES (?,?,?,?,?,?)')->execute([$id,$version,$body,$date->getTimestamp(),gmdate('c'),auditActor()]);
        $q=db()->prepare('INSERT INTO commitment_signers(id,campaign_id,player_id,player_name) VALUES (?,?,?,?)');
        foreach($players as $p)$q->execute([bin2hex(random_bytes(16)),$id,$p['id'],$p['name']]);
        auditRecord('Carta de compromisso criada','Carta '.$id,[],['versao'=>$version,'prazo'=>$date->format('c'),'participantes'=>count($players)]);
        return $id;
    });
}
function commitmentAvailable(array $r): void
{
    if (!$r['active'] || (int)$r['deadline']<time() || $r['signed_at']!==null || in_array((int)$r['player_id'],withdrawnIds(),true)) throw new InvalidArgumentException('Este link expirou, já foi utilizado ou a coleta foi encerrada. Procure a organização.');
}
function commitmentIssue(string $id,string $fullName): string
{
    commitmentAdmin();
    if (preg_match('//u',$fullName)!==1 || preg_match('/[\x00-\x1F\x7F]/u',$fullName)) throw new InvalidArgumentException('Informe um nome completo válido.');
    $fullName=trim(preg_replace('/\s+/u',' ',$fullName));
    $length=preg_match_all('/./us',$fullName);
    if ($length<3 || $length>100) throw new InvalidArgumentException('Informe o nome completo, entre 3 e 100 caracteres.');
    return auditedTransaction(static function() use($id,$fullName): string {
        $r=commitmentGet($id);commitmentAvailable($r);$token=bin2hex(random_bytes(32));
        db()->prepare('UPDATE commitment_signers SET token_hash=?,full_name=? WHERE id=?')->execute([hash('sha256',$token),$fullName,$id]);
        auditRecord('Link de compromisso emitido','Carta '.$r['campaign_id'],['nome'=>commitmentName($r)],['nome'=>$fullName]);return $token;
    });
}
function commitmentGrant(string $token): array
{
    if (!preg_match('/^[a-f0-9]{64}$/D',$token)) throw new InvalidArgumentException('Link inválido.');
    $hash=hash('sha256',$token);$q=db()->prepare('SELECT id FROM commitment_signers WHERE token_hash=?');$q->execute([$hash]);$id=$q->fetchColumn();
    if (!$id) throw new InvalidArgumentException('Link inválido ou substituído.');
    commitmentAvailable(commitmentGet($id));return ['id'=>$id,'hash'=>$hash];
}
function commitmentCheck(array $grant): array
{
    $r=commitmentGet($grant['id']);commitmentAvailable($r);
    if (!is_string($r['token_hash']) || !hash_equals($r['token_hash'],$grant['hash'])) throw new InvalidArgumentException('Link substituído. Peça um novo à organização.');
    return $r;
}
function commitmentSign(array $grant,string $signature,bool $consent): void
{
    auditedTransaction(static function() use($grant,$signature,$consent): void {
        $r=commitmentCheck($grant);
        if (!$consent) throw new InvalidArgumentException('Leia a carta e confirme seu compromisso.');
        try {$strokes=digitalSignature($signature);} catch(InvalidArgumentException $e) {throw new InvalidArgumentException('Faça sua assinatura completa antes de salvar.');}
        db()->prepare('UPDATE commitment_signers SET signature=?,signed_at=? WHERE id=?')->execute([json_encode($strokes,JSON_THROW_ON_ERROR),gmdate('c'),$r['id']]);
        auditRecord('Compromisso assinado','Carta '.$r['campaign_id'],[],['nome'=>$r['player_name'],'versao'=>$r['version']],'Link individual','Portador do link de '.$r['player_name']);
    });
}
function commitmentClose(string $id): void
{
    commitmentAdmin();auditedTransaction(static function() use($id): void {
        db()->prepare('UPDATE commitment_campaigns SET active=0 WHERE id=?')->execute([$id]);
        auditRecord('Coleta de compromissos encerrada','Carta '.$id,[],['status'=>'Encerrada']);
    });
}
