"""Explicit continuation of interrupted fixed diagnostics into a new folder."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.codex_model import CodexModel,PrefixReplayModel
from src.deliberation import diagnostic_plan,run_diagnostics
from src.experiment import dump


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--parent',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--model',required=True);args=p.parse_args()
    parent=args.parent.resolve();out=args.output.resolve()
    if out.exists():raise FileExistsError('Choose a new output directory')
    old=json.loads((parent/'protocol.json').read_text(encoding='utf-8'))
    if old['backend']!='codex' or old['provider']['requested_model']!=args.model or old['diagnostics']!=diagnostic_plan():
        raise ValueError('Diagnostic protocol mismatch')
    checkpoint=json.loads((parent/'diagnostics.checkpoint.json').read_text(encoding='utf-8'))
    prefix=checkpoint['calls']
    if len(prefix)>=len(diagnostic_plan()):raise ValueError('Parent diagnostics already complete')
    out.mkdir(parents=True);hashes={}
    for folder in ('src','tests','scripts'):
        for path in (ROOT/folder).glob('*.py'):
            relative=path.relative_to(ROOT);target=out/'source_snapshot'/relative;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(path,target);hashes[relative.as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    dump(out/'protocol.json',{**old,'created_utc':datetime.now(timezone.utc).isoformat(),
        'resume_parent':parent.relative_to(ROOT).as_posix(),'resume_parent_protocol_sha256':hashlib.sha256((parent/'protocol.json').read_bytes()).hexdigest(),
        'replayed_successful_calls':len(prefix),'invocation_cap':24-len(prefix),'source_sha256':hashes,'plan':[]})
    fresh=CodexModel(24-len(prefix),args.model);model=PrefixReplayModel(fresh,prefix)
    def progress(data):
        dump(out/'diagnostics.checkpoint.json',data)
        print(json.dumps({'completed':len(data['completed']),'new_invocations':len(fresh.calls)}),flush=True)
    try:result=run_diagnostics(model,progress)
    except Exception as exc:
        dump(out/'diagnostics.json',{'status':'error','error_type':type(exc).__name__,'calls':model.calls})
        raise SystemExit('Continuation failed; traces preserved')
    dump(out/'diagnostics.json',result)
    dump(out/'execution.json',{'status':'ok','calls':len(model.calls),'new_invocations':len(fresh.calls),'replayed_from_parent':len(prefix)})


if __name__=='__main__':main()
