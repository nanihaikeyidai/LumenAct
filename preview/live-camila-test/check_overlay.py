from pathlib import Path
from playwright.sync_api import sync_playwright
BASE='http://127.0.0.1:8797'
with sync_playwright() as p:
 b=p.chromium.launch(channel='chrome',args=['--enable-unsafe-swiftshader','--autoplay-policy=no-user-gesture-required'])
 page=b.new_page(viewport={'width':1450,'height':850})
 errors=[]
 page.on('pageerror',lambda e: errors.append(str(e)))
 page.goto(BASE+'/preview/live.html')
 page.wait_for_function('window.__lumenFrame')
 pending=page.request.get(BASE+'/api/live/brain/pending').json()['jobs']
 line='（讲解，微笑）大家好，我是卡米拉。做 Unity 材质时，法线贴图要标成 Normal Map，导入时才会按法线数据处理。'
 result=page.request.post(BASE+'/api/live/brain/reply',data={'id':pending[0]['id'],'line':line}).json()
 assert result['ok'],result
 page.locator('#start-gate').click()
 sub=page.locator('#spoken-caption')
 sub.wait_for(state='visible',timeout=55000)
 first=sub.inner_text()
 assert '大家好' in first, first
 assert page.locator('#board-title').inner_text()=='法线贴图'
 assert page.locator('#board-points li:visible').count()==1
 page.wait_for_function('document.querySelector("#spoken-caption").textContent.includes("Normal Map")')
 page.locator('#stage').screenshot(path='preview/live-camila-test/camila-classroom.png')
 page.wait_for_function('document.querySelectorAll("#board-points li:not([hidden])").length===3')
 sub.wait_for(state='hidden',timeout=30000)
 page.evaluate("""async()=>{const overlay=await import('./lesson-overlay.js');overlay.beginCaptions({kind:'lesson',text:'开启 GPU Instancing，可以让使用同一材质的物体减少绘制调用。'},10,6);if(document.querySelector('#board-title').textContent!=='GPU Instancing') throw Error('topic');overlay.beginCaptions({kind:'reply',text:'好的，稍等一下。'},20,2);if(document.querySelector('#board-title').textContent!=='GPU Instancing') throw Error('reply board');overlay.endCaptions();}""")
 assert not errors,errors
 print('PASS real speech captions, next cue, clear, second topic and reply')
