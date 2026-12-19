from pathlib import Path
from playwright.sync_api import sync_playwright
import base64
OUT=Path('preview/live-camila-test')
BASE='http://127.0.0.1:8796'
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',args=['--enable-unsafe-swiftshader','--autoplay-policy=no-user-gesture-required'])
    page=browser.new_page(viewport={'width':1500,'height':900})
    page.on('console',lambda m: print(m.text,flush=True) if 'demo recorder' in m.text else None)
    page.on('pageerror',lambda e: print('ERROR',e,flush=True))
    page.on('response',lambda r: print('TTS',r.status,r.headers.get('content-type'),flush=True) if r.url.endswith('/speech') else None)
    def export_recorder(route):
        result=route.fetch()
        js=result.text().replace('const buffer = await ctx.decodeAudioData(await res.arrayBuffer());', 'const buffer = await ctx.decodeAudioData(await res.arrayBuffer()); if(window.__demoRecorder?.state === "paused") window.__demoRecorder.resume();').replace('fallbackMouth = false;\n  caption.textContent = item.kind', 'fallbackMouth = false;\n  if(window.__demoRecorder?.state === "recording") window.__demoRecorder.pause();\n  caption.textContent = item.kind')+'''
window.recordRehearsal=async()=>{await ensureAudio();startDemoRecorder();};
window.stopRehearsal=async()=>{running=false;stopDemoRecorder();await window.__demoDone;};
window.rehearsalStats=()=>({gesture:active?.gesture,jaw,smile,brow,hop:window.__lumenHop,x:avatarPivot.position.x,yaw:avatarPivot.rotation.y});
'''
        route.fulfill(response=result,body=js)
    page.route('**/preview/live.js*',export_recorder)
    page.goto(BASE+'/preview/live.html',wait_until='networkidle')
    page.wait_for_function('window.__lumenMeasure && window.__lumenFrame')
    def send(text):
        page.locator('#danmaku').fill(text)
        page.locator('#send').click()
    page.evaluate('recordRehearsal()')
    pending=page.request.get(BASE+'/api/live/brain/pending').json()['jobs']
    lesson='（讲解，微笑）大家好，我是卡米拉。做 Unity 材质时，法线贴图要标成 Normal Map，导入时才会按法线数据处理。'
    page.request.post(BASE+'/api/live/brain/reply',data={'id':pending[0]['id'],'line':lesson})
    for cmd in ['请挥手','请跳一下','往左走','请转个圈']:
        send(cmd)
    page.evaluate('''() => {
        window.testSamples=[];
        const timer=setInterval(()=>{
            const data=window.rehearsalStats();
            if(data.gesture)window.testSamples.push({...data,caption:document.querySelector('#caption').textContent});
        },50);
    }''')
    if page.locator('#start-gate').is_visible(): page.locator('#start-gate').click()
    page.wait_for_function('window.testSamples.some(s=>s.gesture==="spin" && s.jaw>0.06) && document.querySelector("#caption").textContent.includes("正在想")',timeout=220000)
    page.evaluate('stopRehearsal()')
    stats=page.evaluate('testSamples')
    import json
    (OUT/'samples.json').write_text(json.dumps(stats,ensure_ascii=False),encoding='utf-8')
    size=page.evaluate('window.__demoBlob.size')
    with (OUT/'rehearsal.webm').open('wb') as out:
        for offset in range(0,size,262144):
            data=page.evaluate("""async start=>await new Promise(resolve=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(",")[1]);reader.readAsDataURL(window.__demoBlob.slice(start,start+262144));})""",offset)
            out.write(base64.b64decode(data))
    assert (OUT/'rehearsal.webm').stat().st_size==size
    print('saved',len(stats),'samples',flush=True)
