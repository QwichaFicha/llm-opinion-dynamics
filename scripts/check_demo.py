"""Optional Chrome + Node 22+ check of the network-free replay."""
import argparse
from pathlib import Path
import shutil
import subprocess

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--chrome', default=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
    parser.add_argument('--node', default=shutil.which('node'))
    parser.add_argument('--discussion',action='store_true',help='Check the v2 changing-partner replay')
    parser.add_argument('--review',help='Check a standalone model-hidden review HTML file')
    parser.add_argument('--peer-controls',action='store_true',help='Check the matched-state peer-control viewer')
    parser.add_argument('--information',action='store_true',help='Check the information-transfer viewer')
    args = parser.parse_args()
    if not args.node:
        raise SystemExit('Install Node 22+ or pass --node')
    if not Path(args.chrome).is_file():
        raise SystemExit('Pass an installed Chrome/Chromium path with --chrome')
    if sum(bool(x) for x in (args.discussion,args.review,args.peer_controls,args.information))>1:parser.error('Choose one page kind')
    suffix=['information'] if args.information else (['review',args.review] if args.review else (['peer-controls'] if args.peer_controls else (['discussion'] if args.discussion else [])))
    raise SystemExit(subprocess.call([args.node, str(Path(__file__).with_suffix('.mjs')), args.chrome]+suffix))
