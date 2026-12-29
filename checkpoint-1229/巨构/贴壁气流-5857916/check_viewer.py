from pathlib import Path
import sys, json, os
from playwright.sync_api import sync_playwright
root=Path(__file__).parent
url=sys.argv[1] if len(sys.argv)>1 else (root/'viewer/index.html').resolve().as_uri()
with sync_playwright() as play:
 browser=play.chromium.launch(channel='chrome',headless=True,args=['--enable-unsafe-swiftshader','--allow-file-access-from-files'])
 for tag,wh in [('desktop',(1460,860)),('phone',(390,844))]:
    p=browser.new_page(viewport=dict(zip(('width','height'),wh)),device_scale_factor=1)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('console',lambda msg: print('Console',msg.type,msg.text[:125]) if msg.type in ('warning','error') else None)
    p.goto(url,wait_until='domcontentloaded')
    page=p
    if url.startswith('http'):
        page.wait_for_selector('iframe')
        p=page.frames[1]
    p.locator('#pick option').nth(20).wait_for(state='attached',timeout=14000)
    p.wait_for_timeout(400)
    def snap(name):
        shot=page.screenshot(type='jpeg',quality=85,full_page=True); assert 0<len(shot)<1000000; (root/(tag+name+'.jpg')).write_bytes(shot)
    print(tag,p.evaluate("""()=>({body:document.body.scrollWidth,dom:document.documentElement.scrollWidth,stage:$('stage').getBoundingClientRect().toJSON(),gl:!!paint,scale:scale,sources:hits.length,ready:movie.readyState,projection:hits.map(i=>i.p.slice(0,2).map(Math.round))})"""))
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    snap('-view')
    assert p.evaluate("hits.length===21")
    if tag=='desktop':
      for n in range(1,22):
        p.locator('[data-id="'+str(n)+'"]').click()
        assert p.locator('#pick').input_value()==str(n)
        assert p.evaluate("document.getElementById('mps').textContent==AIR.items[+document.getElementById('pick').value-1].values['流速']")
      page.mouse.move(420,468);page.mouse.down();page.mouse.move(498,406,steps=3);page.mouse.up()
      assert p.evaluate("yaw<-.31")
    for key,count in [('拱肋',9),('桥塔',8),('承台',4)]:
      p.locator('[data-g="'+key+'"]').click()
      p.wait_for_function("hits.length==="+str(count))
    p.locator('#isolate').click();p.wait_for_function("hits.length===1")
    p.locator('#next').click()
    p.locator('#top').click();p.locator('#plus').click();p.locator('#home').click()
    p.locator('[data-g="全部"]').click();p.wait_for_function("hits.length===21")
    p.locator('#film').click()
    p.wait_for_function("movie.readyState>=2 && movie.currentTime>0.05",timeout=15000)
    assert p.evaluate("movie.duration===14 && movie.videoWidth===1920 && movie.videoHeight===1080")
    p.locator('[data-time="7"]').click();p.wait_for_function("movie.currentTime>=7 && movie.readyState>=2")
    p.locator('#forth').click()
    assert p.evaluate("movie.paused && movie.currentTime>=7")
    p.evaluate("movie.currentTime=7.005;")
    p.wait_for_function("!movie.seeking")
    p.locator('#back').click();p.wait_for_function("!movie.seeking")
    assert p.locator('#frame').inner_text().strip()=='210 / 420'
    p.locator('#forth').click();p.wait_for_function("!movie.seeking")
    assert p.locator('#frame').inner_text().strip()=='211 / 420'
    p.locator('#slow').click();p.locator('#loop').click()
    assert p.evaluate("movie.playbackRate===.5 && looping")
    snap('-film')
    print('verified',p.evaluate("[movie.videoWidth,movie.videoHeight,movie.duration,movie.currentTime]"),errors,flush=True)
    assert not errors
    p.locator('#spatial').click()
    p.locator('summary').click()
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.close()
 browser.close()
