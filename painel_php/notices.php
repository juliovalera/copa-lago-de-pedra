<?php
declare(strict_types=1);

function initNotices(): void
{
    db()->exec('CREATE TABLE IF NOT EXISTS notices (
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, body TEXT NOT NULL,
        expires INTEGER NOT NULL, ended INTEGER, revision INTEGER NOT NULL DEFAULT 1
    )');
}

function publicNotices(): array
{
    $query = db()->prepare('SELECT id,title,body,expires,revision FROM notices
        WHERE ended IS NULL AND expires > ? ORDER BY id DESC LIMIT 2');
    $query->execute([time()]);
    return $query->fetchAll(PDO::FETCH_ASSOC);
}

function noticeDate(int $timestamp, string $format='d/m/Y H:i'): string
{
    return (new DateTimeImmutable('@'.$timestamp))->setTimezone(new DateTimeZone('America/Sao_Paulo'))->format($format);
}

function noticeSummary(array $row): array
{
    return ['nome'=>$row['title'], 'prazo'=>noticeDate((int)$row['expires']), 'versao'=>$row['revision'],
        'status'=>$row['ended'] ? 'Encerrado' : ($row['expires'] <= time() ? 'Expirado' : 'Ativo')];
}

function saveNotice(int $id, int $revision, string $title, string $body, string $until, bool $end): void
{
    if (!$end) {
        if (!preg_match('/^.{1,100}$/uD', $title) || !preg_match('/^.{1,1500}$/usD', $body)) {
            throw new InvalidArgumentException('Preencha o título e a mensagem dentro dos limites indicados.');
        }
        $date = DateTimeImmutable::createFromFormat('!Y-m-d\TH:i', $until, new DateTimeZone('America/Sao_Paulo'));
        if (!$date || $date->format('Y-m-d\TH:i') !== $until || $date->getTimestamp() <= time()) {
            throw new InvalidArgumentException('Escolha uma data e hora futuras no horário de Brasília.');
        }
        preg_match_all('/\[([^\]\r\n]+)\]\(([^)]*)\)/u', $body, $links);
        foreach ($links[2] as $url) {
            if (!preg_match('~^https://~i', $url) || !filter_var($url, FILTER_VALIDATE_URL)
                || parse_url($url, PHP_URL_USER) !== null || str_contains($url, '\\')) {
                throw new InvalidArgumentException('Use links HTTPS válidos, sem dados de login.');
            }
        }
    }
    $pdo = db();
    // Reservar a escrita antes de contar, inclusive quando dois administradores publicam juntos.
    $pdo->exec('BEGIN IMMEDIATE');
    try {
        $read = $pdo->prepare('SELECT * FROM notices WHERE id=?');
        $read->execute([$id]);
        $old = $read->fetch(PDO::FETCH_ASSOC);
        if (($id || $end) && (!$old || (int)$old['revision'] !== $revision)) {
            throw new InvalidArgumentException('O aviso mudou. Reabra a página antes de continuar.');
        }
        $before = $old ? noticeSummary($old) : [];
        if ($end) {
            if ($before['status'] !== 'Ativo') throw new InvalidArgumentException('Este aviso já saiu do site.');
            $pdo->prepare('UPDATE notices SET ended=?,revision=revision+1 WHERE id=?')->execute([time(),$id]);
            $action = 'Aviso encerrado';
        } else {
            $count = $pdo->prepare('SELECT COUNT(*) FROM notices WHERE ended IS NULL AND expires>? AND id<>?');
            $count->execute([time(),$id]);
            if ($count->fetchColumn() >= 2) throw new InvalidArgumentException('Já há dois avisos ativos. Encerre um deles ou aguarde o vencimento.');
            $values = [$title,$body,$date->getTimestamp()];
            if ($old) {
                $pdo->prepare('UPDATE notices SET title=?,body=?,expires=?,ended=NULL,revision=revision+1 WHERE id=?')->execute([...$values,$id]);
                $action = $before['status']==='Ativo' ? 'Aviso editado' : 'Aviso republicado';
            } else {
                $pdo->prepare('INSERT INTO notices(title,body,expires) VALUES(?,?,?)')->execute($values);
                $id = (int)$pdo->lastInsertId();
                $action = 'Aviso publicado';
            }
        }
        $read->execute([$id]);
        auditRecord($action, 'Aviso '.$id, $before, noticeSummary($read->fetch(PDO::FETCH_ASSOC)));
        $pdo->exec('COMMIT');
    } catch (Throwable $e) {
        $pdo->exec('ROLLBACK');
        throw $e;
    }
}
