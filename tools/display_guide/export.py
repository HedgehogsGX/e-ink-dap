"""Export the local picture guide to A4 PDF and an optional silent walkthrough.

    python tools/display_guide/export.py [--video]

Requires Python Playwright with Chromium. The video also needs ffmpeg.
No hardware connection is used.
"""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
GUIDE = ROOT / 'docs/phase1-display'
PDF = ROOT / 'output/pdf/phase1-display.pdf'
VIDEO = GUIDE / 'assembly.mp4'

# The wire-by-wire captions are generated from the HTML guide's pin map.
CAPTIONS = {
    1: 'Start with all USB cables unplugged. The blue adapter drives the glass.',
    2: 'Set aside two short jumpers and thirteen long ones, all with pins on both ends.',
    3: 'Face the USB ports away from you. Line up the first two pins with row 1.',
    4: 'Leave one free hole on each side of the board. Press evenly along both edges.',
    5: 'Connect the last 3V3 pin at R22 to red + hole 5. Leave R2 empty.',
    6: 'Connect G at L1 to blue − hole 5. Keep the two rails separate.',
    7: 'Use native USB. After the self-test passes, close the monitor and unplug.',
    8: 'With the power off, slide P3 to 0.47 Ω. Leave the adapter USB-C empty.',
    9: 'Turn the socket toward you, P1 at the lower right. Skip pins 2 and 4.',
    23: 'Count nine plugs in the edge row and four in the inner row. Check both grounds.',
    24: 'Keep the leads together as you flip the board. Let the socket hang clear.',
    38: 'Count eight signals on the right and two on the left. Check all five rail plugs.',
    39: 'Handle the glass by its edges. Raise it with paper until the short ribbon is level.',
    40: 'Lift the dark bar gently. The gold pads must face the contacts inside the slot.',
    41: 'Slide the wide ribbon straight into E-Paper P5 and close the latch.',
    42: 'Use TP-FPC2, marked P7 and 3.7. Keep the touch cable away from FL-FPC.',
    43: 'Check for 3.3 V wiring only. Leave every 5 V pin and the adapter USB-C empty.',
    44: 'Run the display test. Watch the counter advance to partial 5 before moving on.',
    45: 'Upload the touch test. Check for 0x38, then tap, slide and lift your finger.',
    46: 'The optional demo uses flash storage. Tap the crosses, then try Reader.',
}
FILM_CSS = """
*{animation:none!important;transition:none!important}
body{width:1920px;height:1080px;overflow:hidden;background:#f8fbfa}
#app{width:100%;max-width:none;padding:0 66px}
#app header{height:124px;border-bottom:0;padding:0;display:flex}
#app .brand{font-size:38px;gap:21px}
#app .brand svg{width:51px;height:48px}
#app .brand span{font-size:31px;margin-left:12px;padding-left:32px}
#app nav{font:600 27px var(--mono);letter-spacing:.03em}
#app #chapters{padding:0;display:block;height:5px;background:#d1e1dd}
#app #chapters b{background:#00695f;display:block;height:100%}
#app main{height:813px;gap:59px;grid-template-columns:1137px 1fr;align-items:center}
#art{border-radius:14px;border:0}
#info{padding:0}
#info h1{font:700 61px/1.07 var(--display);letter-spacing:-.045em;margin:18px 0 28px}
#info .line .cap{font-size:24px}
#info .state:before{width:14px;height:14px}
#info .copy{font-size:29px;line-height:1.39}
#info .tip{font-size:26px;line-height:1.38;padding:17px 22px;margin-top:24px;border-left-width:6px}
#info .route{padding:22px 0;margin:25px 0}
#info .route .cap{font-size:21px}
#info .route b{font-size:34px}
#info .route span{font-size:24px}
#info .code{font-size:22px;line-height:1.55;padding:18px}
#info.test .copy{font-size:27px}
#info.test .tip{font-size:23px}
#info.test h1{font-size:53px}
#info .copyCmd,.caption,footer{display:none}
#subs{display:flex;align-items:center;justify-content:center;position:absolute;bottom:0;left:0;
width:1920px;height:138px;background:#112f3c;color:white;font-size:39px;font-weight:550;letter-spacing:-.012em}
"""

