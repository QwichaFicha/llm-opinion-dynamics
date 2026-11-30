"""Bounded matched-state peer-control pilot; one provider per process."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.deliberation import EvidenceStub,SYSTEM
from src.models import TracedModel
from src.codex_model import CodexModel
from src.peer_controls import plan,run_case,validate_source
from src.experiment import dump
from run_deliberation import configure_gateway


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend',choices=['stub','bonsai','codex'],default='stub')
    parser.add_argument('--source',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--seed',type=int,default=3030)
    args=parser.parse_args();out=args.output.resolve()
    if out.exists():raise FileExistsError('Choose a new output folder')
    source=args.source or ROOT/f'artifacts/runs/deliberation_{"luna" if args.backend=="codex" else "bonsai"}_2026-11-25_v1/rotating_text.json'
    source=source.resolve();frozen=json.loads(source.read_text(encoding='utf-8'));validate_source(frozen)
    cases=plan(args.seed);provider={'name':'deterministic evidence stub','external_calls':0}
    if args.backend=='bonsai':
        provider=configure_gateway(ROOT/'.env')
        if provider['model']!='bonsai2-27b' or provider['base_url'].rstrip('/')!='https://ftii.llm.actcognitive.org/v1':
            raise ValueError('Unexpected endpoint/model')
        model=TracedModel('live',len(cases),system_message=SYSTEM)
    elif args.backend=='codex':
        model=CodexModel(len(cases));provider={'requested_model':model.model,'route':'Codex CLI',
            'sampling_note':'Codex outer instructions, sampling and internal retries are not controlled by this pilot.'}
    else:model=EvidenceStub(len(cases))
    out.mkdir(parents=True)
    hashes={}
    for folder in ('src','tests'):
        for path in (ROOT/folder).glob('*.py'):
            target=out/'source_snapshot'/folder/path.name;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(path,target);hashes[path.relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    for name in ('run_peer_controls.py','run_deliberation.py'):
        path=ROOT/'scripts'/name;target=out/'source_snapshot/scripts'/name;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(path,target);hashes[path.relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    protocol={'created_utc':datetime.now(timezone.utc).isoformat(),'backend':args.backend,'provider':provider,
        'source':source.relative_to(ROOT).as_posix(),'source_run_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
        'source_sha256':hashes,'plan':cases,'invocation_cap':len(cases),'order_seed':args.seed,
        'scope':'Matched one-step counterfactual responses at rounds 2 and 4, all six agents. Frozen prefixes are replayed without new inference. Not new closed-loop group trajectories.',
        'held_constant':'Within each agent/round: profile, current opinion, own argument history, official evidence, action schema and provider route.',
        'shuffled':'Permute text contents bijectively while retaining rotating sender labels. No self text or original sender text. Text donor is recorded only in audit metadata. This is deliberately synthetic attribution.',
        'repeat':'rotating and rotating_repeat have byte-identical user prompts; duplicate baseline diagnoses generation variability.',
        'hypotheses':['Does removing a peer statement alter the response relative to duplicate-baseline variability?',
            'Does sender/partner or permuted text alter opinion or argument?',
            'Do factual or argument errors persist across interventions?'],
        'limits':'60 invocations maximum per provider; no application retries. A CLI invocation may include internal retries.',
        'interpretation':'One profile permutation and two decision states per participant; dependent paired observations. No significance test or pure ranking of models.'}
    dump(out/'protocol.json',protocol)
    results=[];status='ok';error=None
    for case in cases:
        try:results.append(run_case(frozen,case,model,args.seed))
        except Exception as exc:status='error';error={'case':case['id'],'type':type(exc).__name__}
        dump(out/'checkpoint.json',{'status':status,'results':results,'calls':model.calls,'error':error})
        if len(model.calls)%10==0 or status!='ok':
            print(json.dumps({'event':'progress','backend':args.backend,'calls':len(model.calls),'completed':len(results),'status':status}),flush=True)
        if status!='ok':break
    dump(out/'results.json',{'status':status,'error':error,'results':results,'calls':model.calls,
        'finished_utc':datetime.now(timezone.utc).isoformat()})
    print(json.dumps({'event':'complete','status':status,'calls':len(model.calls),'completed':len(results)}),flush=True)
    if status!='ok':raise SystemExit(1)


if __name__=='__main__':main()
