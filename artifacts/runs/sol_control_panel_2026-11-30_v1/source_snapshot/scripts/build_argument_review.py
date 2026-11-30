"""Balanced model-hidden review package of historical responses; no inference."""
import argparse
import json
from pathlib import Path
import random
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.argument_review import RUBRIC,digest
from src.deliberation import BASE_FACTS,EVENTS,current_beliefs
from src.experiment import dump


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve()
    if out.exists():raise FileExistsError('Choose a new review folder')
    pool=[]
    for backend in ('bonsai','luna'):
        source=ROOT/f'artifacts/runs/deliberation_{backend}_2026-11-25_v1/rotating_text.json'
        run=json.loads(source.read_text(encoding='utf-8'))
        for t in (3,4):
            for i in range(6):
                records=[{k:v for k,v in f.items() if k!='updates'} for f in BASE_FACTS+EVENTS[:t]]
                case={'profile':run['profiles'][i],'round':t,
                    'current_opinion_before_action':run['actions'][t-1][i]['opinion'],
                    'official_records':records,'expected_beliefs':current_beliefs(BASE_FACTS+EVENTS[:t]),
                    'own_history':[{'round':r,**run['actions'][r][i]} for r in range(t)],
                    'peer_messages':[e for e in run['events'] if e['kind']=='peer' and e['round']==t and e['recipient']==i],
                    'action':run['actions'][t][i]}
                pool.append((case,{'backend':backend,'source':source.relative_to(ROOT).as_posix(),'round':t,'agent':i}))
    random.Random(1130).shuffle(pool);cases=[];key={}
    for n,(case,origin) in enumerate(pool,1):
        case={'id':f'case_{n:03d}',**case};cases.append(case);key[case['id']]=origin
    dataset={'version':2,'date':'2026-11-30','selection':'All six profiles, rounds 3 and 4, two preserved routes: 24 items, no cherry-picking by errors.',
        'dataset_sha256':digest(cases),'rubric':RUBRIC,'cases':cases,
        'blinding_note':'Model names and file origins are absent from the review UI. Recognition from style is still possible. Key is a separate file; do not give it to raters.'}
    out.mkdir(parents=True);dump(out/'blind_cases.json',dataset);dump(out/'unblinding_key.json',{'dataset_sha256':dataset['dataset_sha256'],'key':key})
    template=(ROOT/'demo/argument_review.template.html').read_text(encoding='utf-8')
    payload=json.dumps(dataset,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    if template.count('__REVIEW_DATA__')!=1:raise ValueError('Expected one data placeholder')
    (out/'review.html').write_text(template.replace('__REVIEW_DATA__',payload),encoding='utf-8')
    dump(out/'ratings_template.json',{'dataset_sha256':dataset['dataset_sha256'],'reviewer':'replace-with-alias',
        'method':'independent manual review, only if actually completed by a separate reviewer',
        'ratings':[]})
    print(json.dumps({'items':len(cases),'dataset_sha256':dataset['dataset_sha256'],'new_model_calls':0}))


if __name__=='__main__':main()
