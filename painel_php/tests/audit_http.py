"""Testa rotas reais numa cópia temporária, sem banco real nem envio de e-mail."""
from pathlib import Path
import http.cookiejar
import json
import io
import zipfile
import xml.etree.ElementTree as ET
from datetime import date
import hashlib
import re
import shutil
import socket
import sqlite3
import subprocess
import tempfile
import time
from urllib.request import build_opener, HTTPCookieProcessor
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[2]
(ROOT/'previews').mkdir(exist_ok=True)
PHP = shutil.which('php') or r'C:\php\php.exe'
PHP_ARGS = [PHP] + (['-c', str(ROOT/'painel_php/php.ini')] if (ROOT/'painel_php/php.ini').exists() else [])
with tempfile.TemporaryDirectory(prefix='copa-audit-http-') as directory:
    root = Path(directory)
    shutil.copytree(ROOT/'site', root/'site')
    app = root/'painel_php'
    (app/'public').mkdir(parents=True)
    for name in ('notices.php','withdrawals.php','attachments.php','confirmations.php','commitments.php','complaints.php', 'documents.php', 'export_ui.php', 'spreadsheet.php', 'digital_sheet.php', 'db.php', 'audit.php', 'version.php', 'notifications.php', 'login_security.php'):
        shutil.copyfile(ROOT/'painel_php'/name, app/name)
    for path in (ROOT/'painel_php/public').glob('*'):
        if path.is_file(): shutil.copyfile(path, app/'public'/path.name)
        elif path.is_dir(): shutil.copytree(path, app/'public'/path.name)
    (app/'config.php').write_text("<?php return ['database'=>__DIR__.'/test.sqlite','timezone'=>'America/Sao_Paulo','admin_password'=>'test-only','notification_email'=>'organizer@example.invalid','base_url'=>'http://example.invalid','backup_directory'=>__DIR__.'/backups'];", encoding='utf-8')
    (app/'mailer.php').write_text("<?php function smtpSend(...$args): void {}", encoding='utf-8')
    (root/'seed.php').write_text("""<?php
    require __DIR__.'/painel_php/db.php'; initialiseDatabase();
    for ($i=1;$i<=26;$i++) db()->prepare('INSERT INTO players VALUES (?,?)')->execute([$i,'Jogador '.$i]);
    for ($i=1;$i<=650;$i++) db()->prepare('INSERT INTO games(id,round_number,game_number,turn_number,player_a_id,player_b_id) VALUES (?,1,?,1,1,2)')->execute([$i,$i]);
    foreach ([[1,'Gestor',null],[2,'Atleta',1]] as [$id,$name,$player]) db()->prepare('INSERT INTO users(id,name,username,email,password_hash,player_id,role,is_active,created_at) VALUES (?,?,?,?,?,?,?,1,?)')->execute([$id,$name,$name,$name.'@example.invalid',password_hash('test-only',PASSWORD_DEFAULT),$player,$player === null ? 'admin' : 'player',date('c')]);
    """, encoding='utf-8')
    subprocess.run(PHP_ARGS + [str(root/'seed.php')],check=True,capture_output=True)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
    server=subprocess.Popen(PHP_ARGS + ['-S',f'127.0.0.1:{port}','-t',str(app/'public')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    base=f'http://127.0.0.1:{port}/'
    def client(): return build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def get(c,path,data=None):
        try:
            with c.open(base+path,None if data is None else urlencode(data).encode(),timeout=5) as r: return r.status,r.read().decode(),r.url
        except HTTPError as e: return e.code,e.read().decode(),e.url
    def result_token(html, game_id=1):
        form=next(f for f in re.findall(r'<form class="game-form".*?</form>',html) if 'name="game_id" value="'+str(game_id)+'"' in f)
        return re.search(r'name="result_token" value="([^"]+)"',form).group(1)
    def csrf(html): return re.search(r'name="csrf" value="([^"]+)"',html).group(1)
    try:
        guest=client()
        for _ in range(50):
            try: get(guest,'admin.php'); break
            except URLError: time.sleep(.1)
        status,login_html,_=get(guest,'admin.php')
        assert 'Voltar à área pública' in login_html and 'Versão 2.03' in login_html
        assert login_html.count('id="login"')==1
        status,guide_html,_=get(guest,'guia.php')
        assert status==200 and '<svg' in guide_html and 'Versão 2.03' in guide_html
        status,public_html,_=get(guest,'index.php')
        assert status==200 and 'href="guia.php"' in public_html and 'Versão 2.03' in public_html
        assert 'id="public-refresh"' in public_html and 'id="public-refresh"' not in login_html
        with guest.open(base+'data.php?format=json') as response:
            assert 'no-store' in response.headers['Cache-Control']
            fresh=json.loads(response.read())
        assert len(fresh['data']['players'])==26 and len(fresh['data']['games'])==650
        assert json.loads(get(guest,'data.php?format=json&revision='+fresh['revision'])[1])['data'] is None
        assert json.loads(get(guest,'data.php?format=json&revision=old')[1])['data'] is not None
        for page in (login_html, guide_html, public_html):
            assert page.count('id="copa-credits"') == 1
            assert 'julio@projetos.tec.br' in page and 'data-copa-credits' in page
        def credits_preview(html):
            return html.replace('href="credits.css?', 'href="../painel_php/public/credits.css?').replace('src="credits.js?', 'src="../painel_php/public/credits.js?')
        guide_html = credits_preview(guide_html)
        login_html = credits_preview(login_html)
        (ROOT/'previews/guia.html').write_text(guide_html.replace('href="guia.css?', 'href="../painel_php/public/guia.css?'),encoding='utf-8')
        (ROOT/'previews/login.html').write_text(login_html.replace('href="admin.css?', 'href="../painel_php/public/admin.css?'),encoding='utf-8')
        print('OK: retorno publico, guia sem login e versao 2.03 consistente')
        status,html,url=get(guest,'auditoria.php')
        assert url.endswith('admin.php') and 'Histórico de ações' not in html
        athlete=client();get(athlete,'admin.php',{'login':'Atleta','password':'test-only'})
        assert get(athlete,'auditoria.php')[0]==403
        print('OK: visitante e botonista sem acesso à auditoria')
        normal_admin=client();get(normal_admin,'admin.php',{'login':'Gestor','password':'test-only'})
        assert get(normal_admin,'usuarios.php')[0]==403
        admin=client();status,html,_=get(admin,'admin.php',{'login':'','password':'test-only'})
        assert get(athlete,'avisos.php')[0]==403 and get(client(),'avisos.php')[2].endswith('admin.php')
        assert get(normal_admin,'avisos.php')[0]==200
        form=get(admin,'avisos.php')[1]
        notice={'csrf':csrf(form),'title':'Encontro','body':'⚽ **Atenção** [Local](https://example.org)','until':'2099-12-31T12:00'}
        def notices(): return json.loads(get(client(),'data.php?format=json')[1])['data']['notices']
        assert get(admin,'avisos.php',dict(notice,csrf='bad'))[0]==400
        for invalid in [dict(until='2099-02-30T10:00'),dict(until='2000-01-01T10:00'),dict(body='[x](javascript:alert)')]:
            get(admin,'avisos.php',dict(notice,**invalid))
        assert not notices()
        for title in ['Um','Dois']:
            assert 'Aviso publicado' in get(admin,'avisos.php',dict(notice,title=title))[1]
        assert 'dois avisos ativos' in get(admin,'avisos.php',notice)[1]
        assert [n['title'] for n in notices()]==['Dois','Um']
        first,second=notices()
        get(admin,'avisos.php',dict(notice,id=first['id'],revision=1))
        assert notices()[0]['revision']==2 and notices()[0]['body']==notice['body']
        get(admin,'avisos.php',dict(notice,id=first['id'],revision=2,end=1))
        assert notices()==[second]
        with sqlite3.connect(app/'test.sqlite') as isolated:
            isolated.execute('UPDATE notices SET expires=1')
            assert isolated.execute("SELECT count(*) FROM audit_log WHERE action LIKE 'Aviso %'").fetchone()[0]==4
        isolated.close()
        assert not notices()
        print('OK: notices, permissions, CSRF, links, limit, edits, audit and expiration')
        filters={'turn':1,'player':1,'opponent':2,'round':1,'status':'pending','attachment':'without','q':'','page':1,'date':'2026-09-20'}
        status,html,saved_url=get(admin,'admin.php?'+urlencode(filters),{'csrf':csrf(html),'reason':'Correcao conferida no teste','result_token':result_token(html),'game_id':1,'score_a':2,'score_b':1,'played_at':'2026-09-20'})
        assert all(f'{key}={value}' in saved_url for key,value in filters.items() if value!='')
        assert 'anexos.php?game=1' in html and 'id="game-1"' not in html
        assert 'Anexar / consultar' in html
        assert status==200
        status,html,_=get(admin,'usuarios.php')
        status,html,_=get(admin,'usuarios.php',{'csrf':csrf(html),'action':'create','name':'Teste <script>alert(1)</script>','username':'novo','email':'teste@example.invalid','player_id':'','role':'admin'})
        assert status==200 and 'Usuário cadastrado' in html
        status,html,_=get(admin,'usuarios.php',{'csrf':csrf(html),'action':'toggle','user_id':3})
        assert status==200
        db=sqlite3.connect(app/'test.sqlite')
        status,date_form,_=get(admin,'admin.php')
        original=db.execute('SELECT score_a,score_b,played_at FROM games WHERE id=1').fetchone()
        token_before=result_token(date_form)
        status,missing_date,url=get(admin,'admin.php?player=1&opponent=2',dict(csrf=csrf(date_form),game_id=1,score_a=0,score_b=7,played_at='',result_token=token_before,reason='Conferido <teste>'))
        assert 'Preencha a data do jogo antes de salvar' in missing_date and 'player=1' in url
        assert re.search(r'name="score_a"[^>]*value="0"',missing_date)
        assert re.search(r'name="score_b"[^>]*value="7"',missing_date)
        assert 'Conferido &lt;teste&gt;' in missing_date and result_token(missing_date)==token_before
        assert db.execute('SELECT score_a,score_b,played_at FROM games WHERE id=1').fetchone()==original

        for invalid_date in ['2026-02-30','2026-04-31','2026-02-29','0000-01-01']:
            status,date_form,_=get(admin,'admin.php',{'csrf':csrf(date_form),'game_id':1,'score_a':9,'score_b':9,'played_at':invalid_date})
            assert status==200 and db.execute('SELECT score_a,score_b,played_at FROM games WHERE id=1').fetchone()==original
        assert db.execute("SELECT COUNT(*) FROM email_notifications WHERE status='sent'").fetchone()[0]>0
        print('OK: datas impossiveis recusadas na rota HTTP; avisos enviados apos salvar')
        actions=[row[0] for row in db.execute('SELECT action FROM audit_log')]
        assert all(a in actions for a in ['Resultado salvo','Usuário cadastrado','Convite emitido','Convite enviado','Acesso alterado'])
        status,html,_=get(admin,'auditoria.php?actor=Administrador%20principal')
        assert status==200 and 'Resultado salvo' in html and '<script>alert(1)</script>' not in html and '&lt;script&gt;' in html
        assert 'Não se aplica' in html and 'Gols do jogador(a) A' in html
        print('OK: resultados, usuários e convites auditados; saída HTML escapada')
        status,filtered,_=get(admin,'auditoria.php?'+urlencode({'action':'Resultado salvo','actor':'Administrador principal'}))
        assert filtered.count('<article class="admin-card">')==1
        assert 'Nenhum registro' in get(admin,'auditoria.php?start=2099-01-01')[1]
        assert 'Informe datas válidas' in get(admin,'auditoria.php?start=invalid')[1]
        # A gravação de resultado deve bloquear CSRF inválido sem criar log.
        before=db.execute('SELECT COUNT(*) FROM audit_log').fetchone()[0]
        assert get(admin,'admin.php',{'csrf':'errado','game_id':1,'score_a':9,'score_b':9,'played_at':'2026-09-20'})[0]==400
        assert db.execute('SELECT COUNT(*) FROM audit_log').fetchone()[0]==before
        print('OK: filtros e bloqueio de CSRF')
        invite_token='fixture-invite-only'
        db.execute('UPDATE user_invites SET token_hash=? WHERE user_id=3',(hashlib.sha256(invite_token.encode()).hexdigest(),));db.commit()
        status,_,_=get(client(),'invite.php',{'t':invite_token,'password':'fixture-pass-only','confirmation':'fixture-pass-only'})
        assert status==200
        assert db.execute("SELECT COUNT(*) FROM audit_log WHERE action='Senha definida e conta ativada'").fetchone()[0]==1
        status,form,_=get(admin,'backup.php')
        status,form,_=get(admin,'backup.php',{'csrf':csrf(form),'action':'create'})
        assert status==200
        backup_name=next((app/'backups').glob('*.sqlite')).name
        status,form,_=get(admin,'admin.php')
        get(admin,'admin.php',{'csrf':csrf(form),'reason':'Correcao conferida no teste','result_token':result_token(form),'game_id':1,'score_a':5,'score_b':0,'played_at':'2026-09-21'})
        before=db.execute('SELECT COUNT(*) FROM audit_log').fetchone()[0]
        status,form,_=get(admin,'backup.php')
        status,form,_=get(admin,'backup.php',{'csrf':csrf(form),'action':'restore','backup_name':backup_name})
        assert status==200 and 'Backup restaurado.' in form
        assert db.execute('SELECT score_a FROM games WHERE id=1').fetchone()[0]==2
        assert db.execute('SELECT COUNT(*) FROM audit_log').fetchone()[0]==before+1
        with admin.open(base+'backup.php?'+urlencode({'download':backup_name})) as response:
            assert response.read(16).startswith(b'SQLite format 3')
        assert db.execute("SELECT COUNT(*) FROM audit_log WHERE action='Backup baixado'").fetchone()[0]==1
        safety_name=next((app/'backups').glob('*-antes-da-restauracao.sqlite')).name
        for who in (admin,normal_admin):
            with who.open(base+'backup.php?'+urlencode({'download':safety_name})) as response:
                assert response.read(16).startswith(b'SQLite format 3')
                assert safety_name in response.headers['Content-Disposition']
        assert get(athlete,'backup.php?'+urlencode({'download':safety_name}))[0]==403
        for invalid in ['../'+safety_name, safety_name+'\n',safety_name+'.txt','config.php','copa-lago-de-pedra-20000101-000000-antes-da-restauracao.sqlite']:
            assert get(admin,'backup.php?'+urlencode({'download':invalid}))[0]==404
        print('OK: download de copia anterior a restauracao, permissoes e rejeicao de caminhos invalidos')
        print('OK: ativação e restauração pelas rotas reais preservam auditoria')
        # Guarda somente uma prévia com dados fictícios.
        (ROOT/'previews').mkdir(exist_ok=True)
        preview=html.replace('href="admin.css?', 'href="../painel_php/public/admin.css?')
        (ROOT/'previews/auditoria.html').write_text(preview,encoding='utf-8')
        status,own_form,_=get(athlete,'botonistas.php')
        assert status==200 and 'Corrigir meu nome' in own_form
        assert own_form.count('name="player_id"')==1
        assert get(athlete,'botonistas.php',{'csrf':csrf(own_form),'player_id':2,'old_name':'Jogador 2','name':'Outro'})[0]==403
        assert get(guest,'botonistas.php')[2].endswith('admin.php')
        before_games=db.execute('SELECT * FROM games ORDER BY id').fetchall()
        before_users=db.execute('SELECT * FROM users ORDER BY id').fetchall()
        status,form,_=get(admin,'botonistas.php')
        assert status==200 and 'Corrigir nomes' in form
        assert get(admin,'botonistas.php',{'csrf':'invalido','player_id':1,'old_name':'Jogador 1','name':'Mateus Adorno'})[0]==400
        status,form,_=get(admin,'botonistas.php',{'csrf':csrf(form),'player_id':1,'old_name':'Jogador 1','name':'Mateus Adorno'})
        assert status==200 and 'Nome salvo.' in form
        assert db.execute('SELECT name FROM players WHERE id=1').fetchone()[0]=='Mateus Adorno'
        assert db.execute('SELECT * FROM games ORDER BY id').fetchall()==before_games
        assert db.execute('SELECT * FROM users ORDER BY id').fetchall()==before_users
        event=db.execute("SELECT before_json,after_json FROM audit_log WHERE action='Nome de botonista corrigido'").fetchone()
        assert 'Jogador 1' in event[0] and 'Mateus Adorno' in event[1]
        for name,old in [('','Mateus Adorno'),('jogador 2','Mateus Adorno'),('Outro nome','Jogador 1')]:
            status,form,_=get(admin,'botonistas.php',{'csrf':csrf(form),'player_id':1,'old_name':old,'name':name})
            assert 'role="alert"' in form
            assert db.execute('SELECT name FROM players WHERE id=1').fetchone()[0]=='Mateus Adorno'
        assert 'Mateus Adorno' in get(guest,'data.php')[1]
        assert db.execute("SELECT COUNT(*) FROM audit_log WHERE action='Nome de botonista corrigido'").fetchone()[0]==1
        print('OK: correção de nome autorizada e auditada, dados preservados, validações e atualização pública')
        db.execute("CREATE TRIGGER fail_name_log BEFORE INSERT ON audit_log BEGIN SELECT RAISE(ABORT, 'teste'); END");db.commit()
        status,form,_=get(admin,'botonistas.php',{'csrf':csrf(form),'player_id':1,'old_name':'Mateus Adorno','name':'Nome diferente'})
        assert 'Nenhuma alteração foi confirmada' in form
        assert db.execute('SELECT name FROM players WHERE id=1').fetchone()[0]=='Mateus Adorno'
        print('OK: falha de auditoria desfaz a correção de nome')
        db.execute('DROP TRIGGER fail_name_log');db.commit()
        status,own_form,_=get(athlete,'botonistas.php')
        status,own_form,_=get(athlete,'botonistas.php',{'csrf':csrf(own_form),'player_id':1,'old_name':'Mateus Adorno','name':'Mateus Corrigido'})
        assert status==200 and 'Nome salvo.' in own_form
        assert db.execute('SELECT name FROM players WHERE id=1').fetchone()[0]=='Mateus Corrigido'
        event=db.execute("SELECT actor FROM audit_log WHERE action='Nome de botonista corrigido' ORDER BY rowid DESC LIMIT 1").fetchone()[0]
        assert 'Atleta' in event
        print('OK: botonista corrige somente o proprio nome, com autoria na auditoria')
        status,access_form,_=get(admin,'usuarios.php')
        assert 'Salvar privilégios' in access_form
        assert get(athlete,'usuarios.php',{'action':'privilege','user_id':2,'role':'admin'})[0]==403
        assert get(normal_admin,'usuarios.php',{'action':'privilege','user_id':2,'role':'admin'})[0]==403
        assert get(admin,'usuarios.php',{'csrf':'invalid','action':'privilege','user_id':2,'role':'admin','previous_player':'1','previous_role':'player'})[0]==400
        status,access_form,_=get(admin,'usuarios.php',{'csrf':csrf(access_form),'action':'privilege','user_id':2,'role':'admin','previous_player':'1','previous_role':'player'})
        assert db.execute('SELECT player_id FROM users WHERE id=2').fetchone()[0] is None
        assert get(athlete,'auditoria.php')[0]==200
        assert get(athlete,'usuarios.php')[0]==403
        status,access_form,_=get(admin,'usuarios.php',{'csrf':csrf(access_form),'action':'privilege','user_id':2,'role':'player','player_id':2,'previous_player':'','previous_role':'admin'})
        assert db.execute('SELECT player_id FROM users WHERE id=2').fetchone()[0]==2
        assert get(athlete,'auditoria.php')[0]==403
        assert get(athlete,'backup.php')[0]==403
        status,own_form,_=get(athlete,'botonistas.php')
        assert 'value="Jogador 2"' in own_form
        assert get(athlete,'botonistas.php',{'csrf':csrf(own_form),'player_id':1,'old_name':'Mateus Corrigido','name':'Outro'})[0]==403
        for params in [{'role':'player','player_id':9999,'previous_player':'2','previous_role':'player'}, {'role':'master','previous_player':'2','previous_role':'player'}, {'role':'admin','previous_player':'1','previous_role':'player'}]:
            status,access_form,_=get(admin,'usuarios.php',dict(csrf=csrf(access_form),action='privilege',user_id=2,**params))
            assert db.execute('SELECT player_id FROM users WHERE id=2').fetchone()[0]==2
        assert db.execute("SELECT COUNT(*) FROM audit_log WHERE action='Privilégios alterados'").fetchone()[0]==2
        status,backup_form,_=get(normal_admin,'backup.php')
        assert status==200
        assert get(normal_admin,'backup.php',{'csrf':csrf(backup_form),'action':'restore','backup_name':backup_name})[0]==403
        db.execute("CREATE TRIGGER fail_privilege_log BEFORE INSERT ON audit_log BEGIN SELECT RAISE(ABORT, 'teste'); END");db.commit()
        status,access_form,_=get(admin,'usuarios.php',{'csrf':csrf(access_form),'action':'privilege','user_id':2,'role':'admin','previous_player':'2','previous_role':'player'})
        assert db.execute('SELECT player_id FROM users WHERE id=2').fetchone()[0]==2
        assert 'Nenhuma alteração foi confirmada' in access_form
        print('OK: apenas acesso principal muda niveis; sessoes abertas respeitam promocao e rebaixamento')
        notice=db.execute('SELECT event_id,attempts FROM email_notifications ORDER BY rowid DESC LIMIT 1').fetchone()
        assert notice is not None
        db.execute("UPDATE email_notifications SET status='failed' WHERE event_id=?",(notice[0],));db.commit()
        status,notice_form,_=get(admin,'auditoria.php')
        assert status==200 and 'Tentar enviar aviso novamente' in notice_form
        assert get(normal_admin,'auditoria.php',{'csrf':csrf(notice_form),'notification':notice[0]})[0]==403
        assert get(admin,'auditoria.php',{'csrf':'invalid','notification':notice[0]})[0]==400
        status,notice_form,_=get(admin,'auditoria.php',{'csrf':csrf(notice_form),'notification':notice[0]})
        assert db.execute('SELECT status,attempts FROM email_notifications WHERE event_id=?',(notice[0],)).fetchone()==('sent',notice[1]+1)
        print('OK: falha de e-mail visivel e reenvio restrito ao acesso principal')
        db.execute('DROP TRIGGER fail_privilege_log');db.commit()
        status,details_form,_=get(admin,'usuarios.php')
        params={'csrf':csrf(details_form),'action':'details','user_id':1,'name':'Gestor Atualizado','email':'gestor.novo@example.invalid','previous_name':'Gestor','previous_email':'Gestor@example.invalid'}
        assert get(normal_admin,'usuarios.php',params)[0]==403
        assert get(athlete,'usuarios.php',params)[0]==403
        assert get(admin,'usuarios.php',dict(params,csrf='invalid'))[0]==400
        details_status,details_reply,_=get(admin,'usuarios.php',params)
        assert details_status==200
        assert db.execute('SELECT name,email FROM users WHERE id=1').fetchone()==('Gestor Atualizado','gestor.novo@example.invalid'), re.findall(r'<p class="flash"[^>]*>(.*?)</p>',details_reply)
        event=db.execute("SELECT event_id FROM audit_log WHERE action='Dados de usuário alterados' ORDER BY rowid DESC LIMIT 1").fetchone()[0]
        assert set(db.execute('SELECT recipient,status FROM email_notifications WHERE event_id=?',(event,)).fetchall())=={('gestor@example.invalid','sent'),('gestor.novo@example.invalid','sent')}
        password_notice=db.execute("SELECT COUNT(*) FROM email_notifications n JOIN audit_log a ON a.event_id=n.event_id WHERE a.action='Senha definida e conta ativada' AND n.audience='account' AND n.recipient='teste@example.invalid' AND n.status='sent'").fetchone()[0]
        assert password_notice>=1
        print('OK: edicao HTTP restrita ao principal, CSRF e avisos de nome/email/senha')

        revoke_tokens=['cancelar-convite-a','cancelar-convite-b']
        for token in revoke_tokens:
            db.execute("INSERT INTO user_invites(user_id,token_hash,expires_at,created_at) VALUES (3,?,'2099-01-01T00:00:00+00:00','2026-09-27T00:00:00+00:00')",(hashlib.sha256(token.encode()).hexdigest(),))
        other_hash=hashlib.sha256(b'convite-outro-usuario').hexdigest()
        db.execute("INSERT INTO user_invites(user_id,token_hash,expires_at,created_at) VALUES (2,?,'2099-01-01T00:00:00+00:00','2026-09-27T00:00:00+00:00')",(other_hash,));db.commit()
        opened=client()
        assert 'Nova senha' in get(opened,'invite.php?t='+revoke_tokens[0])[1]
        password_before=db.execute('SELECT password_hash FROM users WHERE id=3').fetchone()[0]
        used_before=db.execute('SELECT id,used_at FROM user_invites WHERE user_id=3 AND used_at IS NOT NULL').fetchall()
        status,user_form,_=get(admin,'usuarios.php')
        assert get(admin,'usuarios.php',{'csrf':'invalid','action':'toggle','user_id':3})[0]==400
        assert get(normal_admin,'usuarios.php',{'csrf':csrf(user_form),'action':'toggle','user_id':3})[0]==403
        db.execute("CREATE TRIGGER fail_cancel BEFORE UPDATE ON user_invites WHEN OLD.user_id=3 AND OLD.used_at IS NULL BEGIN SELECT RAISE(ABORT, 'falha simulada'); END");db.commit()
        assert 'Nenhuma alteração foi confirmada' in get(admin,'usuarios.php',{'csrf':csrf(user_form),'action':'toggle','user_id':3})[1]
        assert db.execute('SELECT is_active FROM users WHERE id=3').fetchone()[0]==1
        assert db.execute('SELECT COUNT(*) FROM user_invites WHERE user_id=3 AND used_at IS NULL').fetchone()[0]==2
        db.execute('DROP TRIGGER fail_cancel');db.commit()
        status,user_form,_=get(admin,'usuarios.php',{'csrf':csrf(user_form),'action':'toggle','user_id':3})
        assert status==200 and db.execute('SELECT is_active FROM users WHERE id=3').fetchone()[0]==0
        assert db.execute('SELECT COUNT(*) FROM user_invites WHERE user_id=3 AND used_at IS NULL').fetchone()[0]==0
        assert db.execute('SELECT used_at FROM user_invites WHERE token_hash=?',(other_hash,)).fetchone()[0] is None
        for ident,used_at in used_before:
            assert db.execute('SELECT used_at FROM user_invites WHERE id=?',(ident,)).fetchone()[0]==used_at
        for token in revoke_tokens:
            assert 'Convite indisponível' in get(opened,'invite.php?t='+token)[1]
            assert 'Convite indisponível' in get(opened,'invite.php',{'t':token,'password':'new-test-pass','confirmation':'new-test-pass'})[1]
        assert db.execute('SELECT is_active,password_hash FROM users WHERE id=3').fetchone()==(0,password_before)
        # Um NOVO convite emitido explicitamente pelo acesso principal continua permitido.
        status,user_form,_=get(admin,'usuarios.php',{'csrf':csrf(user_form),'action':'resend','user_id':3})
        fresh='novo-convite-autorizado'
        db.execute('UPDATE user_invites SET token_hash=? WHERE user_id=3 AND used_at IS NULL',(hashlib.sha256(fresh.encode()).hexdigest(),));db.commit()
        assert get(client(),'invite.php',{'t':fresh,'password':'new-test-pass','confirmation':'new-test-pass'})[0]==200
        assert db.execute('SELECT is_active FROM users WHERE id=3').fetchone()[0]==1
        assert 'Convite indisponível' in get(opened,'invite.php?t='+revoke_tokens[0])[1]
        print('OK: desativação atômica cancela convites, bloqueia formulário antigo e preserva outros usuários; novo convite autorizado funciona')
        for attempt in range(4):
            status,body,_=get(client(),'admin.php',{'login':'gestor','password':'senha-errada-secreta'})
            assert status==200 and 'Login, e-mail ou senha inválidos' in body
        status,body,_=get(client(),'sumula-login.php',{'login':'gestor.novo@example.invalid','password':'senha-errada-secreta','game_id':10})
        assert status==429 and 'Aguarde 15' in body
        assert get(client(),'admin.php',{'login':'Gestor','password':'test-only'})[0]==429
        assert get(guest,'index.php')[0]==200
        assert get(normal_admin,'admin.php')[0]==200
        other=client()
        assert get(other,'admin.php',{'login':'Atleta','password':'test-only'})[0]==200
        master_audit=get(admin,'auditoria.php')[1]
        regular_audit=get(normal_admin,'auditoria.php')[1]
        assert 'Bloqueio temporário iniciado' in master_audit and 'Origem (IP)' in master_audit
        assert 'Bloqueio temporário iniciado' not in regular_audit and 'Autenticação recusada' not in regular_audit
        assert 'senha-errada-secreta' not in str(db.execute('SELECT * FROM audit_log').fetchall())
        db.execute('UPDATE login_limits SET blocked_until=1');db.commit()
        assert get(client(),'admin.php',{'login':'Gestor','password':'test-only'})[0]==200
        for attempt in range(5):
            status,body,_=get(client(),'admin.php',{'login':'','password':'senha-errada-secreta'})
            assert status==(429 if attempt==4 else 200)
        assert get(client(),'admin.php',{'login':'','password':'test-only'})[0]==429
        assert get(admin,'usuarios.php')[0]==200
        assert get(client(),'sumula-login.php',{'login':'Gestor','password':'test-only','game_id':10})[0]==200
        print('OK: bloqueio HTTP compartilhado, acesso principal protegido, consulta pública e sessões mantidas, logs restritos')
        status,form,_=get(admin,'sumula.php?game=650')
        assert status==200
        status,sheet,_=get(admin,'sumula.php?game=650',{'csrf':csrf(form),'match_date':date.today().isoformat()})
        assert status==200 and 'id="sumula-qr"' in sheet and 'api.qrserver.com' not in sheet
        notice_id=db.execute("SELECT event_id FROM audit_log WHERE action='Súmula gerada' AND target='Jogo 650' ORDER BY rowid DESC LIMIT 1").fetchone()[0]
        expected_emails={row[0].lower() for row in db.execute('SELECT email FROM users WHERE player_id IN (1,2)')} | {'organizer@example.invalid'}
        delivered={row[0] for row in db.execute("SELECT recipient FROM email_notifications WHERE event_id=? AND status='sent'",(notice_id,))}
        assert expected_emails and expected_emails.issubset(delivered)

        assert 'vendor/qrcode-generator/qrcode.js' in sheet and 'id="print-sumula" disabled' in sheet
        assert get(guest,'vendor/qrcode-generator/qrcode.js')[0]==200
        fixture=sheet.replace('href="sumula.css?', 'href="../painel_php/public/sumula.css?').replace('src="vendor/', 'src="../painel_php/public/vendor/').replace('src="sumula-qr.js?', 'src="../painel_php/public/sumula-qr.js?')
        fixture=fixture.replace('src="asset.php?file=', 'src="../site/')
        (ROOT/'previews/sumula-local.html').write_text(fixture,encoding='utf-8')
        assert get(admin,'sumula.php?game=1')[0]==409
        print('OK: sumula com QR local, recursos locais e bloqueio para jogo concluido')

        (ROOT/'previews/usuarios.html').write_text(get(admin,'usuarios.php')[1].replace('href="admin.css?', 'href="../painel_php/public/admin.css?'),encoding='utf-8')
        # Link an existing administrator without restricting access or guessing names.
        status,roles_form,_=get(admin,'usuarios.php')
        status,roles_form,_=get(admin,'usuarios.php',{'csrf':csrf(roles_form),'action':'privilege','user_id':1,'role':'admin','player_id':1,'previous_player':'','previous_role':'admin'})
        assert db.execute('SELECT role,player_id FROM users WHERE id=1').fetchone()==('admin',1)
        assert get(normal_admin,'auditoria.php')[0]==200
        assert get(normal_admin,'usuarios.php')[0]==403
        db.execute('UPDATE games SET player_a_id=2,player_b_id=3 WHERE id=649');db.commit()
        assert get(normal_admin,'sumula.php?game=649')[0]==200
        assert get(client(),'sumula-login.php',{'login':'Gestor','password':'test-only','game_id':649})[0]==200
        status,form,_=get(normal_admin,'sumula.php?game=650')
        assert get(normal_admin,'sumula.php?game=650',{'csrf':csrf(form),'match_date':date.today().isoformat()})[0]==200
        event=db.execute("SELECT event_id FROM audit_log WHERE target='Jogo 650' ORDER BY rowid DESC LIMIT 1").fetchone()[0]
        assert db.execute("SELECT status FROM email_notifications WHERE event_id=? AND recipient='gestor.novo@example.invalid'",(event,)).fetchone()==('sent',)
        status,audit_html,_=get(normal_admin,'auditoria.php')
        assert 'Ver destinatários dos avisos' in audit_html and 'gestor.novo@example.invalid' in audit_html and 'organizer@example.invalid' in audit_html
        print('OK: administrador vinculado acessa outros jogos, recebe aviso pessoal e auditoria mostra destinatarios')

        # Two sessions open the same result; only the first save may succeed.
        first=get(admin,'admin.php')[1]
        second=get(normal_admin,'admin.php')[1]
        old=result_token(second)
        get(admin,'admin.php',{'csrf':csrf(first),'reason':'Correcao conferida no teste','result_token':result_token(first),'game_id':1,'score_a':7,'score_b':4,'played_at':'2026-09-20'})
        counts=db.execute('SELECT COUNT(*) FROM audit_log').fetchone()[0],db.execute('SELECT COUNT(*) FROM email_notifications').fetchone()[0]
        status,conflict,url=get(normal_admin,'admin.php',{'csrf':csrf(second),'reason':'Correcao conferida no teste','result_token':old,'game_id':1,'score_a':9,'score_b':9,'played_at':'2026-09-21'})
        assert status==200 and 'Sua alteração não foi salva' in conflict and url.endswith('admin.php')
        assert db.execute('SELECT score_a,score_b FROM games WHERE id=1').fetchone()==(7,4)
        assert counts==(db.execute('SELECT COUNT(*) FROM audit_log').fetchone()[0],db.execute('SELECT COUNT(*) FROM email_notifications').fetchone()[0])
        get(normal_admin,'admin.php',{'csrf':csrf(conflict),'reason':'Correcao conferida no teste','result_token':result_token(conflict),'game_id':1,'score_a':8,'score_b':4,'played_at':'2026-09-20'})
        assert db.execute('SELECT score_a FROM games WHERE id=1').fetchone()[0]==8
        print('OK: duas sessoes preservam resultado mais recente e permitem salvar apos conferir')

        # Both sheet formats remain available; digital submission uses the same game.
        status,choice,_=get(admin,'sumula.php?game=648')
        assert status==200 and 'name="mode" value="print"' in choice and 'name="mode" value="digital"' in choice
        status,digital,url=get(admin,'sumula.php?game=648',{'csrf':csrf(choice),'match_date':date.today().isoformat(),'mode':'digital'})
        assert status==200 and 'digital-form' in digital and 'sumula-digital.php' in url
        assert get(guest,'sumula-digital.php?game=648&date='+date.today().isoformat())[0]==403
        link=db.execute('SELECT token FROM referee_links WHERE game_id=648').fetchone()[0]
        path='sumula-digital.php?t='+link
        status,digital,_=get(guest,path)
        assert status==200
        def hidden(html,name): return re.search('name="'+name+'" value="([^\"]*)"',html).group(1)
        inputs=dict(venue='Local ficticio',time='10:00',table='2',referee='Arbitro de teste',notes='Teste de assinatura',first_a='1',first_b='0',second_a='2',second_b='1')
        assert get(guest,path,dict(inputs,csrf='invalid',mode='draft',revision=0,result_token=hidden(digital,'result_token')))[0]==422
        status,draft,_=get(guest,path,dict(inputs,csrf=csrf(digital),mode='draft',revision=0,result_token=hidden(digital,'result_token')))
        assert status==200 and db.execute('SELECT score_a FROM games WHERE id=648').fetchone()[0] is None
        assert 'id="game-648"' not in get(admin,'admin.php?attachment=with')[1]
        assert 'sumula-digital.php?document=' not in get(admin,'anexos.php?game=648')[1]
        fixture=draft.replace('href="admin.css"','href="../painel_php/public/admin.css"').replace('href="digital.css?', 'href="../painel_php/public/digital.css?').replace('src="digital.js?', 'src="../painel_php/public/digital.js?')
        (ROOT/'previews/digital-form.html').write_text(fixture,encoding='utf-8')
        sig=json.dumps([[[10+i*20,50+i%2*30] for i in range(12)]])
        status,receipt,_=get(guest,path,dict(inputs,csrf=csrf(draft),mode='final',revision=hidden(draft,'revision'),result_token=hidden(draft,'result_token'),consent=1,signature_a=sig,signature_b=sig,signature_referee=sig))
        assert status==200 and receipt.count('<polyline')==3
        assert 'REGRA 12 TOQUES' in receipt and 'copa-logo' in receipt and 'liga-logo' in receipt and 'TURNO' in receipt
        assert 'class="filled"' in receipt and 'HORÁRIO' in receipt
        assert get(guest,'digital-final.php')[0]==404
        assert db.execute('SELECT score_a,score_b FROM games WHERE id=648').fetchone()==(3,1)
        doc=db.execute('SELECT id FROM digital_sheets WHERE game_id=648').fetchone()[0]
        assert get(client(),'sumula-digital.php?document='+str(doc))[0]==403
        assert get(client(),path)[0]==403
        assert get(normal_admin,'sumula-digital.php?document='+str(doc))[0]==200
        assert get(admin,'sumulas-digitais.php')[0]==200
        fixture=receipt.replace('<head>','<head><base href="/painel_php/public/">').replace('asset.php?file=lago_de_pedra.png','/site/lago_de_pedra.png').replace('asset.php?file=liga_mogiana.png','/site/liga_mogiana.png')
        (ROOT/'previews/digital-final.html').write_text(fixture,encoding='utf-8')
        assert 'Resultado já enviado' in get(client(),'arbitro.php?t='+link)[1]
        print('OK: escolha papel/digital, CSRF, rascunho, assinaturas, finalizacao e consulta privada HTTP')

        # Public workbook exports every row, ignoring page filters, without private data.
        db.execute('UPDATE players SET name=? WHERE id=1',('João & <Teste>',))
        db.execute('UPDATE players SET name=? WHERE id=2',('Antônio de Oliveira e Albuquerque Júnior',))
        db.execute('UPDATE games SET score_a=0,score_b=0,played_at=? WHERE id=2',('2024-02-29',))
        db.execute('UPDATE games SET player_a_id=1,player_b_id=3,round_number=2,turn_number=1,score_a=0,score_b=0 WHERE id=648')
        db.execute('UPDATE games SET player_a_id=3,player_b_id=1,round_number=27,turn_number=2 WHERE id=649')
        db.execute('UPDATE games SET player_a_id=2,player_b_id=3 WHERE id=650')
        db.execute("UPDATE users SET role='player',player_id=1,is_active=1 WHERE id=2")
        db.commit()
        # First entry remains available; existing results are protected on the server.
        db.execute('INSERT INTO games(id,round_number,game_number,turn_number,player_a_id,player_b_id) VALUES (651,50,651,2,1,2)')
        db.commit()
        url='admin.php?round=50'
        first=get(athlete,url)[1]
        old_token=result_token(first,651)
        entry={'csrf':csrf(first),'result_token':old_token,'game_id':651,'score_a':0,'score_b':0,'played_at':'2026-09-20'}
        assert get(athlete,'admin.php',entry)[0]==200
        assert db.execute('SELECT score_a,score_b FROM games WHERE id=651').fetchone()==(0,0)
        readonly=get(athlete,url)[1]
        card=re.search(r'<article class="admin-card" id="game-651".*?</article>',readonly).group(0)
        assert 'game-form' not in card and 'Resultado registrado.' in card
        admin_form=get(admin,url)[1]
        fresh_token=result_token(admin_form,651)
        baseline=db.execute('SELECT * FROM games WHERE id=651').fetchone()
        counts=lambda: (db.execute('SELECT COUNT(*) FROM audit_log').fetchone()[0],db.execute('SELECT COUNT(*) FROM email_notifications').fetchone()[0])
        before_counts=counts()
        for token,a,b,d in [(old_token,9,9,'2026-09-20'),(fresh_token,0,0,'2026-09-21'),(fresh_token,'','','')]:
            get(athlete,'admin.php',dict(entry,result_token=token,score_a=a,score_b=b,played_at=d,reason='Tentativa indevida'))
            assert db.execute('SELECT * FROM games WHERE id=651').fetchone()==baseline
            assert counts()==before_counts
        correction=dict(entry,csrf=csrf(admin_form),result_token=fresh_token,score_a=2,score_b=1)
        get(admin,'admin.php',correction)
        assert db.execute('SELECT * FROM games WHERE id=651').fetchone()==baseline
        assert counts()==before_counts
        get(admin,'admin.php',dict(correction,reason='Conferido com a sumula'))
        assert db.execute('SELECT score_a,score_b FROM games WHERE id=651').fetchone()==(2,1)
        event=db.execute("SELECT after_json FROM audit_log WHERE target='Jogo 651' ORDER BY rowid DESC LIMIT 1").fetchone()[0]
        assert json.loads(event)['justificativa']=='Conferido com a sumula'
        assert 'Conferido com a sumula' in get(admin,'auditoria.php')[1]
        # A regular administrator who also plays can correct the date and remove a result.
        form=get(normal_admin,url)[1]
        get(normal_admin,'admin.php',dict(correction,csrf=csrf(form),result_token=result_token(form,651),played_at='2026-09-21',reason='Data conferida pela organizacao'))
        assert db.execute('SELECT played_at FROM games WHERE id=651').fetchone()[0]=='2026-09-21'
        form=get(normal_admin,url)[1]
        get(normal_admin,'admin.php',dict(correction,csrf=csrf(form),result_token=result_token(form,651),score_a='',score_b='',played_at='',reason='Registro duplicado identificado'))
        assert db.execute('SELECT score_a,score_b,played_at FROM games WHERE id=651').fetchone()==(None,None,None)
        db.execute('DELETE FROM games WHERE id=651');db.commit()
        print('OK: primeiro registro, empate zero, somente consulta, POST forjado/antigo bloqueado sem email, justificativa obrigatoria e auditada, administrador participante corrige/remove')
        # Uploaded sheets live on disk, with metadata only in SQLite.
        from urllib.request import Request
        upload_tokens={}
        def upload_sheet(who,filename,content,**extra):
            query=extra.pop('_query','')
            form=get(who,'anexos.php?game=1'+query)[1]
            if 'name="csrf"' in form: upload_tokens[who]=csrf(form)
            data=dict(csrf=upload_tokens[who],action='upload');data.update(extra)
            boundary='sheet-fixture-boundary'
            parts=[(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n').encode() for key,value in data.items()]
            parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n').encode()+content+b'\r\n')
            parts.append(f'--{boundary}--\r\n'.encode())
            with who.open(Request(base+'anexos.php?game=1'+query,b''.join(parts),{'Content-Type':'multipart/form-data; boundary='+boundary}),timeout=10) as response:return response.read().decode()
        assert get(guest,'anexos.php?game=1')[2].endswith('admin.php')
        assert get(athlete,'anexos.php?game=650')[0]==403
        png=(ROOT/'site/lago_de_pedra_256.png').read_bytes()
        result_before=db.execute('SELECT score_a,score_b,played_at FROM games WHERE id=1').fetchone()
        assert 'PDF, JPG ou PNG' in upload_sheet(athlete,'script.php',b'<?php echo 123;')
        upload_sheet(athlete,'fake.png',b'not an image at all')
        upload_sheet(athlete,'large.png',b'x'*(2*1024*1024+1))
        upload_sheet(athlete,'csrf.png',png,csrf='wrong')
        assert db.execute('SELECT COUNT(*) FROM game_attachments').fetchone()[0]==0
        context='&turn=1&player=1&opponent=2&round=1&status=played&attachment=without&page=2&q=Teste%20%26%20nome&date=2026-09-20'
        uploaded=upload_sheet(athlete,'frente.png',png,_query=context)
        from html import unescape
        back=unescape(re.search(r'href="([^"]+)">← Voltar ao painel',uploaded).group(1))
        from urllib.parse import parse_qs, urlsplit
        assert parse_qs(urlsplit(back).query)==parse_qs(context[1:]) and back.startswith('admin.php?')
        assert 'https://example.invalid' not in get(athlete,'anexos.php?game=1&return=https://example.invalid')[1]
        panel=get(admin,'admin.php?player=1&opponent=2&attachment=with')[1]
        assert 'game=1&amp;' in panel and 'opponent=2' in panel
        assert 'attachment=without' in get(athlete,back)[2]
        print('OK: upload preserves panel filters and local return link; filters remain active after returning')
        aid=db.execute('SELECT id FROM game_attachments').fetchone()[0]
        disk=app/'sumulas'/(aid+'.php')
        assert disk.exists() and disk.read_bytes().endswith(png)
        assert not any(col[2].upper()=='BLOB' for col in db.execute('PRAGMA table_info(game_attachments)'))
        assert subprocess.check_output(PHP_ARGS+[str(disk)])==b'' # PHP wrapper cannot serve the bytes directly.
        with athlete.open(base+'anexos.php?file='+aid+'&download=1') as response:
            assert response.read()==png and response.headers['Content-Type']=='image/png'
        with athlete.open(base+'anexos.php?file='+aid) as response:
            assert 'sandbox' in response.headers['Content-Security-Policy']
        db.execute('UPDATE users SET player_id=3 WHERE id=2');db.commit()
        assert get(athlete,'anexos.php?file='+aid)[0]==404
        db.execute('UPDATE users SET player_id=1 WHERE id=2');db.commit()
        form=get(athlete,'anexos.php?game=1')[1]
        get(athlete,'anexos.php?game=1',dict(csrf=csrf(form),action='remove',id=aid))
        upload_sheet(athlete,'replacement.png',png,replace=aid)
        assert db.execute('SELECT removed_at FROM game_attachments WHERE id=?',(aid,)).fetchone()[0] is None
        upload_sheet(athlete,'verso.png',png)
        upload_sheet(athlete,'terceiro.png',png)
        assert db.execute('SELECT COUNT(*) FROM game_attachments WHERE removed_at IS NULL').fetchone()[0]==2
        upload_sheet(admin,'corrigida.png',png,replace=aid)
        assert db.execute('SELECT removed_at FROM game_attachments WHERE id=?',(aid,)).fetchone()[0]
        assert get(admin,'anexos.php?file='+aid)[0]==404
        assert db.execute('SELECT score_a,score_b,played_at FROM games WHERE id=1').fetchone()==result_before
        assert 'Súmula anexada' in get(athlete,'admin.php')[1]
        # Full archive and restore recover physical files as well as metadata.
        time.sleep(1.05)
        backups_before={p.name for p in (app/'backups').glob('*.sqlite')}
        form=get(admin,'backup.php')[1]
        get(admin,'backup.php',dict(csrf=csrf(form),action='create'))
        full_name=next(p.name for p in (app/'backups').glob('*.sqlite') if p.name not in backups_before)
        with admin.open(base+'backup.php?'+urlencode(dict(download=full_name,complete=1))) as response:
            archive=zipfile.ZipFile(io.BytesIO(response.read()))
            assert full_name in archive.namelist()
            assert archive.read(full_name+'.files/'+aid+'.php')==disk.read_bytes()
            assert full_name+'.files/.htaccess' in archive.namelist()
        live_id=db.execute('SELECT id FROM game_attachments WHERE removed_at IS NULL LIMIT 1').fetchone()[0]
        live_file=app/'sumulas'/(live_id+'.php')
        saved_bytes=live_file.read_bytes();live_file.unlink()
        time.sleep(1.05)
        form=get(admin,'backup.php')[1]
        get(admin,'backup.php',dict(csrf=csrf(form),action='restore',backup_name=full_name))
        assert live_file.read_bytes()==saved_bytes
        assert db.execute('SELECT COUNT(*) FROM game_attachments').fetchone()[0]==3
        form=get(admin,'anexos.php?game=1')[1]
        get(admin,'anexos.php?game=1',dict(csrf=csrf(form),action='remove',id=live_id))
        assert get(athlete,'anexos.php?file='+live_id)[0]==404
        time.sleep(1.05)
        form=get(admin,'backup.php')[1]
        get(admin,'backup.php',dict(csrf=csrf(form),action='restore',backup_name=full_name))
        assert get(admin,'anexos.php?file='+live_id)[0]==404 # older backup cannot reactivate removed attachments
        # Attachment filtering intersects existing restrictions before pagination.
        def filtered_ids(who,query):
            return set(map(int,re.findall(r'id="game-(\d+)"',get(who,'admin.php?'+query)[1])))
        assert all(db.execute('SELECT turn_number FROM games WHERE id=?',(i,)).fetchone()[0]==2 for i in filtered_ids(admin,'turn=2'))
        assert filtered_ids(admin,'turn=2') and filtered_ids(admin,'turn=1')
        assert filtered_ids(admin,'turn=2&round=1')==filtered_ids(admin,'turn=2')
        assert filtered_ids(admin,'turn=9')==filtered_ids(admin,'')
        assert 'turn=2' in get(admin,'admin.php?turn=2')[1]
        print('OK: turn filter, incompatible round reset, invalid value and pagination context')
        # Date filter uses played dates and intersects permissions/other filters.
        before_dates=db.execute('SELECT id,score_a,score_b,played_at FROM games').fetchall()
        try:
            db.execute("UPDATE games SET score_a=0,score_b=0,played_at='2026-10-10' WHERE id<=30")
            db.execute("UPDATE games SET score_a=1,score_b=0,played_at='2026-10-09' WHERE id=650")
            db.commit()
            page=get(admin,'admin.php?date=2026-10-10')[1]
            assert len(filtered_ids(admin,'date=2026-10-10'))==24
            assert filtered_ids(admin,'date=2026-10-10&page=2')==set(range(25,31))
            assert 'date=2026-10-10' in page and 'em 10/10/2026' in page
            assert filtered_ids(admin,'date=2026-10-10&attachment=with')=={1}
            assert not filtered_ids(admin,'date=2026-10-10&status=pending')
            assert filtered_ids(admin,'date=2026-10-09')=={650}
            assert not filtered_ids(athlete,'date=2026-10-09&player=3')
            assert filtered_ids(admin,'date=2026-02-30')==filtered_ids(admin,'')
            options=re.search(r'id="game-date".*?</select>',get(athlete,'admin.php')[1]).group(0)
            assert '2026-10-09' not in options
        finally:
            db.executemany('UPDATE games SET score_a=?,score_b=?,played_at=? WHERE id=?',[(a,b,d,i) for i,a,b,d in before_dates]);db.commit()
        print('OK: panel date filter, pagination, status/attachment combinations, impossible date and player scope')
        assert filtered_ids(admin,'attachment=with')=={1,648}
        assert 'sumula-digital.php?document=' in get(athlete,'anexos.php?game=648')[1]
        assert 'Ver súmula assinada' in get(athlete,'admin.php?attachment=with')[1]
        assert filtered_ids(athlete,'attachment=with')=={1,648}
        assert 1 not in filtered_ids(admin,'attachment=without')
        assert filtered_ids(admin,'attachment=with&player=1&opponent=2')=={1}
        assert filtered_ids(admin,'attachment=with&player=2&opponent=1')=={1}
        assert filtered_ids(admin,'attachment=with&player=3')=={648}
        played=db.execute('SELECT score_a IS NOT NULL AND score_b IS NOT NULL FROM games WHERE id=1').fetchone()[0]
        assert filtered_ids(admin,'attachment=with&player=2&status='+('played' if played else 'pending'))=={1}
        assert not filtered_ids(admin,'attachment=with&player=2&status='+('pending' if played else 'played'))
        page=get(admin,'admin.php?attachment=without&page=2')[1]
        assert 'attachment=without' in page and len(filtered_ids(admin,'attachment=without&page=2'))==24
        assert filtered_ids(admin,'attachment=invalid')==filtered_ids(admin,'')
        allowed={r[0] for r in db.execute('SELECT id FROM games WHERE player_a_id=1 OR player_b_id=1')}
        assert filtered_ids(athlete,'attachment=without&player=3').issubset(allowed)
        remaining=db.execute('SELECT id FROM game_attachments WHERE removed_at IS NULL').fetchone()[0]
        db.execute("UPDATE game_attachments SET removed_at='test' WHERE id=?",(remaining,));db.commit()
        assert filtered_ids(admin,'attachment=with')=={648}
        assert 1 in filtered_ids(admin,'attachment=without')
        db.execute('UPDATE game_attachments SET removed_at=NULL WHERE id=?',(remaining,));db.commit()
        print('OK: attachment filters, combined status/players, pagination, invalid values, removed files and athlete scope')
        preview=get(admin,'anexos.php?game=1')[1]
        for asset in ['admin.css','attachments.css','footer.css','credits.css','credits.js']:
            preview=preview.replace('="'+asset,'="../painel_php/public/'+asset)
        (ROOT/'previews/attachments.html').write_text(preview,encoding='utf-8')

        print('OK: disk uploads, validation, owner permissions, admin replacement, unchanged scores, full ZIP and file recovery')
        # Post-match signatures: individual capabilities plus creator approval, no result changes.
        assert get(guest,'confirmacoes.php')[2].endswith('admin.php')
        assert get(athlete,'confirmacoes.php')[0]==403
        db.execute("INSERT INTO games(id,round_number,game_number,turn_number,player_a_id,player_b_id,score_a,score_b,played_at) VALUES (652,50,652,2,1,2,3,1,'2026-09-20')")
        db.commit()
        confirm_page=get(admin,'confirmacoes.php?player=1&opponent=2&date=2026-09-20')[1]
        assert 'name="game" value="652"' in confirm_page
        assert 'name="game" value="652"' not in get(admin,'confirmacoes.php?player=3')[1]
        assert 'name="game" value="652"' in get(admin,'confirmacoes.php?player=2&opponent=1')[1]
        def make_confirmation():
            page=get(admin,'confirmacoes.php')[1]
            code,html,url=get(admin,'confirmacoes.php',{'csrf':csrf(page),'action':'create','game':652,'days':7})
            assert code==200,html
            cid=url.split('id=')[-1]
            links=re.findall(r'id="link-[ab]" value="([^"]+)"',html)
            assert len(links)==2,html
            paths=['assinar-partida.php?'+link.split('?')[-1] for link in links]
            return cid,paths,html
        page=get(admin,'confirmacoes.php')[1]
        get(admin,'confirmacoes.php',{'csrf':'invalid','action':'create','game':652,'days':7})
        assert db.execute('SELECT COUNT(*) FROM match_confirmations').fetchone()[0]==0
        cid,paths,document=make_confirmation()
        assert 652 not in filtered_ids(admin,'attachment=with')
        assert 'hash_a' not in document and 'result_token' not in document
        raw_token=paths[0].split('t=')[1]
        assert raw_token not in str(db.execute('SELECT * FROM match_confirmations').fetchall())
        assert raw_token not in str(db.execute('SELECT * FROM audit_log').fetchall())
        signer_a,signer_b=client(),client()
        _,aform,aurl=get(signer_a,paths[0]); _,bform,burl=get(signer_b,paths[1])
        assert '?id=' in aurl and 't=' not in aurl
        assert get(client(),'assinar-partida.php?id='+cid)[0]==403
        assert 'value="3"' not in aform # scores are read-only text
        signature=json.dumps([[[10+i*40,100+(i%2)*40] for i in range(10)]])
        get(signer_a,'assinar-partida.php?id='+cid,{'csrf':'invalid','action':'sign','consent':1,'signature':signature})
        assert db.execute('SELECT signature_a FROM match_confirmations WHERE id=?',(cid,)).fetchone()[0] is None
        get(signer_a,'assinar-partida.php?id='+cid,{'csrf':csrf(aform),'action':'sign','consent':1,'signature':'[]'})
        assert db.execute('SELECT signature_a FROM match_confirmations WHERE id=?',(cid,)).fetchone()[0] is None
        get(signer_a,'assinar-partida.php?id='+cid,{'csrf':csrf(aform),'action':'sign','consent':1,'signature':signature,'side':'b'})
        assert db.execute('SELECT signature_a,signature_b FROM match_confirmations WHERE id=?',(cid,)).fetchone()==(signature.replace(' ',''),None)
        assert get(signer_a,paths[0])[0]==403
        get(admin,'confirmacoes.php?id='+cid,{'csrf':csrf(document),'action':'approve','id':cid})
        assert db.execute('SELECT status FROM match_confirmations WHERE id=?',(cid,)).fetchone()[0]=='pending'
        get(signer_b,'assinar-partida.php?id='+cid,{'csrf':csrf(bform),'action':'sign','consent':1,'signature':signature})
        other=get(normal_admin,'confirmacoes.php?id='+cid)[1]
        get(normal_admin,'confirmacoes.php?id='+cid,{'csrf':csrf(other),'action':'approve','id':cid})
        assert db.execute('SELECT status FROM match_confirmations WHERE id=?',(cid,)).fetchone()[0]=='pending'
        get(admin,'confirmacoes.php?id='+cid,{'csrf':csrf(document),'action':'approve','id':cid})
        assert db.execute('SELECT status,approved_by FROM match_confirmations WHERE id=?',(cid,)).fetchone()==('final','Administrador principal')
        assert db.execute('SELECT score_a,score_b,played_at FROM games WHERE id=652').fetchone()==(3,1,'2026-09-20')
        final_html=get(admin,'confirmacoes.php?id='+cid)[1]
        assert final_html.count('<svg')==2 and 'Partida realizada sem' in final_html
        print_path='sumula-confirmada.php?id='+cid
        assert get(guest,print_path)[2].endswith('admin.php')
        assert get(athlete,print_path)[0]==200
        assert 652 in filtered_ids(athlete,'attachment=with')
        assert print_path in get(athlete,'anexos.php?game=652')[1]
        db.execute("UPDATE users SET player_id=3 WHERE username='Atleta'");db.commit()
        try:
            assert get(athlete,print_path)[0]==403
            assert get(athlete,'anexos.php?game=652')[0]==403
            assert 652 not in filtered_ids(athlete,'attachment=with')
        finally:
            db.execute("UPDATE users SET player_id=1 WHERE username='Atleta'");db.commit()

        status,printed,_=get(admin,print_path)
        assert status==200 and printed.count('<svg')==2 and 'AVAL DA ORGANIZA' in printed
        assert 'sumula.css?' in printed and 'lago_de_pedra.png' in printed and 'liga_mogiana.png' in printed
        assert 'a identidade de quem assinou' not in printed and 'hash_a' not in printed
        print_preview=printed
        for asset in ['sumula.css','sumula-confirmada.css','confirmations.js']:
            print_preview=print_preview.replace('="'+asset,'="../painel_php/public/'+asset)
        print_preview=print_preview.replace('asset.php?file=lago_de_pedra.png','../site/lago_de_pedra.png').replace('asset.php?file=liga_mogiana.png','../site/liga_mogiana.png')
        (ROOT/'previews/confirmed-sheet.html').write_text(print_preview,encoding='utf-8')

        try: db.execute("UPDATE match_confirmations SET signature_a=NULL WHERE id=?",(cid,));assert False
        except sqlite3.IntegrityError: db.rollback()
        db.execute('UPDATE games SET score_a=4 WHERE id=652');db.commit()
        assert 'Dados alterados' in get(admin,'confirmacoes.php?id='+cid)[1]
        # A correction starts a fresh document; old signatures remain only as history.
        assert 'DOCUMENTO HIST' in get(admin,print_path)[1]
        cid2,paths2,doc2=make_confirmation()
        assert get(admin,'sumula-confirmada.php?id='+cid2)[0]==404
        c=client();form=get(c,paths2[0])[1]
        get(c,'assinar-partida.php?id='+cid2,{'csrf':csrf(form),'action':'disagree','divergence':'O placar precisa ser conferido'})
        assert db.execute('SELECT status FROM match_confirmations WHERE id=?',(cid2,)).fetchone()[0]=='divergent'
        assert get(client(),paths2[1])[0]==403
        assert 'O placar precisa ser conferido' in get(admin,'confirmacoes.php?id='+cid2)[1]
        cid3,paths3,doc3=make_confirmation()
        c=client();form=get(c,paths3[0])[1]
        db.execute("UPDATE games SET played_at='2026-09-21' WHERE id=652");db.commit()
        assert get(c,'assinar-partida.php?id='+cid3,{'csrf':csrf(form),'action':'sign','consent':1,'signature':signature})[0]==403
        assert db.execute('SELECT signature_a FROM match_confirmations WHERE id=?',(cid3,)).fetchone()[0] is None
        cid4,paths4,doc4=make_confirmation()
        get(admin,'confirmacoes.php?id='+cid4,{'csrf':csrf(doc4),'action':'cancel','id':cid4})
        assert get(client(),paths4[0])[0]==403
        cid5,paths5,doc5=make_confirmation()
        db.execute('UPDATE match_confirmations SET expires_at=0 WHERE id=?',(cid5,));db.commit()
        assert get(client(),paths5[1])[0]==403
        # Preview uses fictitious names and no usable links.
        preview=final_html.replace('href="admin.css"','href="../painel_php/public/admin.css"').replace('href="digital.css"','href="../painel_php/public/digital.css"').replace('href="confirmations.css?', 'href="../painel_php/public/confirmations.css?').replace('src="confirmations.js?', 'src="../painel_php/public/confirmations.js?')
        (ROOT/'previews/confirmation-final.html').write_text(preview,encoding='utf-8')
        form_preview=aform
        for asset in ['admin.css','digital.css','confirmations.css','credits.css','confirmations.js','credits.js']:
            form_preview=form_preview.replace('="'+asset, '="../painel_php/public/'+asset)
        (ROOT/'previews/confirmation-form.html').write_text(form_preview,encoding='utf-8')
        db.execute('DELETE FROM games WHERE id=652');db.commit()
        print('OK: filtros de partidas ocorridas, links individuais sem conta, CSRF, duas assinaturas, aval exclusivo do criador, divergencia, expiracao, cancelamento, dados alterados e documento imutavel; placar preservado')
        def ids_on_page(html): return [int(i) for i in re.findall(r'<article class="admin-card" id="game-(\d+)"',html)]
        for who in (admin,normal_admin):
            assert ids_on_page(get(who,'admin.php?player=1&opponent=3')[1])==[648,649]
            assert ids_on_page(get(who,'admin.php?player=3&opponent=1')[1])==[648,649]
            assert ids_on_page(get(who,'admin.php?opponent=3')[1])==[650,648,649]
            assert ids_on_page(get(who,'admin.php?player=1&opponent=3&round=27&status=pending')[1])==[649]
            assert ids_on_page(get(who,'admin.php?player=1&opponent=3&status=played')[1])==[648]
            assert ids_on_page(get(who,'admin.php?player=1&opponent=1')[1])==[]
            assert ids_on_page(get(who,'admin.php?player=9999&opponent=3')[1])==[]
        assert ids_on_page(get(athlete,'admin.php?player=2&opponent=3')[1])==[648,649]
        assert ids_on_page(get(athlete,'admin.php?player=2&opponent=1')[1])==[]
        paginated=get(admin,'admin.php?player=1&opponent=2&status=pending')[1]
        assert 'page=2&amp;status=pending&amp;player=1&amp;opponent=2' in paginated
        panel_preview=get(admin,'admin.php?player=1&opponent=3')[1]
        for name in ['admin.css','game-filters.js','credits.css','credits.js']:
            panel_preview=panel_preview.replace('="'+name,'="../painel_php/public/'+name)
        (ROOT/'previews/filter-panel.html').write_text(panel_preview,encoding='utf-8')
        print('OK: filtro por confronto nas duas ordens, rodada/situacao, paginacao e restricao do botonista mesmo com URL manipulada')
        with guest.open(base+'exportar.php?q=nonexistent&status=pending') as response:
            assert response.headers['Content-Type']=='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            assert '.xlsx' in response.headers['Content-Disposition']
            workbook=response.read()
        with zipfile.ZipFile(io.BytesIO(workbook)) as archive:
            assert archive.testzip() is None
            ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
            sheets=ET.fromstring(archive.read('xl/workbook.xml')).findall('s:sheets/s:sheet',ns)
            assert [s.attrib['name'] for s in sheets]==['Classificação','Jogos e resultados']
            for name,count in [('sheet1.xml',30),('sheet2.xml',654)]:
                xml=ET.fromstring(archive.read('xl/worksheets/'+name))
                assert len(xml.findall('s:sheetData/s:row',ns))==count
                assert xml.find('s:autoFilter',ns) is not None
                assert xml.find('s:sheetViews/s:sheetView/s:pane',ns).attrib['ySplit']=='4'
            assert not any('externalLink' in name for name in archive.namelist())
            assert not any(b'@example.invalid' in archive.read(name) for name in archive.namelist())
        (ROOT/'previews/export-full.xlsx').write_bytes(workbook)
        payload=get(guest,'data.php')[1]
        (ROOT/'previews/export-full.json').write_text(payload.removeprefix('window.COPA_DATA = ').removesuffix(';'),encoding='utf-8')
        assert 'href="baixar.php"' in get(guest,'index.php')[1]
        print('OK: Excel publico com 26 classificados e 650 jogos, duas abas, filtros e sem dados privados')

        for selection, counts in [('all',[26,650]),('ranking',[26]),('games',[650])]:
            with guest.open(base+'exportar.php?format=xlsx&content='+selection) as response:
                with zipfile.ZipFile(io.BytesIO(response.read())) as archive:
                    sheet_names=[n for n in archive.namelist() if n.startswith('xl/worksheets/')]
                    assert [len(ET.fromstring(archive.read(n)).findall('s:sheetData/s:row',ns))-4 for n in sheet_names]==counts
            report=json.loads(get(guest,'exportar.php?format=pdf&content='+selection)[1])
            assert [len(s['rows']) for s in report['sections']]==counts
            assert all(logo.startswith('data:image/png;base64,') for logo in report['logos'])
            assert '@example.invalid' not in json.dumps(report)
            with guest.open(base+'exportar.php?format=docx&content='+selection) as response:
                assert response.headers['Content-Type']=='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
                document=response.read()
            with zipfile.ZipFile(io.BytesIO(document)) as archive:
                assert archive.testzip() is None
                for name in archive.namelist():
                    if name.endswith(('.xml','.rels')): ET.fromstring(archive.read(name))
                wn={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
                xml=ET.fromstring(archive.read('word/document.xml'))
                tables=xml.findall('w:body/w:tbl',wn)
                assert [len(t.findall('w:tr',wn))-1 for t in tables]==counts
                for table,section in zip(tables,report['sections']):
                    assert table.find('w:tr/w:trPr/w:tblHeader',wn) is not None
                    rows=[[ ''.join(c.itertext()) for c in row.findall('w:tc',wn)] for row in table.findall('w:tr',wn)]
                    assert rows==[section['headers']]+section['rows']
                assert xml.find('w:body/w:sectPr/w:pgSz',wn).attrib['{'+wn['w']+'}orient']=='landscape'
                assert archive.read('word/media/logo1.png')==(ROOT/'site/lago_de_pedra_256.png').read_bytes()
                assert archive.read('word/media/logo2.png')==(ROOT/'site/liga_mogiana_256.png').read_bytes()
                assert b'NUMPAGES' in archive.read('word/footer1.xml')
                assert not any(b'@example.invalid' in archive.read(n) for n in archive.namelist())
            (ROOT/f'previews/export-{selection}.docx').write_bytes(document)
            (ROOT/f'previews/report-{selection}.json').write_text(json.dumps(report,ensure_ascii=False),encoding='utf-8')
        for query in ['format=html','content=private','format[]=pdf','content[]=all']:
            assert get(guest,'exportar.php?'+query)[0]==400
        assert 'export-form' in get(guest,'baixar.php')[1]
        assert 'export-dialog' in get(guest,'index.php')[1]
        # Static, fictitious page for browser tests (no real DB or configuration).
        preview=get(guest,'index.php')[1]
        preview=re.sub(r'asset.php\?file=([^&"]+)(?:&v=\d+)?',r'../site/\1',preview)
        preview=preview.replace('src="data.php"','src="export-data.js"')
        for name in ['export.js','export.css','credits.js','credits.css']:
            preview=preview.replace('="'+name,'="../painel_php/public/'+name)
        (ROOT/'previews/export-page.html').write_text(preview,encoding='utf-8')
        (ROOT/'previews/export-data.js').write_text(payload,encoding='utf-8')
        print('OK: Word/PDF publicos, selecao de conteudo nos tres formatos, logos, cabecalhos e campos publicos')

        # Reserved complaints: real routes, isolated database, SMTP stub only.
        reporter=client(); stranger=client(); defender=client()
        status,report_form,_=get(reporter,'denuncia.php')
        assert status==200 and 'name="telefone"' in report_form
        form_data={'csrf':csrf(report_form),'nome':'Pessoa Fictícia','email':'relator@example.invalid','telefone':'(11) 99999-1111','envolvidos':'Jogador fictício, partida de teste','relato':'Relato fictício suficientemente detalhado para verificar o canal reservado. <script>alert(1)</script>','consentimento':'1','website':''}
        assert 'telefone com DDD' in get(reporter,'denuncia.php',dict(form_data,telefone='123'))[1]
        assert db.execute('SELECT COUNT(*) FROM complaints').fetchone()[0]==0
        assert get(athlete,'denuncias.php')[0]==403
        def multipart_report(filename,content):
            from urllib.request import Request
            boundary='copa-fixture-boundary'
            parts=[]
            for key,value in form_data.items(): parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n').encode())
            parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="anexos[]"; filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n').encode()+content+b'\r\n')
            parts.append(f'--{boundary}--\r\n'.encode())
            with reporter.open(Request(base+'denuncia.php',b''.join(parts),{'Content-Type':'multipart/form-data; boundary='+boundary}),timeout=10) as response:return response.read().decode()
        assert 'Use apenas PDF' in multipart_report('unsafe.php',b'<?php echo "fixture";')
        assert db.execute('SELECT COUNT(*) FROM complaints').fetchone()[0]==0
        multipart_report('evidencia.png',(ROOT/'site/lago_de_pedra_256.png').read_bytes())
        assert db.execute('SELECT COUNT(*) FROM complaint_files').fetchone()[0]==1
        case=db.execute('SELECT * FROM complaints').fetchone()
        columns=[r[1] for r in db.execute('PRAGMA table_info(complaints)')]; case=dict(zip(columns,case)); cid=case['id']
        assert case['status']=='unconfirmed'
        assert db.execute('SELECT COUNT(*) FROM complaint_mail').fetchone()[0]==1
        assert 'Relato fictício' not in get(admin,'denuncias.php?case='+cid)[1]
        mail=db.execute('SELECT body FROM complaint_mail WHERE complaint_id=?',(cid,)).fetchone()[0]
        token=re.search(r'token=([a-f0-9]{64})',mail)[1]
        status,confirm_form,_=get(reporter,'denuncia.php?mode=confirm&token='+token)
        assert db.execute('SELECT status FROM complaints WHERE id=?',(cid,)).fetchone()[0]=='unconfirmed'
        get(reporter,'denuncia.php?confirm=1',{'csrf':'wrong','action':'confirm'})
        assert db.execute('SELECT status FROM complaints WHERE id=?',(cid,)).fetchone()[0]=='unconfirmed'
        status,own_case,_=get(reporter,'denuncia.php?confirm=1',{'csrf':csrf(confirm_form),'action':'confirm'})
        assert 'Protocolo' in own_case and '&lt;script&gt;' in own_case and '<script>alert(1)</script>' not in own_case
        assert db.execute('SELECT status FROM complaints WHERE id=?',(cid,)).fetchone()[0]=='analysis'
        assert get(stranger,'denuncia.php?case='+cid)[0]==403
        assert get(stranger,'denuncia.php?mode=author&token='+'0'*64)[0]==403
        assert get(athlete,'denuncias.php?case='+cid)[0]==403
        author_mail=db.execute("SELECT body FROM complaint_mail WHERE complaint_id=? AND subject LIKE 'Protocolo%'",(cid,)).fetchone()[0]
        author_token=re.search(r'token=([a-f0-9]{64})',author_mail)[1]
        assert 'Protocolo' in get(client(),'denuncia.php?mode=author&token='+author_token)[1]
        assert db.execute("SELECT COUNT(*) FROM complaint_mail WHERE recipient='organizer@example.invalid'").fetchone()[0]==1
        def case_action(action,**extra):
            html=get(admin,'denuncias.php?case='+cid)[1]
            revision=re.search(r'name="revision" value="(\d+)"',html)[1]
            return get(admin,'denuncias.php?case='+cid,dict(csrf=csrf(html),revision=revision,action=action,**extra))
        assert 'aguarde a defesa' in case_action('close',justificativa='Justificativa fictícia suficiente para testar.')[1]
        case_action('invite',email_defesa='defesa@example.invalid',resumo_defesa='Explique os equipamentos utilizados na partida fictícia citada no relato.',prazo=date.today().isoformat())
        mail=db.execute("SELECT body FROM complaint_mail WHERE recipient='defesa@example.invalid' ORDER BY rowid DESC").fetchone()[0]
        defense_token=re.search(r'token=([a-f0-9]{64})',mail)[1]
        status,defense_form,_=get(defender,'denuncia.php?mode=defense&token='+defense_token)
        assert 'relator@example.invalid' not in defense_form and '99999-1111' not in defense_form and 'Relato fictício' not in defense_form
        assert 'Explique os equipamentos' in defense_form
        assert 'Solicitação inválida' in get(admin,'denuncias.php?case='+cid,{'csrf':'invalid','revision':'1','action':'archive'})[1]
        assert 'Informe uma data válida' in case_action('invite',email_defesa='defesa@example.invalid',resumo_defesa='Um resumo fictício suficientemente longo para convidar novamente.',prazo='2026-02-30')[1]
        for label,html in [('form',report_form),('defense',defense_form),('admin',get(admin,'denuncias.php?case='+cid)[1])]:
            for asset in ['admin.css','complaints.css','credits.css','credits.js']:
                html=html.replace('="'+asset,'="../painel_php/public/'+asset)
            (ROOT/f'previews/complaint-{label}.html').write_text(html,encoding='utf-8')
        original_scores=db.execute('SELECT id,score_a,score_b FROM games').fetchall()
        get(defender,'denuncia.php?case='+cid,{'csrf':csrf(defense_form),'mensagem':'Minha defesa fictícia explica o ocorrido e os equipamentos utilizados.'})
        assert db.execute('SELECT status FROM complaints WHERE id=?',(cid,)).fetchone()[0]=='answered'
        assert 'Minha defesa fictícia' not in get(reporter,'denuncia.php?case='+cid)[1]
        assert 'Minha defesa fictícia' in get(admin,'denuncias.php?case='+cid)[1]
        # Private attachments are delivered only to the owner/admin until explicitly shared.
        fid='e'*32
        db.execute('INSERT INTO complaint_files VALUES (?,?,?,?,?,?)',(fid,cid,'author','evidencia.pdf','application/pdf',b'%PDF-1.4 fixture'))
        db.commit()
        assert get(defender,'denuncia.php?case='+cid+'&file='+fid)[0]==404
        assert get(stranger,'denuncia.php?case='+cid+'&file='+fid)[0]==403
        case_action('share',file=fid)
        with defender.open(base+'denuncia.php?case='+cid+'&file='+fid) as response:
            assert response.headers['Content-Disposition'].startswith('attachment;') and response.read()==b'%PDF-1.4 fixture'
        # SMTP failure keeps the decision and can be retried without resending accepted notices.
        (app/'mailer.php').write_text("<?php function smtpSend(...$args): void { throw new RuntimeException('fixture SMTP failure'); }",encoding='utf-8')
        case_action('close',justificativa='Após conferir a defesa, a organização registra esta conclusão fictícia.')
        assert db.execute('SELECT status FROM complaints WHERE id=?',(cid,)).fetchone()[0]=='closed'
        assert db.execute("SELECT COUNT(*) FROM complaint_mail WHERE status='failed'").fetchone()[0]==2
        sent_attempts=db.execute("SELECT id,attempts FROM complaint_mail WHERE status='sent'").fetchall()
        (app/'mailer.php').write_text("<?php function smtpSend(...$args): void {}",encoding='utf-8')
        case_action('retry')
        assert db.execute("SELECT COUNT(*) FROM complaint_mail WHERE status='failed'").fetchone()[0]==0
        assert all(db.execute('SELECT attempts FROM complaint_mail WHERE id=?',(i,)).fetchone()[0]==n for i,n in sent_attempts)
        assert db.execute('SELECT id,score_a,score_b FROM games').fetchall()==original_scores
        assert 'não recebe novas mensagens' in get(reporter,'denuncia.php?case='+cid,{'csrf':csrf(own_case),'mensagem':'Nova mensagem fictícia depois do encerramento.'})[1]
        case_action('renew')
        assert get(reporter,'denuncia.php?case='+cid)[0]==403
        assert get(client(),'denuncia.php?mode=author&token='+author_token)[0]==403
        db.execute('UPDATE complaints SET defense_until=? WHERE id=?',(int(time.time())-1,cid));db.commit()
        assert get(defender,'denuncia.php?case='+cid)[0]==403
        assert get(client(),'denuncia.php?mode=defense&token='+defense_token)[0]==403
        assert token not in str(db.execute('SELECT * FROM audit_log').fetchall())
        for n in range(2): get(reporter,'denuncia.php',dict(form_data,email=f'other{n}@example.invalid'))
        assert 'Limite de três' in get(reporter,'denuncia.php',dict(form_data,email='fourth@example.invalid'))[1]
        # Old backup restore keeps current complaints and their original evidence.
        status,backup_form,_=get(admin,'backup.php')
        existing_backup=db.execute('SELECT COUNT(*) FROM complaints').fetchone()[0]
        get(admin,'backup.php',{'csrf':csrf(backup_form),'action':'restore','backup_name':backup_name})
        assert db.execute('SELECT COUNT(*) FROM complaints').fetchone()[0]==existing_backup
        assert db.execute("SELECT COUNT(*) FROM match_confirmations WHERE status='final'").fetchone()[0]==1
        assert db.execute("SELECT COUNT(*) FROM match_confirmations WHERE status='pending'").fetchone()[0]==0
        assert db.execute('SELECT bytes FROM complaint_files WHERE id=?',(fid,)).fetchone()[0]==b'%PDF-1.4 fixture'
        # Restore an absent case, including its messages, attachments and notices.
        case_backup='copa-lago-de-pedra-20990101-010101.sqlite'
        db.execute('VACUUM INTO ?', (str(app/'backups'/case_backup),))
        for table in ['complaint_events','complaint_files','complaint_mail']: db.execute('DELETE FROM '+table+' WHERE complaint_id=?',(cid,))
        db.execute('DELETE FROM complaints WHERE id=?',(cid,));db.commit()
        # Safety backup names have one-second precision; these two restores are intentionally sequential.
        time.sleep(1.05)
        backup_form=get(admin,'backup.php')[1]
        _,restored_case_html,_=get(admin,'backup.php',{'csrf':csrf(backup_form),'action':'restore','backup_name':case_backup})
        assert db.execute('SELECT status FROM complaints WHERE id=?',(cid,)).fetchone(),restored_case_html[-5000:]
        assert db.execute('SELECT status FROM complaints WHERE id=?',(cid,)).fetchone()[0]=='closed'
        assert db.execute('SELECT bytes FROM complaint_files WHERE id=?',(fid,)).fetchone()[0]==b'%PDF-1.4 fixture'
        assert db.execute('SELECT COUNT(*) FROM complaint_mail WHERE complaint_id=?',(cid,)).fetchone()[0]>0
        print('OK: canal reservado, confirmacao POST, privacidade, defesa, prazo, anexos, SMTP/reenvio, revogacao, limites e backup; nenhum placar alterado')
        # Withdrawal UI and private reports use only this isolated database.
        assert 'Abandonos' in get(admin,'desistencias.php')[1]
        assert get(athlete,'desistencias.php')[0]==403
        form=get(admin,'desistencias.php')[1]
        assert get(admin,'desistencias.php',{'csrf':'bad','action':'preview','players[]':'2','reason':'Fictional decision'})[0]==400
        _,preview,_=get(admin,'desistencias.php',{'csrf':csrf(form),'action':'preview','players[]':'2','reason':'Fictional decision'})
        assert 'Confirmar decis' in preview and 'name="nonce"' in preview
        assert db.execute('SELECT COUNT(*) FROM withdrawn_players').fetchone()[0]==0
        nonce=re.search(r'name="nonce" value="([^"]+)"',preview).group(1)
        old=get(guest,'data.php?format=json')[1]
        _,report,url=get(admin,'desistencias.php',{'csrf':csrf(form),'action':'confirm','nonce':nonce})
        opid=url.split('id=')[-1]
        assert re.fullmatch('[a-f0-9]{32}',opid),report[-3000:]
        assert db.execute('SELECT player_id FROM withdrawn_players').fetchone()[0]==2
        assert 'backup' in report.lower()
        payload=json.loads(get(admin,'desistencias.php?id='+opid+'&format=pdf')[1])
        assert len(payload['logos'])==2 and payload['sections'][0]['headers'][0]=='Botonista'
        assert get(athlete,'desistencias.php?id='+opid+'&format=pdf')[0]==403
        assert get(athlete,'desistencias.php?id='+opid+'&format=backup')[0]==403
        backup=json.loads(get(admin,'desistencias.php?id='+opid+'&format=backup')[1])
        assert backup['snapshot_sha256']==hashlib.sha256(backup['operation']['snapshot'].encode()).hexdigest()
        assert json.loads(backup['operation']['snapshot'])['before']['games']==[]
        fresh=json.loads(get(guest,'data.php?format=json')[1])
        assert fresh['revision']!=json.loads(old)['revision'] and len(fresh['data']['games'])==0
        assert 'excludedGames' not in fresh['data'] and 'withdrawnPlayers' not in fresh['data']
        public_script=get(guest,'data.php')[1]
        assert 'excludedGames' not in public_script and 'withdrawnPlayers' not in public_script
        public_report=get(guest,'exportar.php?format=pdf')[1]
        assert 'abandono' not in public_report.lower()
        assert 'class="game-form"' not in get(admin,'admin.php?status=excluded')[1]
        assert 'class="game-form"' not in get(admin,'admin.php?status=pending')[1]
        _,again,_=get(admin,'desistencias.php',{'csrf':csrf(form),'action':'confirm','nonce':nonce})
        assert db.execute('SELECT COUNT(*) FROM withdrawal_operations').fetchone()[0]==1
        (ROOT/'previews/withdrawal-report.json').write_text(json.dumps(payload),encoding='utf-8')
        (ROOT/'previews/withdrawal-preview.html').write_text(report.replace('href="admin.css"','href="../painel_php/public/admin.css"').replace('href="withdrawals.css"','href="../painel_php/public/withdrawals.css"'),encoding='utf-8')
        _,restore,_=get(admin,'desistencias.php',{'csrf':csrf(form),'action':'preview','restore':opid,'reason':'Fictional restoration'})
        nonce=re.search(r'name="nonce" value="([^"]+)"',restore).group(1)
        get(admin,'desistencias.php',{'csrf':csrf(form),'action':'confirm','nonce':nonce})
        assert db.execute('SELECT COUNT(*) FROM withdrawn_players').fetchone()[0]==0
        assert json.loads(get(admin,'desistencias.php?id='+opid+'&format=pdf')[1])==payload
        assert len(json.loads(get(guest,'data.php?format=json')[1])['data']['games'])==650
        print('OK: withdrawal preview/confirm, admin-only, CSRF, replay prevention, private PDF/backup, original snapshot, public cache revision, excluded games and restoration with immutable report')
        # Commitment letters: private administration, personal grants, immutable consent.
        assert get(athlete,'compromissos.php')[0]==403
        assert get(guest,'compromissos.php')[2].endswith('admin.php')
        assert get(guest,'assinar-compromisso.php?t=bad')[0]==403
        before_games=db.execute('SELECT * FROM games ORDER BY id').fetchall()
        form=get(admin,'compromissos.php')[1]
        get(admin,'compromissos.php',{'csrf':'bad','action':'create','body':'Carta ficticia','deadline':'2099-01-01T23:59','reviewed':'1'})
        assert db.execute('SELECT COUNT(*) FROM commitment_campaigns').fetchone()[0]==0
        get(admin,'compromissos.php',{'csrf':csrf(form),'action':'create','body':'Carta ficticia','deadline':'2026-02-30T23:59','reviewed':'1'})
        assert db.execute('SELECT COUNT(*) FROM commitment_campaigns').fetchone()[0]==0
        body='Confirmo meu compromisso de disputar o segundo turno.\n\nCaso surja uma dificuldade, comunicarei a organizacao. <Teste>'
        _,form,_=get(admin,'compromissos.php',{'csrf':csrf(form),'action':'create','body':body,'deadline':'2099-01-01T23:59','reviewed':'1'})
        campaign=db.execute('SELECT id FROM commitment_campaigns').fetchone()[0]
        signers=db.execute('SELECT id FROM commitment_signers ORDER BY player_id').fetchall()
        assert len(signers)==26 and '&lt;Teste&gt;' in form
        sid=signers[0][0]
        def letter_link(sid,full_name='Carlos Augusto Exemplo'):
            form=get(admin,'compromissos.php')[1]
            page=get(admin,'compromissos.php',{'csrf':csrf(form),'action':'issue','id':sid,'full_name':full_name})[1]
            return re.search(r'assinar-compromisso.php\?t=([a-f0-9]{64})',page).group(1)
        # Suggestions use linked account names, never an unrelated account or nickname.
        db.execute("INSERT INTO users(name,username,email,player_id,created_at,role) VALUES ('Nome Completo Ficticio','commitment-name','name@example.invalid',11,'2026-01-01','player')")
        db.commit()
        def name_field(html,signer_id):
            card=next(c for c in html.split('<article') if 'value="'+signer_id+'"' in c)
            return re.search(r'name="full_name"[^>]*value="([^"]*)"',card).group(1)
        form=get(admin,'compromissos.php')[1]
        assert name_field(form,signers[10][0])=='Nome Completo Ficticio'
        assert name_field(form,signers[11][0])==''
        db.execute("INSERT INTO users(name,username,email,player_id,created_at,role) VALUES ('Outro Nome Ficticio','commitment-other','other-name@example.invalid',11,'2026-01-01','player')")
        db.commit()
        assert name_field(get(admin,'compromissos.php')[1],signers[10][0])==''
        # SMTP spy is local only; inactive/non-admin/invalid contacts must not receive.
        for username,email,role,active in [('mail-admin','mail-admin@example.invalid','admin',1),('mail-duplicate','ORGANIZER@example.invalid','admin',1),('mail-inactive','inactive@example.invalid','admin',0),('mail-player','player@example.invalid','player',1),('mail-invalid','invalid-email','admin',1)]:
            db.execute("INSERT INTO users(name,username,email,role,is_active,created_at) VALUES (?,?,?,?,?,'2026-01-01')",('Mail Fixture',username,email,role,active))
        db.commit()
        mail_spy="""<?php function smtpSend($to,$subject,$body): void {
            file_put_contents(__DIR__.'/commitment-mail.jsonl',json_encode([$to,$subject,$body,db()->inTransaction()])."\\n",FILE_APPEND);
            if(file_exists(__DIR__.'/fail-commitment-mail') && $to==='organizer@example.invalid') throw new RuntimeException('fixture SMTP failure');
        }"""
        (app/'mailer.php').write_text(mail_spy,encoding='utf-8')
        def commitment_mails():
            log=app/'commitment-mail.jsonl'
            return [json.loads(line) for line in log.read_text(encoding='utf-8').splitlines()] if log.exists() else []
        expected_recipients={e.strip().lower() for (e,) in db.execute("SELECT email FROM users WHERE role='admin' AND is_active=1") if '@' in e}|{'organizer@example.invalid'}
        accounts_before=db.execute('SELECT * FROM users ORDER BY id').fetchall()
        players_before=db.execute('SELECT * FROM players ORDER BY id').fetchall()
        for invalid in ['', '  ', 'X', 'X'*101, 'Nome\nInvalido']:
            get(admin,'compromissos.php',{'csrf':csrf(form),'action':'issue','id':sid,'full_name':invalid})
            assert db.execute('SELECT full_name,token_hash FROM commitment_signers WHERE id=?',(sid,)).fetchone()==(None,None)
        assert get(athlete,'compromissos.php',{'csrf':csrf(form),'action':'issue','id':sid,'full_name':'Nome Invasor'})[0]==403
        get(admin,'compromissos.php',{'csrf':'bad','action':'issue','id':sid,'full_name':'Nome Invasor'})
        assert db.execute('SELECT full_name FROM commitment_signers WHERE id=?',(sid,)).fetchone()[0] is None
        old=letter_link(sid); signer=client()
        assert get(signer,'assinar-compromisso.php?t='+old)[0]==200
        token=letter_link(sid,'  Carlos   Augusto Corrigido  ')
        assert get(signer,'assinar-compromisso.php?id='+sid)[0]==403
        assert get(client(),'assinar-compromisso.php?t='+old)[0]==403
        signer=client();status,page,url=get(signer,'assinar-compromisso.php?t='+token)
        assert status==200 and '?t=' not in url and '&lt;Teste&gt;' in page
        assert 'Carlos Augusto Corrigido' in page
        assert db.execute('SELECT full_name FROM commitment_signers WHERE id=?',(sid,)).fetchone()[0]=='Carlos Augusto Corrigido'
        previous=db.execute('SELECT full_name,token_hash FROM commitment_signers WHERE id=?',(sid,)).fetchone()
        db.execute("CREATE TRIGGER fail_name BEFORE INSERT ON audit_log WHEN NEW.action='Link de compromisso emitido' BEGIN SELECT RAISE(ABORT,'test'); END");db.commit()
        get(admin,'compromissos.php',{'csrf':csrf(form),'action':'issue','id':sid,'full_name':'Nome Nao Salvo'})
        assert db.execute('SELECT full_name,token_hash FROM commitment_signers WHERE id=?',(sid,)).fetchone()==previous
        db.execute('DROP TRIGGER fail_name');db.commit()
        assert get(signer,'assinar-compromisso.php?id='+sid)[0]==200

        signcsrf=csrf(page)
        signature=json.dumps([[[10+i*30,20+i*10] for i in range(10)]])
        for values in [{'csrf':'bad','response':'yes'},{'csrf':signcsrf},{'csrf':signcsrf,'response':'invalid'}]:
            get(signer,'assinar-compromisso.php?id='+sid,values)
            assert db.execute('SELECT signed_at FROM commitment_signers WHERE id=?',(sid,)).fetchone()[0] is None
        assert commitment_mails()==[]
        status,page,_=get(signer,'assinar-compromisso.php?id='+sid,{'csrf':signcsrf,'response':'yes'})
        assert status==200 and 'registrada' in page
        yes_mails=commitment_mails()
        assert {m[0] for m in yes_mails}==expected_recipients and len(yes_mails)==len(expected_recipients)
        assert all('Carlos Augusto Corrigido' in m[2] and 'Sim, comprometo-me.' in m[2] and 'compromissos.php?id='+campaign in m[2] and 'America/Sao_Paulo' in m[2] and 'Carta vers' in m[2] and not m[3] and token not in m[2] for m in yes_mails)
        yes_event=db.execute("SELECT event_id FROM audit_log WHERE action='Compromisso respondido' ORDER BY rowid DESC LIMIT 1").fetchone()[0]
        assert db.execute("SELECT COUNT(*) FROM email_notifications WHERE event_id=? AND status='sent'",(yes_event,)).fetchone()[0]==len(expected_recipients)
        get(signer,'assinar-compromisso.php?id='+sid,{'csrf':signcsrf,'response':'yes'})
        assert commitment_mails()==yes_mails

        assert get(client(),'assinar-compromisso.php?t='+token)[0]==403
        assert get(athlete,'carta-compromisso.php?id='+sid)[0]==403
        assert get(guest,'carta-compromisso.php?id='+sid)[2].endswith('admin.php')
        document=get(admin,'carta-compromisso.php?id='+sid)[1]
        assert 'Sim, comprometo-me.' in document and '&lt;Teste&gt;' in document and '<svg' not in document
        assert db.execute('SELECT response,signature FROM commitment_signers WHERE id=?',(sid,)).fetchone()==('yes',None)
        assert 'Carlos Augusto Corrigido' in document
        get(admin,'compromissos.php',{'csrf':csrf(form),'action':'issue','id':sid,'full_name':'Nome Posterior'})
        assert get(admin,'carta-compromisso.php?id='+sid)[1]==document
        assert db.execute('SELECT * FROM users ORDER BY id').fetchall()==accounts_before
        assert db.execute('SELECT * FROM players ORDER BY id').fetchall()==players_before
        assert 'Carlos Augusto Corrigido' in str(db.execute("SELECT * FROM audit_log WHERE action='Link de compromisso emitido'").fetchall())

        def commitment_preview(html):
            html=html.replace('href="commitment-report.css','href="../painel_php/public/commitment-report.css').replace('src="commitment-report.js"','src="../painel_php/public/commitment-report.js"').replace('href="admin.css"','href="../painel_php/public/admin.css"').replace('href="digital.css"','href="../painel_php/public/digital.css"').replace('href="commitments.css','href="../painel_php/public/commitments.css').replace('src="confirmations.js"','src="../painel_php/public/confirmations.js"')
            return re.sub(r'src="asset.php\?file=([^"&]+)"',r'src="../site/\1"',html)
        (ROOT/'previews/commitment-document.html').write_text(commitment_preview(document),encoding='utf-8')
        (ROOT/'previews/commitment-admin.html').write_text(commitment_preview(get(admin,'compromissos.php')[1]),encoding='utf-8')
        t2=letter_link(signers[1][0]);pending=client();pending_page=get(pending,'assinar-compromisso.php?t='+t2)[1]
        (ROOT/'previews/commitment-sign.html').write_text(commitment_preview(pending_page),encoding='utf-8')
        try:
            db.execute("UPDATE commitment_campaigns SET body='changed' WHERE id=?",(campaign,));raise AssertionError('mutable letter')
        except sqlite3.IntegrityError: db.rollback()
        try:
            db.execute("UPDATE commitment_signers SET signature='[]' WHERE id=?",(sid,));raise AssertionError('mutable signature')
        except sqlite3.IntegrityError: db.rollback()
        # Audit failure must roll back a valid signature.
        db.execute("CREATE TRIGGER fail_commitment BEFORE INSERT ON audit_log WHEN NEW.action='Compromisso respondido' BEGIN SELECT RAISE(ABORT,'test'); END");db.commit()
        get(pending,'assinar-compromisso.php?id='+signers[1][0],{'csrf':csrf(pending_page),'response':'no'})
        assert db.execute('SELECT signed_at FROM commitment_signers WHERE id=?',signers[1]).fetchone()[0] is None
        db.execute('DROP TRIGGER fail_commitment');db.commit()
        assert commitment_mails()==yes_mails
        (app/'fail-commitment-mail').write_text('fail',encoding='utf-8')
        get(pending,'assinar-compromisso.php?id='+signers[1][0],{'csrf':csrf(pending_page),'response':'no'})
        assert db.execute('SELECT response FROM commitment_signers WHERE id=?',signers[1]).fetchone()[0]=='no'
        no_event=db.execute("SELECT event_id FROM audit_log WHERE action='Compromisso respondido' ORDER BY rowid DESC LIMIT 1").fetchone()[0]
        notices=db.execute('SELECT recipient,status FROM email_notifications WHERE event_id=?',(no_event,)).fetchall()
        assert dict(notices)['organizer@example.invalid']=='failed'
        assert all(status=='sent' for recipient,status in notices if recipient!='organizer@example.invalid')
        attempts=commitment_mails()
        assert len(attempts)==2*len(expected_recipients)
        assert all('poderei continuar' in m[2] and not m[3] and t2 not in m[2] for m in attempts[len(yes_mails):])
        audit_page=get(admin,'auditoria.php')[1]
        assert 'Compromisso' in audit_page and 'organizer@example.invalid' in audit_page
        get(admin,'auditoria.php',{'csrf':'bad','notification':no_event})
        assert get(athlete,'auditoria.php',{'csrf':csrf(audit_page),'notification':no_event})[0]==403
        assert commitment_mails()==attempts
        (app/'fail-commitment-mail').unlink()
        get(admin,'auditoria.php',{'csrf':csrf(audit_page),'notification':no_event})
        assert len(commitment_mails())==len(attempts)+1 and commitment_mails()[-1][0]=='organizer@example.invalid'
        assert db.execute("SELECT COUNT(*) FROM email_notifications WHERE event_id=? AND status='sent'",(no_event,)).fetchone()[0]==len(expected_recipients)
        get(admin,'auditoria.php',{'csrf':csrf(audit_page),'notification':no_event})
        assert len(commitment_mails())==len(attempts)+1

        assert 'continuar' in get(admin,'carta-compromisso.php?id='+signers[1][0])[1]
        assert db.execute('SELECT COUNT(*) FROM withdrawn_players').fetchone()[0]==0
        assert get(client(),'assinar-compromisso.php?t='+t2)[0]==403
        legacy=signers[2][0]
        db.execute('UPDATE commitment_signers SET signature=?,signed_at=? WHERE id=?',(signature,'2026-11-01T12:00:00Z',legacy));db.commit()
        legacy_document=get(admin,'carta-compromisso.php?id='+legacy)[1]
        assert '<svg' in legacy_document
        # Extend an expired collection with 19 completed responses and five pending.
        ext='e'*32
        db.execute("INSERT INTO commitment_campaigns VALUES (?,100,'Compromisso ficticio',1,'2000-01-01','Test',1)",(ext,))
        ext_token='d'*64
        for number in range(1,25):
            db.execute('INSERT INTO commitment_signers(id,campaign_id,player_id,player_name,token_hash,signed_at,response) VALUES (?,?,?,?,?,?,?)',('ext-'+str(number),ext,number,'Ficticio '+str(number),hashlib.sha256(ext_token.encode()).hexdigest() if number==20 else None,'2026-11-01T12:00:00Z' if number<=19 else None,'yes' if number<=19 else None))
        db.commit()
        frozen=db.execute('SELECT * FROM commitment_signers WHERE campaign_id=? ORDER BY id',(ext,)).fetchall()
        mails_before_extension=commitment_mails()
        assert get(client(),'assinar-compromisso.php?t='+ext_token)[0]==403
        ext_form=get(admin,'compromissos.php?id='+ext)[1]
        assert 'Prorrogar prazo' in ext_form
        def extend(new='2099-03-01T23:59',previous='1',session=admin,csrf_value=None):
            return get(session,'compromissos.php?id='+ext,{'csrf':csrf(ext_form) if csrf_value is None else csrf_value,'action':'extend','id':ext,'new_deadline':new,'previous_deadline':previous})
        assert extend(session=athlete)[0]==403
        extend(csrf_value='bad')
        for date_value in ['', '2026-02-30T12:00','2000-01-01T12:00']:
            extend(date_value)
        extend(previous='wrong')
        assert db.execute('SELECT COUNT(*) FROM commitment_extensions').fetchone()[0]==0
        db.execute("CREATE TRIGGER fail_extension BEFORE INSERT ON audit_log WHEN NEW.action='Prazo do compromisso prorrogado' BEGIN SELECT RAISE(ABORT,'test'); END");db.commit()
        extend()
        assert db.execute('SELECT COUNT(*) FROM commitment_extensions').fetchone()[0]==0
        assert get(client(),'assinar-compromisso.php?t='+ext_token)[0]==403
        db.execute('DROP TRIGGER fail_extension');db.commit()
        _,extended_page,_=extend()
        assert 'Prazo prorrogado' in extended_page and '01/03/2099 23:59' in extended_page
        effective=str(db.execute('SELECT deadline FROM commitment_extensions WHERE campaign_id=?',(ext,)).fetchone()[0])
        assert db.execute('SELECT deadline FROM commitment_campaigns WHERE id=?',(ext,)).fetchone()[0]==1
        assert db.execute('SELECT * FROM commitment_signers WHERE campaign_id=? ORDER BY id',(ext,)).fetchall()==frozen
        assert get(admin,'carta-compromisso.php?id='+sid)[1]==document
        assert commitment_mails()==mails_before_extension
        extension_event=db.execute("SELECT actor,before_json,after_json FROM audit_log WHERE action='Prazo do compromisso prorrogado' ORDER BY rowid DESC LIMIT 1").fetchone()
        assert extension_event[0] and json.loads(extension_event[1])['prazo']!=json.loads(extension_event[2])['prazo']
        audit_extension=get(admin,'auditoria.php')[1]
        assert '01/03/2099 23:59' in audit_extension and '31/12/1969 21:00' in audit_extension
        extend('2099-04-01T23:59',previous='1')  # stale admin form
        extend('2099-02-01T23:59',previous=effective)  # shorter deadline
        extend('2099-03-01T23:59',previous=effective)  # same deadline
        assert db.execute('SELECT COUNT(*) FROM commitment_extensions').fetchone()[0]==1
        # Read-only private report, exact counts, effective deadline and safe sharing.
        assert get(guest,'relatorio-compromisso.php?id='+ext)[2].endswith('admin.php')
        assert get(athlete,'relatorio-compromisso.php?id='+ext)[0]==403
        assert get(admin,'relatorio-compromisso.php?id=missing')[0]==404
        before_report=db.execute('SELECT * FROM commitment_signers ORDER BY id').fetchall()
        notices_before_report=commitment_mails()
        status,report,_=get(admin,'relatorio-compromisso.php?id='+ext)
        assert status==200 and '79,2%' in report and '19 de 24' in report and '01/03/2099 23:59' in report
        assert report.count('class="report-player"')==24
        assert 'token_hash' not in report and ext_token not in report and 'assinar-compromisso.php' not in report
        from html import unescape
        from urllib.parse import parse_qs, urlsplit
        wa_url=unescape(re.search(r'href="(https://wa.me/[^"]+)"',report).group(1))
        shared=parse_qs(urlsplit(wa_url).query)['text'][0]
        assert '79,2%' in shared and 'Ficticio' not in shared and ext not in shared
        assert db.execute('SELECT * FROM commitment_signers ORDER BY id').fetchall()==before_report
        assert commitment_mails()==notices_before_report
        (ROOT/'previews/commitment-report.html').write_text(commitment_preview(report),encoding='utf-8')
        mixed=get(admin,'relatorio-compromisso.php?id='+campaign)[1]
        assert 'Carlos Augusto Corrigido' in mixed and mixed.count('class="report-player"')==26
        resumed=client();status,resumed_page,_=get(resumed,'assinar-compromisso.php?t='+ext_token)
        assert status==200 and '01/03/2099 23:59' in resumed_page
        get(resumed,'assinar-compromisso.php?id=ext-20',{'csrf':csrf(resumed_page),'response':'yes'})
        assert db.execute("SELECT response FROM commitment_signers WHERE id='ext-20'").fetchone()[0]=='yes'
        assert get(client(),'assinar-compromisso.php?t='+ext_token)[0]==403
        # Immutable extensions and explicit closure cannot be bypassed.
        try:
            db.execute('UPDATE commitment_extensions SET deadline=2');raise AssertionError('mutable extension')
        except sqlite3.IntegrityError: db.rollback()
        (ROOT/'previews/commitment-admin.html').write_text(commitment_preview(get(admin,'compromissos.php?id='+ext)[1]),encoding='utf-8')
        get(admin,'compromissos.php?id='+ext,{'csrf':csrf(ext_form),'action':'close','id':ext})
        extend('2099-04-01T23:59',previous=effective)
        assert db.execute('SELECT COUNT(*) FROM commitment_extensions').fetchone()[0]==1
        assert db.execute('SELECT active FROM commitment_campaigns WHERE id=?',(ext,)).fetchone()[0]==0
        assert db.execute('SELECT * FROM games ORDER BY id').fetchall()==before_games
        print('OK: 19 responses preserved, five pending links extended, dates/CSRF/permissions/stale forms, audit rollback, original deadline and closure preserved')
        # Old-schema backup must import missing historical signatures after migration.
        old_backup='copa-lago-de-pedra-20990101-020202.sqlite'
        db.execute('VACUUM INTO ?', (str(app/'backups'/old_backup),))
        with sqlite3.connect(app/'backups'/old_backup) as old_db:
            old_db.execute('DROP TABLE commitment_extensions')
            old_db.execute('ALTER TABLE commitment_signers DROP COLUMN response')
            old_db.execute('ALTER TABLE commitment_signers DROP COLUMN full_name')
            old_db.execute("INSERT INTO commitment_signers(id,campaign_id,player_id,player_name,signature,signed_at) VALUES ('legacy-import','old-import',999,'Historical fixture',?,'2026-11-01T12:00:00Z')",(signature,))
            old_db.execute("INSERT INTO commitment_campaigns VALUES ('old-import',98,'Historical text',1,'2026-11-01','Test',0)")
        old_db.close()
        time.sleep(1.05)
        backup_form=get(admin,'backup.php')[1]
        get(admin,'backup.php',{'csrf':csrf(backup_form),'action':'restore','backup_name':old_backup})
        assert '<svg' in get(admin,'carta-compromisso.php?id=legacy-import')[1]
        assert get(admin,'carta-compromisso.php?id='+legacy)[1]==legacy_document
        assert db.execute('SELECT COUNT(*) FROM commitment_extensions').fetchone()[0]==1
        assert db.execute('SELECT full_name FROM commitment_signers WHERE id=?',(sid,)).fetchone()[0]=='Carlos Augusto Corrigido'
        assert db.execute('SELECT response FROM commitment_signers WHERE id=?',signers[1]).fetchone()[0]=='no'

        form=get(admin,'compromissos.php')[1]
        get(admin,'compromissos.php',{'csrf':csrf(form),'action':'create','body':'Nova carta ficticia','deadline':'2099-02-01T23:59','reviewed':'1'})
        assert get(client(),'assinar-compromisso.php?t='+t2)[0]==403
        assert get(admin,'carta-compromisso.php?id='+sid)[1]==document
        assert db.execute('SELECT * FROM games ORDER BY id').fetchall()==before_games
        # Tokens never appear in the audit log or stored as plaintext.
        assert token not in str(db.execute('SELECT * FROM audit_log').fetchall())
        assert db.execute('SELECT token_hash FROM commitment_signers WHERE id=?',(sid,)).fetchone()[0]==hashlib.sha256(token.encode()).hexdigest()
        expired_token='a'*64
        db.execute("INSERT INTO commitment_campaigns VALUES ('expired-test',99,'Expired test',1,'2000-01-01','Test',1)")
        db.execute("INSERT INTO commitment_signers(id,campaign_id,player_id,player_name,token_hash) VALUES ('expired-signer','expired-test',1,'Ficticio',?)",(hashlib.sha256(expired_token.encode()).hexdigest(),));db.commit()
        assert get(client(),'assinar-compromisso.php?t='+expired_token)[0]==403
        latest=db.execute('SELECT id FROM commitment_signers WHERE campaign_id=(SELECT id FROM commitment_campaigns WHERE deadline>1 AND active=1 ORDER BY version DESC LIMIT 1) LIMIT 1').fetchone()[0]
        latest_token=letter_link(latest)
        # Safety backup filenames have one-second precision between sequential restores.
        time.sleep(1.05)
        backup_form=get(admin,'backup.php')[1]
        get(admin,'backup.php',{'csrf':csrf(backup_form),'action':'restore','backup_name':full_name})
        assert get(client(),'assinar-compromisso.php?t='+latest_token)[0]==403
        assert db.execute('SELECT COUNT(*) FROM commitment_campaigns WHERE active=1').fetchone()[0]==0
        assert db.execute('SELECT signed_at FROM commitment_signers WHERE id=?',(sid,)).fetchone()[0]
        assert get(admin,'carta-compromisso.php?id='+sid)[1]==document
        print('OK: commitment permissions, CSRF, dates, token rotation, signature/consent, replay, immutable snapshots, rollback, private printable letter and unchanged results')
        db.close()
    finally:
        if 'db' in locals(): db.close()
        server.terminate(); server.wait(timeout=10)
