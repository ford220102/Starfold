#!/usr/bin/env python3
"""Set edition-specific Polish home-screen names in an unsigned build product."""
import argparse
import plistlib
from pathlib import Path

NAMES={'remote':'Xbox – Gra zdalna','cloud':'Xbox – Granie w chmurze'}


def localize(app, edition):
    p=Path(app)
    if edition not in NAMES or not p.is_dir() or p.is_symlink() or (p/'_CodeSignature').exists():
        raise ValueError('only an unsigned build product can be localized')
    info=plistlib.loads((p/'Info.plist').read_bytes())
    if info.get('StarfoldTVEdition')!=edition or info.get('CFBundleSupportedPlatforms') not in (['AppleTVOS'],['AppleTVSimulator']):
        raise ValueError('unexpected tvOS build edition')
    locale=p/'pl.lproj'
    # Require compiled Polish app resources; do not make a false localization claim.
    if not locale.is_dir() or locale.is_symlink() or not (locale/'Localizable.strings').is_file():
        raise ValueError('compiled Polish strings missing')
    name=locale/'InfoPlist.strings'
    values=plistlib.loads(name.read_bytes()) if name.exists() else {}
    values['CFBundleDisplayName']=NAMES[edition]
    with name.open('wb') as f:plistlib.dump(values,f,fmt=plistlib.FMT_BINARY)
    assert plistlib.loads(name.read_bytes())['CFBundleDisplayName']==NAMES[edition]
    print('POLISH TV DISPLAY NAME PASS',NAMES[edition])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--edition',choices=NAMES,required=True);parser.add_argument('--app',required=True);args=parser.parse_args();localize(args.app,args.edition)
