"""Checks missing match date validation with a fictitious form."""
import base64
import functools
import http.server
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
import time
from urllib.request import urlopen
from websockets.sync.client import connect

ROOT=Path(__file__).resolve().parents[1]
class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/previews/vendor/'):
            self.path=self.path.replace('/previews/vendor/','/painel_php/public/vendor/',1)
        return super().do_GET()
    def log_message(self,*args): pass

server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}'
with socket.socket() as sock:
    sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
process=subprocess.Popen([r'C:\Program Files\Google\Chrome\Application\chrome.exe','--headless=new','--disable-gpu','--no-first-run',f'--remote-debugging-port={port}','--user-data-dir='+tempfile.mkdtemp(prefix='copa-export-browser-'),'about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
try:
    for _ in range(100):
        try: pages=json.load(urlopen(f'http://127.0.0.1:{port}/json',timeout=1));break
        except Exception: time.sleep(.1)
    with connect(next(p for p in pages if p.get('type')=='page')['webSocketDebuggerUrl'],max_size=20*1024*1024) as ws:
        seq=0
        def call(method,params=None):
            global seq
            seq+=1; ws.send(json.dumps(dict(id=seq,method=method,params=params or {})))
            while True:
                result=json.loads(ws.recv(timeout=60))
                if result.get('id')==seq:
                    assert 'error' not in result,result
                    return result.get('result',{})
        def js(expression):
            result=call('Runtime.evaluate',dict(expression=expression,returnByValue=True,awaitPromise=True))
            assert 'exceptionDetails' not in result,result
            return result['result'].get('value')
        call('Page.enable')
        call('Browser.setDownloadBehavior',dict(behavior='deny'))
        import re
        src=(ROOT/'painel_php/public/admin.php').read_text('utf8')
        dialog=re.search(r'<dialog id="score-review".*?</dialog>',src,re.S)[0]
        fields=re.search(r'<div class="score-pair"><label.*?type="date".*?</label>',src,re.S)
        fields=fields[0].replace("<?= h($game['a']) ?>","Nome muito longo de exemplo").replace("<?= h($game['b']) ?>","Eldo")
        fields=re.sub(r'<\?.*?\?>','',fields)
        html='<html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><link rel="stylesheet" href="/painel_php/public/admin.css"><article class="admin-card"><div class="game-meta"><span>Jogo 1</span></div><form class="game-form">'+fields+'<button>Salvar</button></form></article>'+dialog+'<script src="/painel_php/public/game-filters.js"></script></html>'
        (ROOT/'previews/date-validation.html').write_text(html,encoding='utf-8')
        call('Emulation.setDeviceMetricsOverride',dict(width=360,height=740,mobile=True,deviceScaleFactor=1))
        call('Page.navigate',dict(url=base+'/previews/date-validation.html'));time.sleep(.6)
        js("""window.sent=0;window.f=document.querySelector('form');window.d=document.querySelector('dialog');
        f.addEventListener('submit',e=>{if(!e.defaultPrevented)sent++;e.preventDefault()});
        window.fill=(a,b)=>{f.score_a.value=a;f.score_b.value=b;f.dispatchEvent(new Event('input'))};
        fill('0','3');f.requestSubmit()""")
        assert js("sent===0 && !d.open && f.score_a.value==='0' && f.score_b.value==='3' && f.played_at.validationMessage.includes('data do jogo')")
        assert js("f.score_a.offsetTop===f.score_b.offsetTop && f.score_a.offsetLeft<f.score_b.offsetLeft && document.documentElement.scrollWidth<=360")
        js("f.played_at.value='2026-10-12';f.dispatchEvent(new Event('input'));f.requestSubmit()")
        assert js("d.open && !sent && d.innerText.includes('Vitória de Eldo por 3 a 0') && d.innerText.includes('12/10/2026') && d.scrollWidth<=d.clientWidth")
        js("d.querySelector('button').click();f.querySelector('.swap-score').click();f.requestSubmit()")
        assert js("d.open && !sent && f.score_a.value==='3' && f.score_b.value==='0' && d.innerText.includes('Vitória de Nome muito longo')")
        js("d.querySelector('.button-primary').click();fill(0,0);f.requestSubmit()")
        assert js("sent===1 && d.open && d.innerText.includes('empatada')")
        js("d.close();fill('','');f.requestSubmit()")
        assert js('sent===1 && !d.open')
        js("f.insertAdjacentHTML('beforeend','<textarea name=reason required>justificativa</textarea>');f.score_a.defaultValue='2';f.score_b.defaultValue='1';fill('','');f.requestSubmit()")
        assert js("d.open && d.innerText.includes('Confirmar remoção')")
        js("d.querySelector('.button-primary').click()")
        assert js('sent===2 && !f.played_at.required')
        call('Emulation.setDeviceMetricsOverride',dict(width=1280,height=800,mobile=False,deviceScaleFactor=1))
        js("fill(1,2);f.played_at.value='2026-10-12';f.dispatchEvent(new Event('input'));f.requestSubmit()")
        assert js("d.open && f.score_a.offsetTop===f.score_b.offsetTop && d.innerText.includes('Vitória de Eldo por 2 a 1')")
        print('OK: mobile layout, date, swap, winner, tie, confirm, cancel, removal')

finally:
    process.terminate()
    try: process.wait(timeout=3)
    except subprocess.TimeoutExpired: process.kill()
    server.shutdown()
