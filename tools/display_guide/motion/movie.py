"""Build the silent animated assembly film on macOS with Blender + Metal.

From the repo root, run python -B tools/display_guide/motion/movie.py
Requires Blender 4.4, the macOS command line tools, NumPy, Pillow and FFmpeg.
"""
import argparse
import contextlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from render import FPS, WIDTH, HEIGHT, HERE, Metal
from sequence import Animation
from titles import Overlay

DEST=HERE.parents[2]/'docs/phase1-display/assembly-3d.mp4'

def prepare(work):
    work.mkdir(exist_ok=True,parents=True)
    blender=shutil.which('blender') or '/Applications/Blender.app/Contents/MacOS/Blender'
    subprocess.run([blender,'-b','-t','4','--factory-startup','--python-exit-code','1',
                    '-P',HERE/'geometry.py','--',work],check=True)
    subprocess.run(['clang++','-O3','-std=c++17','-dynamiclib','-fobjc-arc',
                    '-fmodules-cache-path='+str(work/'mod'),'-framework','Foundation',
                    '-framework','Metal',HERE/'studio.mm','-o',work/'studio.dylib'],check=True)

def chapters(path,shots):
    starts=[]
    offset=0
    for sh in shots:
        if sh.chapter: starts.append((offset,sh.chapter))
        offset+=sh.n
    lines=[';FFMETADATA1','title=E-ink DAP • Phase 1 • ESP32-S3 and 3.7-inch display']
    for (start,label),(end,_) in zip(starts,starts[1:]+[(offset,'')]):
        lines.extend(['[CHAPTER]',f'TIMEBASE=1/{FPS}',f'START={start}',f'END={end}','title='+label])
    path.write_text('\n'.join(lines)+'\n',encoding='utf-8')

def produce(work,out,previews):
    anim=Animation(work)
    engine=Metal(work,ss=2)
    text=Overlay(anim.wires)
    if previews:
        from PIL import Image
        for item in previews:
            key,local=item.split(':')
            shot=next(sh for sh in anim.shots if sh.key==key)
            t=float(local)
            assert 0<=t<shot.n/FPS
            scene=anim.assembly(shot,t)
            raw=engine.draw(scene,text.draw(shot,t,scene))
            frame=Image.frombytes('RGBA',(WIDTH,HEIGHT),bytes(raw))
            frame.save(work/(key+'-'+local+'.png'),compress_level=2)
        return
    meta=work/'chapters.txt'
    chapters(meta,anim.shots)
    started=time.monotonic()
    total=sum(sh.n for sh in anim.shots)
    # Pipe full-resolution raw frames directly to the encoder. Only move the
    # finished file into the documentation once the entire encode succeeds.
    tmp=work/'movie.mp4'
    args=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgba',
          '-video_size',f'{WIDTH}x{HEIGHT}','-framerate',str(FPS),'-i','pipe:0','-f','ffmetadata',
          '-i',meta,'-map','0:v:0','-map_chapters','1','-map_metadata','1','-an',
          '-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
          '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
          '-c:v','libx264','-threads','6','-preset','veryfast','-crf','19',
          '-g',str(FPS*2),'-force_key_frames','chapters','-movflags','+faststart',tmp]
    frame=0
    with subprocess.Popen(args,stdin=subprocess.PIPE) as proc:
        with proc.stdin as sink:
            for shot in anim.shots:
                for f in range(shot.n):
                    t=f/FPS
                    scene=anim.assembly(shot,t)
                    raw=engine.draw(scene,text.draw(shot,t,scene))
                    sink.write(raw)
                    frame+=1
                elapsed=time.monotonic()-started
                print(f'{frame:4}/{total}  {elapsed:5.1f}s  {frame/elapsed:4.1f} fps  {shot.name}',flush=True)
        if proc.wait(): raise subprocess.CalledProcessError(proc.returncode,args)
    out.parent.mkdir(exist_ok=True,parents=True)
    shutil.move(tmp,out)
    print(out,flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=DEST)
    parser.add_argument('--work',type=Path,help='Keep scene cache and previews in this directory.')
    parser.add_argument('--reuse',action='store_true',help='Use an existing mesh and Metal library.')
    parser.add_argument('--preview',nargs='+',metavar='SHOT:SECONDS')
    args=parser.parse_args()
    if (args.reuse or args.preview) and not args.work:
        parser.error('--work is required for cached renders and previews')
    with contextlib.ExitStack() as stack:
        work=(args.work or Path(stack.enter_context(tempfile.TemporaryDirectory()))).resolve()
        if not args.reuse: prepare(work)
        produce(work,args.output,args.preview)

if __name__=='__main__':
    main()
