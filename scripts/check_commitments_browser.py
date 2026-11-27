"""Checks download UI/PDF with fictitious snapshots from audit_http.py only."""
import base64
import functools
import http.server
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
from urllib.request import urlopen
from websockets.sync.client import connect
import fitz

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
        for name in ['admin','sign','document']:
            call('Page.navigate',dict(url=base+'/previews/commitment-'+name+'.html'));time.sleep(.3)
            for width in [320,390,1280]:
                call('Emulation.setDeviceMetricsOverride',dict(width=width,height=900,deviceScaleFactor=1,mobile=False))
                assert js("document.documentElement.scrollWidth<=innerWidth"),(name,width)
            if name=='sign':
                call('Emulation.setDeviceMetricsOverride',dict(width=390,height=900,deviceScaleFactor=1,mobile=True))
                js("document.querySelector('canvas').scrollIntoView({block:'center'})")
                rect=js("(()=>{const r=document.querySelector('canvas').getBoundingClientRect();return {x:r.x,y:r.y}})()")
                call('Input.dispatchMouseEvent',dict(type='mousePressed',x=rect['x']+10,y=rect['y']+20,button='left',clickCount=1))
                for i in range(1,12):call('Input.dispatchMouseEvent',dict(type='mouseMoved',x=rect['x']+10+i*10,y=rect['y']+20+i*3,button='left',buttons=1))
                call('Input.dispatchMouseEvent',dict(type='mouseReleased',x=rect['x']+120,y=rect['y']+53,button='left',clickCount=1))
                assert js("JSON.parse(document.querySelector('[name=signature]').value)[0].length>=8")
                js("document.querySelector('[data-clear-signature]').click()")
                assert js("document.querySelector('[name=signature]').value==='[]'")
                (ROOT/'previews/commitment-mobile.png').write_bytes(base64.b64decode(call('Page.captureScreenshot')['data']))
            if name=='document':
                js(r"document.querySelector('.commitment-body').textContent='Confirmo minha inten\u00e7\u00e3o e meu compromisso de disputar o segundo turno da Copa Lago de Pedra, colaborando com o agendamento e a realiza\u00e7\u00e3o das minhas partidas e respeitando os demais participantes.\n\nCaso surja uma situa\u00e7\u00e3o de for\u00e7a maior que impe\u00e7a minha continuidade, comprometo-me a comunicar a organiza\u00e7\u00e3o assim que poss\u00edvel, para que o caso seja analisado.\n\nAssumo este compromisso em respeito \u00e0 amizade, \u00e0 confian\u00e7a e ao esfor\u00e7o de todos na realiza\u00e7\u00e3o do campeonato.'")
                result=call('Page.printToPDF',dict(printBackground=True,preferCSSPageSize=True))
                raw=base64.b64decode(result['data']);(ROOT/'previews/commitment.pdf').write_bytes(raw)
                with fitz.open(stream=raw,filetype='pdf') as pdf:
                    assert len(pdf)==1,len(pdf)
                    text=pdf[0].get_text();assert 'segundo turno' in text and 'Registro' in text and 'Salvar' not in text
                    assert len(pdf[0].get_images())==2
                    pdf[0].get_pixmap(matrix=fitz.Matrix(1.2,1.2)).save(str(ROOT/'previews/commitment-print.png'))
        print('OK: commitment desktop/mobile, signature capture/clear and private A4 printable letter with logos')
finally:
    process.terminate();process.wait(timeout=10);server.shutdown()
