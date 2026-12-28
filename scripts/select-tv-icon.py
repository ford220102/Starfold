#!/usr/bin/env python3
"""Select committed edition-specific art in a disposable Xcode checkout.

Retain the upstream catalog structure, icon name and top shelf resources. The
build does not depend on Pillow or downloading icon assets.
"""
import argparse
import hashlib
from pathlib import Path
import shutil
import struct

ROOT = Path(__file__).resolve().parents[1]
LAYERS = ('Back', 'Bands', 'Body', 'Keys')
SIZES = (('Large', 'image-1.png', (1280,768)), ('Small','image-1.png',(400,240)), ('Small','image-2.png',(800,480)))


def select(edition):
    if edition not in ('remote','cloud'):
        raise ValueError('expected remote or cloud edition')
    source=ROOT/'Configuration'/'TVIcons'/edition
    target=ROOT/'StarfoldTV'/'Resources'/'Assets.xcassets'/'TVBrand.brandassets'
    expected=[]
    for kind,name,size in SIZES:
        for layer in LAYERS:
            src=source/kind/layer/name
            dst=target/(kind+'.imagestack')/(layer+'.imagestacklayer')/'Content.imageset'/name
            raw=src.read_bytes()
            if raw[:8]!=b'\x89PNG\r\n\x1a\n' or raw[12:16]!=b'IHDR' or struct.unpack('>II',raw[16:24])!=size or raw[25]!=6:
                raise ValueError(f'wrong RGBA PNG: {src}')
            if not dst.is_file() or dst.is_symlink():
                raise ValueError(f'catalog layer missing: {dst}')
            expected.append((src,dst,hashlib.sha256(raw).hexdigest()))
    if {str(p.relative_to(source)) for p in source.rglob('*.png')} != {str(p.relative_to(source)) for p,_,_ in expected}:
        raise ValueError('unexpected edition layers')
    for src,dst,digest in expected:
        shutil.copyfile(src,dst)
        if hashlib.sha256(dst.read_bytes()).hexdigest()!=digest:
            raise ValueError('edition icon copy mismatch')
    manifest=hashlib.sha256(''.join(f'{src.relative_to(source)}:{h}\n' for src,_,h in expected).encode()).hexdigest()
    print(f'TV ICON ART PASS {edition} {len(expected)} layers SHA256 {manifest}')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--edition',choices=('remote','cloud'),required=True)
    select(parser.parse_args().edition)
