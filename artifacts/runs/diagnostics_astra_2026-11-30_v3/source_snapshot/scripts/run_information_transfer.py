"""Bounded information diffusion: 16 calls per condition, one provider per process."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.information_transfer import SCHEMA,SYSTEM,TransferStub,simulate
from src.models import TracedModel
from src.codex_model import CodexModel,PrefixReplayModel
from src.experiment import dump
from run_deliberation import configure_gateway


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--backend',choices=['stub','bonsai','codex','compare-api'],default='stub')
    p.add_argument('--codex-model',default='gpt-6-luna');p.add_argument('--env-file',type=Path)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--cost',type=int,default=144)
    p.add_argument('--seed',type=int,default=713)
    p.add_argument('--resume',type=Path,help='Parent interrupted folder; replay successful prefixes into a NEW output folder')
    args=p.parse_args();out=args.output.resolve()
    if out.exists():raise FileExistsError('Choose a new output directory')
    provider={'route':'stub','external_calls':0}
    if args.backend in ('bonsai','compare-api'):
        selected=args.env_file or ROOT/('.env.compare' if args.backend=='compare-api' else '.env')
        provider=configure_gateway(selected)
        if args.backend=='bonsai' and (provider['model']!='bonsai2-27b' or provider['base_url'].rstrip('/')!='https://ftii.llm.actcognitive.org/v1'):
            raise ValueError('Unexpected bonsai endpoint/model')
        # Reasoning models can consume output budget before producing visible JSON.
        if args.backend=='compare-api':
            os.environ['LLM_MAX_TOKENS']='2400';provider['max_tokens']=2400
        provider['route']='direct chat completions'
    elif args.backend=='codex':provider={'route':'Codex CLI','requested_model':args.codex_model,
        'limitations':'Outer instructions, sampling, internal retry count and exact served model are not controlled/attested.'}
    parent=None;prefixes={}
    if args.resume:
        if args.backend!='codex':raise ValueError('Resume currently supported only for Codex')
        parent=args.resume.resolve();old=json.loads((parent/'protocol.json').read_text(encoding='utf-8'))
        if (old['backend'],old['private_cost'],old['seed'],old['schema'],old['provider'].get('requested_model'))!=(args.backend,args.cost,args.seed,SCHEMA,args.codex_model):
            raise ValueError('Resume protocol/provider mismatch')
        for name in ('silent','rotating'):
            for suffix in ('.json','.checkpoint.json'):
                path=parent/(name+suffix)
                if path.exists():
                    prefixes[name]=json.loads(path.read_text(encoding='utf-8'))['calls'];break
    order=[False,True];random.Random(args.seed).shuffle(order)
    out.mkdir(parents=True);hashes={}
    paths=list((ROOT/'src').glob('*.py'))+list((ROOT/'tests').glob('*.py'))+[Path(__file__).resolve(),ROOT/'scripts/run_deliberation.py']
    for path in paths:
        relative=path.relative_to(ROOT);target=out/'source_snapshot'/relative;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(path,target);hashes[relative.as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    dump(out/'protocol.json',{'created_utc':datetime.now(timezone.utc).isoformat(),'backend':args.backend,'provider':provider,
        'schema':SCHEMA,'private_cost':args.cost,'seed':args.seed,'condition_order':order,'invocation_cap':32-sum(map(len,prefixes.values())),
        'resume_parent':parent.relative_to(ROOT).as_posix() if parent else None,
        'resume_parent_protocol_sha256':hashlib.sha256((parent/'protocol.json').read_bytes()).hexdigest() if parent else None,
        'replayed_successful_calls':sum(map(len,prefixes.values())),'source_sha256':hashes,
        'design':'Four agents, rounds 0..3, all six distinct pairs once. Only agent 0 receives the private cost bulletin. Only previous public text travels; action fields and ground truth are never delivered to peers. Own observations persist. Silent control has same profiles, bulletin and ticks, no peer messages.',
        'metrics':'Correct numeric cost, official/peer/unknown source, citation scope, public numeric mention, opinion. Numeric mention is lexical, not semantic validation.',
        'limitations':'One cost, profile assignment and schedule; no independent human labels or statistical ranking. Each route generates its own messages. Silent-vs-communication is a closed-loop intervention, not matched downstream prompts. No forced opinion change or application retries.'})
    total=0;completed=[]
    for communication in order:
        name='rotating' if communication else 'silent'
        if args.backend=='stub':model=TransferStub(16)
        elif args.backend=='codex':
            fresh=CodexModel(16-len(prefixes.get(name,[])),args.codex_model,schema=SCHEMA,system_message=SYSTEM)
            model=PrefixReplayModel(fresh,prefixes[name]) if name in prefixes else fresh
        else:model=TracedModel('live',16,system_message=SYSTEM)
        def progress(rows,calls):
            dump(out/(name+'.checkpoint.json'),{'rows':rows,'calls':calls})
            print(json.dumps({'condition':name,'completed':len(rows),'status':'running'}),flush=True)
        try:result=simulate(model,communication=communication,cost=args.cost,seed=args.seed,progress=progress)
        except Exception as exc:
            dump(out/(name+'.error.json'),{'status':'error','error_type':type(exc).__name__,'calls':model.calls})
            print(json.dumps({'condition':name,'status':'error','error_type':type(exc).__name__}),flush=True)
            raise SystemExit(1)
        dump(out/(name+'.json'),result);total+=len(model.calls);completed.append(name)
    replayed=sum(map(len,prefixes.values()))
    dump(out/'execution.json',{'status':'ok','calls':total,'new_invocations':total-replayed,'replayed_from_parent':replayed,'completed':completed,'finished_utc':datetime.now(timezone.utc).isoformat()})
    print(json.dumps({'status':'ok','calls':total}),flush=True)


if __name__=='__main__':main()
