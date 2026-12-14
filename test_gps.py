"""Run with python test_gps.py, Playwright and Chromium. No live network or device data."""
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright

html = Path(__file__).with_name('index.html').read_text()
base = 'https://gps.test/'
saved = '[{"name":"Home","coords":"33.6, -90","address":"Home street","extra":7}]'
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
    page = browser.new_page(viewport={'width':390,'height':844})
    errors = []
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.route('**/*',lambda r: r.fulfill(content_type='text/html', body=html)
               if r.request.url == base else r.abort())
    page.add_init_script("""
    window.spoken=[];
    Object.defineProperty(window,'speechSynthesis',{value:{
      resume(){}, cancel(){}, speak(u){spoken.push(u.text);u.onstart()}
    }});
    window.fix=(latitude,longitude=-90,accuracy=5,heading=0)=>({
      timestamp:Date.now(),coords:{latitude,longitude,accuracy,heading,speed:10}
    });
    Object.defineProperty(navigator,'geolocation',{value:{
      getCurrentPosition(ok,fail){window.locate=ok;window.denied=fail},
      watchPosition(ok,fail){window.tick=ok;window.gpsError=fail;return 0},
      clearWatch(id){window.cleared=id}
    }});
    window.L={
      map(){return {setView(){return this},invalidateSize(){},removeLayer(){},
        on(type,cb){window.mapClick=cb}}},
      tileLayer(){return {addTo(){}}},
      circleMarker(){return {addTo(){return this},remove(){}}},
      geoJSON(){return {addTo(){return this}}}
    };
    const points=[[-90,33.58],[-90,33.59],[-90,33.6]];
    const line={type:'LineString',coordinates:points};
    window.good={code:'Ok',routes:[{duration:180,distance:2200,geometry:line,
      legs:[{steps:points.map((location,i)=>({distance:i===2?0:1100,name:'US 82',
      geometry:line,maneuver:{type:['depart','turn','arrive'][i],location,bearing_after:0}}))}]}]};
    window.reply=good;
    window.fetch=async url=>({ok:true,json:async()=>url.includes('nominatim')?
      [{lat:'33.6',lon:'-90',display_name:'Test address'}]:reply});
    """)
    page.goto(base)
    js = page.evaluate
    click = lambda name: js("id=>document.getElementById(id).click()",name)
    read = lambda name: page.locator('#'+name).text_content()
    js("s=>localStorage.setItem('dgps.saved',s)",saved)
    page.reload()
    page.select_option('#saved','0')
    assert page.input_value('#search')=='Home street'
    click('remove')
    click('deleteNo')
    assert js("localStorage.getItem('dgps.saved')")==saved
    page.fill('#search','Find a place')
    click('find')
    page.locator('#results button').click()
    assert page.input_value('#dest')=='33.6, -90'
    js("mapClick({latlng:{lat:32,lng:-91}})")
    assert page.input_value('#search')=='32.000000, -91.000000'
    page.fill('#search','33.6, -90')
    click('find')
    page.on('dialog',lambda d: d.accept('Farm'))
    click('save')
    page.reload()
    assert js("saved.length===2 && saved[0].extra===7")
    page.select_option('#saved','1')
    click('remove')
    click('deleteYes')
    assert js("localStorage.getItem('dgps.saved')")==saved
    print('PASS search, map, coordinates, saved data round trip and delete')
    page.select_option('#saved','0')
    click('start')
    js("denied()")
    assert 'Location unavailable' in read('status')
    click('start')
    js('reply={code:"Ok",routes:[{}]};locate(fix(33.58))')
    assert 'Routing unavailable' in read('status')
    click('start')
    js('reply=good;locate(fix(33.58))')
    assert page.is_visible('#quickStop') and js('watch===0')
    js('tick(fix(33.589));tick(fix(33.5891))')
    assert js("spoken.filter(t=>t.includes('Approaching')).length")==1
    assert 'TEST ONLY' in read('postedLimit')
    js('tick({...fix(33.59),timestamp:1})')
    assert 'fresh' in read('tracking') and 'Unknown' in read('postedLimit')
    js('tick(fix(33.59,-90,60))')
    assert js('activeStep===1')
    js('tick(fix(33.59));tick(fix(33.6))')
    assert 'Near destination' in read('tracking')
    js('reply={};for(let i=0;i<3;i++)tick(fix(33.59,-91))')
    assert 'failed' in read('tracking')
    js('lastReroute=0;reply=good;for(let i=0;i<3;i++)tick(fix(33.59,-91))')
    assert 'updated' in read('tracking')
    click('quickStop')
    js('tick(fix(33.589));gpsError({code:1})')
    assert read('tracking')=='' and js('cleared===0 && watch===null')
    click('start')
    click('stop')
    js('locate(fix(33.58))')
    assert read('status')=='Stopped'
    print('PASS permission, routing, speech priority, approach, GPS quality, arrival, reroutes and Stop')
    for mode in ['Clean','Sarcastic','Rated R','No Mercy']:
        js("m=>document.querySelector('#mode').value=m",mode)
        click('speedtest')
        assert read('speedstatus')
        click('speedrepeat')
        for button in ['previewLimit','previewSchool','previewMonth','previewLights','previewDeer','previewSun']:
            js('clearSpeech()')
            click(button)
            assert js("spoken.at(-1).startsWith('Test warning')")
    js("window.fetch=async()=>({ok:true,text:async()=>document.documentElement.outerHTML})")
    click('checkUpdate')
    assert 'Up to date' in read('updateStatus')
    assert js("instruction({maneuver:{type:'roundabout',exit:3}})").endswith('exit 3')
    page.reload()
    page.select_option('#saved','0')
    click('start')
    js('locate(fix(33.58))')
    js('for(let i=0;i<3;i++)tick(fix(33.582,-90,5,180))')
    assert 'updated' in read('tracking')
    js('gpsError({code:1})')
    assert js('watch===null') and 'denied' in read('status')
    page.set_viewport_size({'width':844,'height':390})
    assert page.locator('#panel').bounding_box()['height']>180
    print('PASS manual update, roundabout exit, reverse travel, permission loss and landscape')
    for snapshot in [saved+' ','broken']:
        js("s=>localStorage.setItem('dgps.saved',s)",snapshot)
        if snapshot=='broken':
            page.reload()
        page.fill('#search','33, -90')
        click('find')
        click('save')
        assert js("localStorage.getItem('dgps.saved')")==snapshot
    page.route(base,lambda r: r.fulfill(content_type='text/html',
        body=html.replace('<script>', '<script>delete window.L;')))
    page.reload()
    click('mapPreview')
    assert 'Map unavailable' in read('status')
    page.fill('#search','33.6, -90')
    click('find')
    click('start')
    js('locate(fix(33.58))')
    js('tick(fix(33.589))')
    assert 'straight-line' in read('tracking')
    click('simulate')
    assert 'Simulation:' in read('next')
    click('miss')
    assert 'Simulated missed turn' in read('next')
    click('quickStop')
    js("() => {lastSearch=0;window.fetch=()=>new Promise(resolve=>window.release=resolve)}")
    page.fill('#search','Older destination')
    click('find')
    page.fill('#search','New destination')
    js("release({ok:true,json:async()=>[{lat:'10',lon:'20',display_name:'Old'}]})")
    assert read('results')=='' and page.input_value('#dest')==''
    print('PASS unavailable map, simulation, missed turn and delayed search')
    assert not errors, errors
    print('PASS all personalities, safety previews and storage protection')
    browser.close()
