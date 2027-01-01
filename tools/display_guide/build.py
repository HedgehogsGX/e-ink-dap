"""Refresh the two generated data blocks in the stand-alone bench guide.

Run from the project root with python3 tools/display_guide/build.py.
Pass --render to regenerate the illustrations of the model with Blender 4.4.
The other diagrams are drawn directly from the wiring in the HTML file.
"""
import base64
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
from make_wiring_diagram import J1, J3, SOCKET_POWER, WIRES, read_pins

DEST = ROOT / 'docs/phase1-display'
# W01 to W13 match the wire numbers in phase1_assembly.md. The two last holes
# in the first group of five feed both rails, so a mid-rail split is immaterial.
COLORS = ['#d0312f','#222832','#222832','#2563bc','#008867','#ed8020','#a63b85',
          '#0099be','#724ebe','#258e34','#4152bd','#cd5078','#996232']
ORDER = ('PIN_EPD_RST','PIN_EPD_BUSY','PIN_EPD_MOSI','PIN_EPD_DC','PIN_EPD_SCK',
         'PIN_EPD_CS','PIN_TOUCH_SCL','PIN_TOUCH_SDA','PIN_TOUCH_INT','PIN_TOUCH_RST')


def layout():
    header = (ROOT / 'include/pins.h').read_text()
    pin = read_pins(ROOT / 'include/pins.h')
    assert re.search(r'#define DEVKITC_REV 11\b', header), 'Check the board artwork before changing revision'
    sides = {'L': J3[::-1], 'R': J1[::-1]}
    assert sides['R'][21] == '3V3' and sides['L'][0] == 'G' and sides['R'][1] == '5V'
    w = []
    for n, hole in zip([1,6,25],['+1','-1','-3']):
        w.append(dict(n=n, label=SOCKET_POWER[n][1], end=hole, pin='3V3' if n==1 else 'GND'))
    for key in ORDER:
        _, n, label = WIRES[key]
        assert re.search(rf'\b{key}\s*=.*?// socket {n} "{label}"',header)
        gpio = str(pin[key])
        side, row = [(s,k.index(gpio)+1) for s,k in sides.items() if gpio in k][0]
        w.append(dict(n=n,label=label,end=side+str(row),pin=gpio))
    for i,wire in enumerate(w,1):
        wire.update(id=f'W{i:02d}',color=COLORS[i-1])
    assert len({x['end'] for x in w}) == len({x['n'] for x in w}) == 13
    assert not {2,4} & {x['n'] for x in w}
    return dict(sides=sides, wires=w)


def refresh(html,name,data):
    prefix = f'<script type="application/json" id="{name}">'
    start = html.index(prefix)+len(prefix)
    return html[:start]+json.dumps(data,separators=(',',':'))+html[html.index('</script>',start):]


def main():
    page = DEST/'index.html'
    pins = layout()
    html = refresh(page.read_text(), 'layout', pins)
    if '--render' in sys.argv or '--images' in sys.argv:
        with tempfile.TemporaryDirectory() as tmp:
            if '--render' in sys.argv:
                blender = shutil.which('blender') or '/Applications/Blender.app/Contents/MacOS/Blender'
                subprocess.run([blender,'-b','-t','6','--factory-startup','--python-exit-code','1',
                                '-P',str(HERE/'bench.py'),'--',tmp],check=True)
            else:
                tmp = sys.argv[sys.argv.index('--images')+1]
            photos = {p.stem:base64.b64encode(p.read_bytes()).decode() for p in sorted(Path(tmp).glob('*.jpg'))}
            assert {'bench','place','selector','stand','wide','ribbons','rear'} <= photos.keys()
            shutil.copyfile(Path(tmp)/'bench.jpg', DEST/'bench.jpg')
            home = ROOT/'ui_sim.nosync/01_home.png'
            if home.is_file():
                photos['home'] = base64.b64encode(home.read_bytes()).decode()
            else:
                photos['home'] = json.loads(html.split('id="models">')[1].split('</script>')[0])['home']
            html = refresh(html, 'models', photos)
    page.write_text(html)


if __name__ == '__main__':
    main()
