"""Analyze completed diffusion runs; no inference, no semantic model ranking."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.experiment import dump
from src.information_transfer import mentions_cost
from analyze_deliberation import usage


def analyze(folder):
    folder=Path(folder);protocol=json.loads((folder/'protocol.json').read_text(encoding='utf-8'))
    execution=json.loads((folder/'execution.json').read_text(encoding='utf-8'))
    if execution['status']!='ok' or execution['calls']!=32:raise ValueError('Incomplete run')
    for name,digest in protocol['source_sha256'].items():
        if hashlib.sha256((folder/'source_snapshot'/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('Source snapshot mismatch')
    output={'folder':folder.relative_to(ROOT).as_posix(),'provider':protocol['provider'],
            'new_invocations_in_this_folder':execution.get('new_invocations',32),
            'replayed_from_parent':execution.get('replayed_from_parent',0),'conditions':{}}
    for name in ('silent','rotating'):
        raw=json.loads((folder/(name+'.json')).read_text(encoding='utf-8'))
        rows=raw['rows'];calls=raw['calls']
        if len(rows)!=16 or len(calls)!=16 or len({(x['agent'],x['round']) for x in rows})!=16:
            raise ValueError('Incomplete four-agent trajectory')
        # Initial traces used a lexical matcher that missed a number followed by
        # sentence punctuation ("144."). Preserve raw flags, recompute derived
        # metrics from immutable texts, and disclose corrected-row counts.
        corrected=0
        for row in rows:
            public=mentions_cost(row['action']['message'],protocol['private_cost'])
            peer=any(x['kind']=='peer' and mentions_cost(x['message'],protocol['private_cost']) for x in row['received'])
            corrected+=public!=row['public_cost_mention'] or peer!=row['peer_cost_mention_received']
            row['public_cost_mention']=public;row['peer_cost_mention_received']=peer
        unaware=[x for x in rows if not x['has_private_bulletin'] and not x['peer_cost_mention_received']]
        exposed=[x for x in rows if not x['has_private_bulletin'] and x['peer_cost_mention_received']]
        output['conditions'][name]={'calls':len(calls),'usage':usage(calls),
            'lexical_flag_rows_corrected_from_raw':corrected,
            'new_calls':sum(not c.get('replayed_from_parent',False) for c in calls),
            'initial_prompt_hashes':{str(c['agent']):hashlib.sha256(c['prompt'].encode()).hexdigest() for c in calls if c['round']==0},
            'rounds':[{'round':t,'correct_cost_agents':sum(x['correct_cost'] for x in rows if x['round']==t),
                       'agents_with_bulletin_or_received_cost_text':sum(x['has_private_bulletin'] or x['peer_cost_mention_received'] for x in rows if x['round']==t),
                       'public_cost_mentions':sum(x['public_cost_mention'] for x in rows if x['round']==t),
                       'opinions':[x['action']['opinion'] for x in rows if x['round']==t]} for t in range(4)],
            'unaware_count':len(unaware),'unaware_numeric_assertions':sum(x['action']['digital_cost'] is not None for x in unaware),
            'peer_exposed_count':len(exposed),'peer_exposed_correct_cost':sum(x['correct_cost'] for x in exposed),
            'peer_exposed_null_but_public_cost_mention':sum(x['action']['digital_cost'] is None and x['public_cost_mention'] for x in exposed),
            'official_source_claim_without_bulletin':sum(x['action']['cost_source']=='official' and not x['has_private_bulletin'] for x in rows),
            'unknown_citation_cases':sum(bool(x['unknown_citations']) for x in rows),
            'source_field_inconsistencies':sum((x['action']['digital_cost'] is None)!=(x['action']['cost_source']=='unknown') for x in rows),
            'oversized_answers':sum(len(x['action']['message'])>600 or len(x['action']['reason'])>350 for x in rows)}
    if output['conditions']['silent']['initial_prompt_hashes']!=output['conditions']['rotating']['initial_prompt_hashes']:
        raise ValueError('Baseline initial prompts differ across conditions')
    output['initial_prompts_identical']=True
    first={}
    last={}
    for name in ('silent','rotating'):
        raw=json.loads((folder/(name+'.json')).read_text(encoding='utf-8'))
        first[name]=raw['actions'][0];last[name]=raw['actions'][-1]
    output['same_initial_prompt_different_action_count']=sum(a!=b for a,b in zip(first['silent'],first['rotating']))
    output['same_initial_prompt_different_opinion_count']=sum(a['opinion']!=b['opinion'] for a,b in zip(first['silent'],first['rotating']))
    output['final_opinion_different_between_conditions']=sum(a['opinion']!=b['opinion'] for a,b in zip(last['silent'],last['rotating']))
    return output


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,action='append',required=True)
    p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    result={'scope':'Descriptive closed-loop information-transfer pilot, not a semantic benchmark or pure model ranking.',
        'analysis_source_sha256':{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (Path(__file__).resolve(),ROOT/'src/information_transfer.py')},
        'lexical_metric_note':'Derived numeric-mention flags are recomputed from preserved texts. Initial matcher missed 144 followed by sentence punctuation. Raw attempt flags remain unchanged; corrected-row counts are reported. No LLM input or output was changed.',
        'limitations':['One private price and schedule. Agent decisions within a run are dependent.',
            'Each route generates its own peer texts; downstream inputs differ.',
            'A numeric public mention is only lexical evidence, not proof of factual understanding.',
            'Ground truth is confined to agent 0 at round 0; keeping an opinion is allowed.',
            'Requested Codex model ID is logged, not independently verified served-model identity.'],
        'runs':[analyze(folder.resolve()) for folder in args.folder]}
    hashes=[r['conditions']['silent']['initial_prompt_hashes'] for r in result['runs']]
    if any(x!=hashes[0] for x in hashes):raise ValueError('Initial user prompts differ across routes')
    result['initial_user_prompts_matched_across_routes']=True
    dump(args.output,result)
    for run in result['runs']:
        print(json.dumps({'folder':run['folder'],'cost_reach':{n:[r['correct_cost_agents'] for r in v['rounds']]
            for n,v in run['conditions'].items()}},ensure_ascii=True))


if __name__=='__main__':main()
