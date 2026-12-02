from pathlib import Path
import tempfile
import threading
from unittest.mock import patch

from playwright.sync_api import sync_playwright
from motionkit2d.preview import serve_preview, ThreadingHTTPServer


def project_source(color):
    return ("from motionkit2d import Video,Scene\n"
            "def paint(im,f): im.paste('"+color+"',(0,0,*im.size))\n"
            "VIDEO=Video([Scene('first',1,paint),Scene('second',1,paint)],"
            "width=32,height=32,fps=5)\n")


def main():
    with tempfile.TemporaryDirectory() as directory:
        project=Path(directory)/'project.py'
        project.write_text(project_source('red'),encoding='utf-8')
        ready=threading.Event();holder={};failures=[]
        def capture(*args,**kwargs):
            server=ThreadingHTTPServer(*args,**kwargs)
            holder['server']=server;ready.set()
            return server
        def serve():
            try: serve_preview(project)
            except Exception as error: failures.append(repr(error))
        with patch('motionkit2d.preview.ThreadingHTTPServer',side_effect=capture):
            thread=threading.Thread(target=serve,daemon=True)
            thread.start()
            assert ready.wait(10)
            server=holder['server']
            try:
                with sync_playwright() as playwright:
                    browser=playwright.chromium.launch(headless=True)
                    page=browser.new_page()
                    page.goto(f'http://127.0.0.1:{server.server_port}/')
                    page.locator('#number').wait_for()
                    page.wait_for_function("document.querySelector('#number').textContent==='0'")
                    assert page.locator('#scene option').count()==2
                    page.locator('#scene').select_option('1')
                    page.wait_for_function("document.querySelector('#number').textContent==='5'")
                    page.locator('#prev').click()
                    page.wait_for_function("document.querySelector('#number').textContent==='4'")
                    page.locator('#next').click()
                    page.wait_for_function("document.querySelector('#number').textContent==='5'")
                    page.locator('#overlay').check()
                    page.locator('#play').click()
                    page.wait_for_function("document.querySelector('#play').textContent==='Pause'")
                    page.locator('#play').click()
                    project.write_text('VIDEO=(\n',encoding='utf-8')
                    page.locator('#reload').click()
                    page.wait_for_function("document.querySelector('#error').textContent.includes('SyntaxError')")
                    assert page.locator('#frame').get_attribute('src').startswith('blob:')
                    project.write_text(project_source('blue'),encoding='utf-8')
                    page.locator('#reload').click()
                    page.wait_for_function("document.querySelector('#error').textContent===''",timeout=10000)
                    assert '32x32' in page.locator('#info').inner_text()
                    page.screenshot(path='output/preview_browser_smoke.png')
                    browser.close()
            finally:
                server.shutdown();thread.join(10)
            assert not thread.is_alive() and not failures,failures
    print('Browser preview: PASS (play, seek, scene, overlay, syntax error, last-good frame, recovery, shutdown)')


if __name__=='__main__': main()
