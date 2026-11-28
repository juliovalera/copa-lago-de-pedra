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
        for name in ['admin','sign','document','report']:
            call('Page.navigate',dict(url=base+'/previews/commitment-'+name+'.html'));time.sleep(.3)
            if name=='admin':
                assert js("!!document.querySelector('[name=new_deadline]')")
                js("document.querySelector('[name=new_deadline]').closest('details').open=true")
            for width in [320,390,1280]:
                call('Emulation.setDeviceMetricsOverride',dict(width=width,height=900,deviceScaleFactor=1,mobile=False))
                assert js("document.documentElement.scrollWidth<=innerWidth"),(name,width)
            if name=='sign':
                call('Emulation.setDeviceMetricsOverride',dict(width=390,height=900,deviceScaleFactor=1,mobile=True))
                assert js("document.querySelectorAll('[name=response]').length===2 && !document.querySelector('canvas')")
                assert js("!document.querySelector('form').checkValidity()")
                js("document.querySelector('[value=yes]').click()")
                assert js("document.querySelector('form').checkValidity() && document.querySelector('[value=yes]').checked")
                js("document.querySelector('[value=no]').click()")
                assert js("!document.querySelector('[value=yes]').checked && document.querySelector('[value=no]').checked")
                (ROOT/'previews/commitment-mobile.png').write_bytes(base64.b64decode(call('Page.captureScreenshot')['data']))
            if name=='report':
                call('Emulation.setDeviceMetricsOverride',dict(width=390,height=900,deviceScaleFactor=1,mobile=True))
                js("document.querySelector('.report-actions details').open=true")
                assert js("document.documentElement.scrollWidth<=innerWidth")
                js("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async text=>{window.copiedReport=text}}})")
                js("document.querySelector('[data-report-copy]').click()")
                assert js("window.copiedReport===document.getElementById('report-message').value")
                js("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async()=>{throw Error('denied')}}})")
                js("document.querySelector('[data-report-copy]').click()")
                assert js("document.activeElement.id==='report-message'")
                js("document.querySelector('.report-actions details').open=false")
                call('Emulation.setDeviceMetricsOverride',dict(width=1280,height=1000,deviceScaleFactor=1,mobile=False))
                raw=base64.b64decode(call('Page.printToPDF',dict(printBackground=True,preferCSSPageSize=True))['data'])
                (ROOT/'previews/commitment-report.pdf').write_bytes(raw)
                with fitz.open(stream=raw,filetype='pdf') as pdf:
                    assert 2<=len(pdf)<=3,len(pdf)
                    text=''.join(page.get_text() for page in pdf)
                    assert '79,2%' in text and '19 de 24' in text and '01/03/2099' in text
                    for i,page in enumerate(pdf):
                        content=page.get_text()
                        assert 'I COPA LAGO DE PEDRA' in content and 'gina '+str(i+1)+' de '+str(len(pdf)) in content,content
                        assert 'WhatsApp' not in content
                        assert len(page.get_images())>=2
                        for block in page.get_text('blocks'):
                            assert block[0]>=0 and block[2]<=page.rect.width+1 and block[1]>=0 and block[3]<=page.rect.height+1,block
                        page.get_pixmap(matrix=fitz.Matrix(1.2,1.2)).save(str(ROOT/f'previews/commitment-report-{i+1}.png'))
            if name=='document':
                result=call('Page.printToPDF',dict(printBackground=True,preferCSSPageSize=True))
                raw=base64.b64decode(result['data']);(ROOT/'previews/commitment.pdf').write_bytes(raw)
                with fitz.open(stream=raw,filetype='pdf') as pdf:
                    assert len(pdf)==1,len(pdf)
                    text=pdf[0].get_text();assert 'segundo turno' in text and 'Registro' in text and 'Salvar' not in text
                    assert len(pdf[0].get_images())==2
                    pdf[0].get_pixmap(matrix=fitz.Matrix(1.2,1.2)).save(str(ROOT/'previews/commitment-print.png'))
        print('OK: commitment desktop/mobile, exclusive yes/no choice and required validation and private A4 printable letter with logos')
finally:
    process.terminate();process.wait(timeout=10);server.shutdown()
