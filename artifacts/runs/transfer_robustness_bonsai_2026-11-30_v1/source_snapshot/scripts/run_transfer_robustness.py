"""Bounded 9-case series: two prices, two holders, two repeats, one silent check."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.information_transfer import SCHEMA,SYSTEM,TransferStub,simulate
from src.transfer_robustness import plan,validate_result
from src.codex_model import CodexModel,PrefixReplayModel
from src.models import TracedModel
from src.experiment import dump
from run_deliberation import configure_gateway


def read(path):return json.loads(path.read_text(encoding='utf-8'))
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend',choices=['stub','bonsai','codex'],default='stub')
    parser.add_argument('--codex-model',default='gpt-6-luna')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--continue',dest='continue_run',action='store_true',help='Explicit recovery of the existing frozen plan; new attempt for a failed case')
    args=parser.parse_args();out=args.output.resolve();cases=plan()
    provider={'route':'stub','external_calls':0}
    if args.backend=='bonsai':
        provider=configure_gateway(ROOT/'.env')
        if provider['model']!='bonsai2-27b' or provider['base_url'].rstrip('/')!='https://ftii.llm.actcognitive.org/v1':
            raise ValueError('Unexpected bonsai endpoint/model')
        provider['route']='direct chat completions'
    elif args.backend=='codex':provider={'route':'Codex CLI','requested_model':args.codex_model,
        'limitations':'Outer context, sampling and backend retries are uncontrolled; requested model ID is not independent served-version attestation.'}
    if out.exists():
        if not args.continue_run:raise FileExistsError('Choose a new output directory or explicitly continue an interrupted series')
        old=read(out/'protocol.json')
        if old['backend']!=args.backend or old['provider']!=provider or old['plan']!=cases or old['schema']!=SCHEMA:
            raise ValueError('Existing protocol mismatch')
        for name,expected in old['source_sha256'].items():
            if digest(out/'source_snapshot'/name)!=expected or digest(ROOT/name)!=expected:
                raise ValueError('Source changed since series start; choose a new series')
    else:
        if args.continue_run:raise ValueError('No existing series to continue')
        out.mkdir(parents=True);hashes={}
        for folder in ('src','tests','scripts'):
            for source in sorted((ROOT/folder).glob('*.py')):
                relative=source.relative_to(ROOT);target=out/'source_snapshot'/relative
                target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
                hashes[relative.as_posix()]=digest(source)
        dump(out/'protocol.json',{'created_utc':datetime.now(timezone.utc).isoformat(),'backend':args.backend,
            'provider':provider,'schema':SCHEMA,'source_sha256':hashes,'plan':cases,
            'planned_successful_decisions':108,'first_attempt_invocation_cap':108,
            'hypotheses':['Does price change the final opinion and opinion change from initial state?',
                'Does the result persist when the initial informant changes from librarian to student?',
                'How much do two independent generations differ with the same user prompts and schedule?'],
            'design':'Four fixed profiles; initial answer plus two no-repeat meetings. Two prices (44,144), two holders (0,1), two independent complete trajectories per cell. Same meeting seed 713. Additional silent low-price/student-holder case only.',
            'metrics':'Price contrast of within-agent opinion change for initially uninformed agents, lexical spread, reported numeric price, source claims and citations. No forced opinion change.',
            'limits':'One schedule and fixed role assignment, two repetitions, one silent control rather than a control for every cell. Identity and role of initial informant are coupled. No significance testing, independent human rating or pure model ranking. Repetitions are generation repeats, not controlled random seeds.',
            'recovery':'No automatic application retry. Explicit --continue preserves failed attempts, checks source hashes, verifies replay prompts byte-for-byte and only invokes missing decisions.'})
    completed=[];new_invocations=0
    for case in cases:
        case_root=out/'cases'/case['id'];attempts=sorted(case_root.glob('attempt_*'))
        finished=next((p for p in reversed(attempts) if (p/'results.json').exists()),None)
        if finished:
            result=read(finished/'results.json');validate_result(result,case)
            completed.append({'id':case['id'],'result':(finished/'results.json').relative_to(out).as_posix()})
            continue
        prefix=[];parent=attempts[-1] if attempts else None
        if parent and (parent/'checkpoint.json').exists():prefix=read(parent/'checkpoint.json')['calls']
        if parent and not args.continue_run:raise ValueError('Explicit continuation required')
        count=4*(case['rounds']+1)
        if args.backend=='stub':fresh=TransferStub(count-len(prefix))
        elif args.backend=='codex':fresh=CodexModel(count-len(prefix),args.codex_model,schema=SCHEMA,system_message=SYSTEM)
        else:fresh=TracedModel('live',count-len(prefix),system_message=SYSTEM)
        model=PrefixReplayModel(fresh,prefix) if prefix else fresh
        attempt=case_root/f'attempt_{len(attempts)+1:02d}';attempt.mkdir(parents=True)
        dump(attempt/'attempt.json',{'case':case,'created_utc':datetime.now(timezone.utc).isoformat(),
            'new_invocation_cap':count-len(prefix),'parent':parent.relative_to(out).as_posix() if parent else None,
            'parent_checkpoint_sha256':digest(parent/'checkpoint.json') if prefix else None,'replayed_prefix':len(prefix)})
        def progress(rows,calls):
            dump(attempt/'checkpoint.json',{'rows':rows,'calls':calls})
            if len(rows)%4==0:print(json.dumps({'case':case['id'],'completed':len(rows),'new_calls':len(fresh.calls)}),flush=True)
        try:
            result=simulate(model,cost=case['cost'],holder=case['holder'],rounds=case['rounds'],
                            seed=case['seed'],communication=case['communication'],progress=progress)
            validate_result(result,case)
        except Exception as exc:
            dump(attempt/'error.json',{'status':'error','error_type':type(exc).__name__,'calls':model.calls})
            dump(out/'execution.json',{'status':'stopped_on_error','case':case['id'],'completed':completed,
                'new_invocations_this_launch':new_invocations+len(fresh.calls)})
            print(json.dumps({'case':case['id'],'status':'error','error_type':type(exc).__name__}),flush=True)
            raise SystemExit(1)
        dump(attempt/'results.json',result);new_invocations+=len(fresh.calls)
        completed.append({'id':case['id'],'result':(attempt/'results.json').relative_to(out).as_posix()})
        dump(out/'execution.json',{'status':'running','completed':completed,'new_invocations_this_launch':new_invocations})
    dump(out/'execution.json',{'status':'ok','completed':completed,'new_invocations_this_launch':new_invocations,
        'finished_utc':datetime.now(timezone.utc).isoformat()})
    print(json.dumps({'status':'ok','completed_cases':len(completed),'new_invocations_this_launch':new_invocations}),flush=True)


if __name__=='__main__':main()
