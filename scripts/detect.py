"""Save editable writing regions for a local background."""
import argparse
import json
import os
from pathlib import Path
from background import load_background, suggest

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('background',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    with load_background(args.background) as doc:
        regions = [dict(zone,text='') for page in doc for zone in suggest(page)]
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x',encoding='utf8') as dst:
        json.dump(dict(background=os.path.relpath(args.background,args.output.parent),
                       regions=regions),dst,ensure_ascii=False,indent=2)
