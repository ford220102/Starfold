#!/usr/bin/env python3
"""Convert original Blender layer renders to Apple TV safe-area PNG sizes."""
from pathlib import Path
from PIL import Image
import sys
ROOT=Path(__file__).resolve().parents[1]

def pack(render_dir):
    for edition in ('remote','cloud'):
        for name in ('Body','Keys'):
            render=Image.open(render_dir/f'{edition}-{name}.png').convert('RGBA')
            if render.size!=(1280,768) or render.getchannel('A').getextrema()[0]!=0 or not render.getbbox():
                raise ValueError('invalid transparent Blender layer')
            render=render.resize((1050,630),Image.Resampling.LANCZOS)
            safe=Image.new('RGBA',(1280,768),(0,0,0,0));safe.alpha_composite(render,(115,69))
            for kind,n,out_size in (('Large',1,(1280,768)),('Small',1,(400,240)),('Small',2,(800,480))):
                p=ROOT/'Configuration'/'TVIcons'/edition/kind/name/f'image-{n}.png'
                safe.resize(out_size,Image.Resampling.LANCZOS).save(p,optimize=True)
    print('Packed 12 true 3D layer outputs (2 editions, 3 sizes)')

if __name__=='__main__':pack(Path(sys.argv[1]))