FILM_FRAME = """k=>{
 $('info').style.zoom='1'; $('subs').style.fontSize='39px';
 show(k,false);
 const s=steps[k],w=s.wire;
 $('info').classList.toggle('test',!!s.env);
 if(s.env){
   const c=document.querySelector('.code');
   c.textContent=c.textContent.replaceAll('~/.platformio/penv/bin/pio','pio');
 }
 if(w){
   document.querySelector('.copy').innerHTML=s.ch===2?
     '<p>Insert one end into the yellow hole. Count from P1 on the right.</p><p>Mark the other end <strong>'+wireName(w)+'</strong>. Keep it loose.</p>':
     '<p>Find the loose end marked <strong>'+w.id+'</strong>. '+(isRail(w)?'Count rail holes from the USB end.':'Count from the USB end. Use the free hole beside the printed '+w.pin+'.')+'</p>';
 }
 document.querySelector('nav').textContent=chapters[s.ch].toUpperCase()+'   /   '+two(k+1)+' OF '+steps.length;
 document.querySelector('.brand span').textContent='Breadboard guide';
 $('chapters').innerHTML='<b style="width:'+((k+1)*100/steps.length)+'%"></b>';
 $('pos').textContent=w?(s.ch===2?'SOCKET END':'LOOSE END'):s.env?'PLATFORMIO':'PHASE 1';
 return {ch:s.ch,name:chapters[s.ch],env:s.env,wire:w?(
   s.ch===2?w.id+'   ·   Pin '+w.n+'   /   Column '+col(w)+' from the right, '+place(w)+'.   Label the loose end.':
   w.id+'   ·   From FTS02 pin '+w.n+' to '+toName(w)+(isRail(w)?'.':'   /   '+dest(w)+'.')
 ):''};
}"""


def video(page):
    page.emulate_media(media='screen')
    page.set_viewport_size({'width': 1920, 'height': 1080})
    page.add_style_tag(content=FILM_CSS)
    page.evaluate("document.body.insertAdjacentHTML('beforeend','<div id=\"subs\"></div>')")
    duration = 0
    cuts = []
    chapters = []
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        for k in range(page.evaluate('steps.length')):
            step = page.evaluate(FILM_FRAME, k)
            if not chapters or chapters[-1][0] != step['name']:
                chapters.append((step['name'], duration))
            caption = step['wire'] or CAPTIONS[k+1]
            page.locator('#subs').evaluate('(el,t)=>el.textContent=t', caption)
            width, bottom, top = page.evaluate("""() => [$('subs').scrollWidth,
                $('info').getBoundingClientRect().bottom,$('info').getBoundingClientRect().top]""")
            if bottom>932 or top<137:
                page.locator('#info').evaluate('(el,h)=>el.style.zoom=String(766/h)',bottom-top)
            if width>1920:
                page.locator('#subs').evaluate('(el)=>el.style.fontSize="35px"')
            width, bottom, top = page.evaluate("""() => [$('subs').scrollWidth,
                $('info').getBoundingClientRect().bottom,$('info').getBoundingClientRect().top]""")
            if width > 1920 or bottom > 934 or top < 135:
                raise ValueError((k+1, width, bottom, top))
            path = work / f'frame{k+1:02d}.png'
            page.screenshot(path=str(path))
            seconds = 6 if step['wire'] else 15 if step['env'] else 10
            duration += seconds
            cuts.extend([f"file '{path.name}'", f'duration {seconds}'])
        cuts.append(cuts[-2])
        (work/'frames.txt').write_text('\n'.join(cuts)+'\n')
        meta = [';FFMETADATA1','title=E-ink DAP | Assemble the breadboard display']
        for i,(name,start) in enumerate(chapters):
            end = chapters[i+1][1] if i+1<len(chapters) else duration
            meta.extend(['[CHAPTER]','TIMEBASE=1/1000',f'START={start*1000}',f'END={end*1000}',f'title={name}'])
        (work/'chapters.txt').write_text('\n'.join(meta)+'\n')
        print(f'Encoding {duration}s. Chapters {chapters}',flush=True)
        subprocess.run(['ffmpeg','-loglevel','error','-y','-f','concat','-i','frames.txt',
                        '-i','chapters.txt','-map','0:v:0','-map_metadata','1','-map_chapters','1',
                        '-vf','fps=12,format=yuv420p','-threads','6','-c:v','libx264','-preset','veryfast',
                        '-crf','15','-t',str(duration),'-an','-movflags','+faststart',str(VIDEO)],
                       cwd=work,check=True)


def main():
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        try:
            page=browser.new_page()
            page.goto((GUIDE/'index.html').as_uri(),wait_until='networkidle')
            if '--video-only' not in sys.argv:
                page.emulate_media(media='print')
                page.evaluate('makePaper()')
                page.evaluate("""async()=>{await document.fonts.ready;
                  await Promise.all([...document.querySelectorAll('#paper image')].map(e=>{
                   const im=new Image();im.src=e.getAttribute('href');return im.decode()}))}""")
                bad=page.evaluate("""()=>Array.from(document.querySelectorAll('.leaf'),
                 (el,i)=>el.scrollHeight>el.offsetHeight?i+1:0).filter(Boolean)""")
                if bad:
                    raise ValueError(f'Print overflow on pages {bad}')
                PDF.parent.mkdir(parents=True,exist_ok=True)
                page.pdf(path=str(PDF),print_background=True,prefer_css_page_size=True,outline=True,tagged=True)
                print('Wrote',PDF,flush=True)
            if '--video' in sys.argv or '--video-only' in sys.argv:
                video(page)
        finally:
            browser.close()


if __name__=='__main__':
    main()
