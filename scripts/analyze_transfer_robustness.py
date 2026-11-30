"""Descriptive contrasts from the frozen repeated price/informant design."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import statistics
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.experiment import dump
from src.information_transfer import mentions_cost
from src.transfer_robustness import plan,validate_result
from analyze_deliberation import usage


def read(path):return json.loads(path.read_text(encoding='utf-8'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def describe(raw,case):
    validate_result(raw,case);cost=case['cost'];holder=case['holder'];rows=raw['rows']
    unknown_citations=0;unsubstantiated=0;official_without_bulletin=0
    for row,call in zip(rows,raw['calls']):
        if (row['agent'],row['round'])!=(call['agent'],call['round']):raise ValueError('Call/context mismatch')
        if call.get('status')!='ok':raise ValueError('Failed call in completed result')
        if call.get('prompt_sha256',sha_text(call['prompt']))!=sha_text(call['prompt']):raise ValueError('Prompt digest mismatch')
        records=row['received'];ids={r['id'] for r in records if 'id' in r}
        owns=any(r.get('id')=='PRIVATE_COST' for r in records)
        if owns!=(row['agent']==holder):raise ValueError('Private bulletin visibility mismatch')
        for peer in (r for r in records if r['kind']=='peer'):
            if peer['round']>row['round'] or peer['message']!=raw['actions'][peer['round']-1][peer['sender']]['message']:
                raise ValueError('Peer text not from previous-round snapshot')
        if not case['communication'] and any(r['kind']=='peer' for r in records):raise ValueError('Silent control has peers')
        action=row['action'];reported=action['digital_cost']
        unknown_citations+=bool(set(action['evidence_ids'])-ids)
        official_without_bulletin+=action['cost_source']=='official' and not owns
        if reported is not None and not owns:
            # Lexical source-support diagnostic, not a semantic hallucination verdict.
            unsubstantiated+=not any(r['kind']=='peer' and mentions_cost(r['message'],reported) for r in records)
    first=raw['actions'][0];last=raw['actions'][-1]
    return {'case':case,'rounds':[{
        'round':t,'correct_cost_agents':sum(a['digital_cost']==cost for a in raw['actions'][t]),
        'public_cost_mentions':sum(mentions_cost(a['message'],cost) for a in raw['actions'][t]),
        'opinions':[a['opinion'] for a in raw['actions'][t]]} for t in range(case['rounds']+1)],
        'initial_opinions':[a['opinion'] for a in first],'final_opinions':[a['opinion'] for a in last],
        'opinion_changes':[b['opinion']-a['opinion'] for a,b in zip(first,last)],
        'initial_prompt_sha256':[sha_text(c['prompt']) for c in raw['calls'][:4]],
        'unknown_citation_cases':unknown_citations,'official_source_without_bulletin':official_without_bulletin,
        'numeric_answer_without_lexically_matching_peer_report':unsubstantiated}


def sha_text(text):return hashlib.sha256(text.encode('utf-8')).hexdigest()


def analyze(folder,partial=False):
    protocol=read(folder/'protocol.json');execution=read(folder/'execution.json')
    if protocol['plan']!=plan():raise ValueError('Unexpected study plan')
    if not partial and (execution['status']!='ok' or len(execution['completed'])!=9):raise ValueError('Incomplete series')
    for name,expected in protocol['source_sha256'].items():
        if sha(folder/'source_snapshot'/name)!=expected:raise ValueError('Source snapshot changed')
    result={'folder':folder.relative_to(ROOT).as_posix(),'backend':protocol['backend'],'provider':protocol['provider'],
        'status':execution['status'],'cases':{},'price_contrasts':[],'repeat_comparisons':[],'informant_comparisons':[]}
    raw={};lookup={c['id']:c for c in plan()}
    for item in execution['completed']:
        case=lookup[item['id']];value=read(folder/item['result']);raw[case['id']]=value
        result['cases'][case['id']]={**describe(value,case),'file':item['result'],'sha256':sha(folder/item['result'])}
    def get(price,holder,repeat):return result['cases'].get(f'price{price}_holder{holder}_rep{repeat}')
    for holder in (0,1):
        for repeat in (1,2):
            low=get(44,holder,repeat);high=get(144,holder,repeat)
            if low and high:
                receivers=[i for i in range(4) if i!=holder]
                if any(low['initial_prompt_sha256'][i]!=high['initial_prompt_sha256'][i] for i in receivers):
                    raise ValueError('Price leaked into uninformed initial prompt')
                values=[{'agent':i,'low_change':low['opinion_changes'][i],'high_change':high['opinion_changes'][i],
                         'contrast':low['opinion_changes'][i]-high['opinion_changes'][i]} for i in receivers]
                result['price_contrasts'].append({'holder':holder,'repeat':repeat,'agents':values,
                    'mean_contrast':statistics.mean(v['contrast'] for v in values),
                    'holder_initial_opinion_low_minus_high':low['initial_opinions'][holder]-high['initial_opinions'][holder],
                    'interpretation':'Positive means cheap-vs-expensive favours digital more in the change from initial state; this is not a correctness target.'})
    for price in (44,144):
        for holder in (0,1):
            one=get(price,holder,1);two=get(price,holder,2)
            if one and two:
                if one['initial_prompt_sha256']!=two['initial_prompt_sha256']:raise ValueError('Repeat initial prompts differ')
                result['repeat_comparisons'].append({'cost':price,'holder':holder,
                    'initial_opinion_differences':sum(a!=b for a,b in zip(one['initial_opinions'],two['initial_opinions'])),
                    'final_opinion_differences':sum(a!=b for a,b in zip(one['final_opinions'],two['final_opinions'])),
                    'max_abs_final_opinion_difference':max(abs(a-b) for a,b in zip(one['final_opinions'],two['final_opinions'])),
                    'all_public_messages_identical':all(a['message']==b['message'] for aa,bb in zip(raw[f'price{price}_holder{holder}_rep1']['actions'],raw[f'price{price}_holder{holder}_rep2']['actions']) for a,b in zip(aa,bb)),
                    'final_correct_cost_counts':[one['rounds'][-1]['correct_cost_agents'],two['rounds'][-1]['correct_cost_agents']]})
        for repeat in (1,2):
            library=get(price,0,repeat);student=get(price,1,repeat)
            if library and student:
                if any(library['initial_prompt_sha256'][i]!=student['initial_prompt_sha256'][i] for i in (2,3)):
                    raise ValueError('Informant identity leaked into other agents initial prompt')
                result['informant_comparisons'].append({'cost':price,'repeat':repeat,'always_uninformed_agent_ids':[2,3],
                    'mean_opinion_change_student_minus_librarian_holder':statistics.mean(student['opinion_changes'][i]-library['opinion_changes'][i] for i in (2,3)),
                    'note':'Informant ID, role, route through the network and generated peer texts change together; not isolated sender-label bias.'})
    calls=[];errors=[]
    for attempt in sorted((folder/'cases').glob('*/attempt_*')):
        source=next((attempt/name for name in ('results.json','error.json','checkpoint.json') if (attempt/name).exists()),None)
        if source:
            new=[c for c in read(source)['calls'] if not c.get('replayed_from_parent',False)]
            calls+=new
            if source.name=='error.json':errors.append({'file':source.relative_to(folder).as_posix(),'type':read(source)['error_type']})
    result['new_invocation_attempts']=len(calls) if protocol['backend']!='stub' else 0
    result['successful_new_responses']=sum(c['status']=='ok' for c in calls) if protocol['backend']!='stub' else 0
    result['usage_new_calls']=usage(calls);result['errors']=errors
    latencies=[c['latency_seconds'] for c in calls if c.get('status')=='ok' and 'latency_seconds' in c]
    result['median_seconds_per_new_successful_response']=statistics.median(latencies) if latencies else None
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',action='append',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--partial',action='store_true');args=p.parse_args()
    result={'created_utc':datetime.now(timezone.utc).isoformat(),'scope':'Exploratory repeated price/informant sensitivity, no model ranking or statistical significance test.',
        'analysis_source_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in (Path(__file__).resolve(),ROOT/'src/transfer_robustness.py',ROOT/'src/information_transfer.py')},
        'limits':['Two repetitions per price/informant cell; individual decisions in a trajectory are dependent.',
                  'One fixed role assignment and meeting schedule. Informant identity and role co-vary.',
                  'One additional silent control, not a complete communication/no-communication factorial.',
                  'Codex outer context and generation settings differ from direct API. Lexical metrics do not establish semantic quality.',
                  'No independent human rating of this new series. Opinion change is not required.'],
        'studies':[analyze(folder.resolve(),args.partial) for folder in args.folder]}
    dump(args.output,result)
    for study in result['studies']:
        print(json.dumps({'folder':study['folder'],'status':study['status'],'completed_cases':len(study['cases']),
            'price_contrasts':[round(x['mean_contrast'],3) for x in study['price_contrasts']],
            'new_invocation_attempts':study['new_invocation_attempts']}))


if __name__=='__main__':main()
