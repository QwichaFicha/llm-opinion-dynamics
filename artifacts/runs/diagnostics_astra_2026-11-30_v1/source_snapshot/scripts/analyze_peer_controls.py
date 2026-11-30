"""Within-state intervention contrasts and duplicate-baseline variability."""
import argparse
from difflib import SequenceMatcher
import json
from pathlib import Path
import statistics
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.peer_controls import MODES
from src.experiment import dump
from analyze_deliberation import usage


def analyze(folder):
    data=json.loads((folder/'results.json').read_text(encoding='utf-8'))
    protocol=json.loads((folder/'protocol.json').read_text(encoding='utf-8'))
    rows=data['results'];blocks={}
    for row in rows:blocks.setdefault((row['round'],row['agent']),{})[row['mode']]=row
    contrasts=[]
    for (t,i),cells in blocks.items():
        if set(cells)!=set(MODES):continue
        if len({r['invariant_state_sha256'] for r in cells.values()})!=1:raise ValueError('Unmatched state')
        baseline=cells['rotating'];base=baseline['action']
        repeat=cells['rotating_repeat']
        if data['calls'][baseline['call_index']]['prompt']!=data['calls'][repeat['call_index']]['prompt']:
            raise ValueError('Duplicate baseline prompt differs')
        for mode in MODES:
            if mode=='rotating':continue
            action=cells[mode]['action']
            contrasts.append({'round':t,'agent':i,'mode':mode,
                'opinion_delta':action['opinion']-base['opinion'],
                'opinion_changed':abs(action['opinion']-base['opinion'])>1e-9,
                'public_message_changed':action['message']!=base['message'],
                'whole_action_changed':action!=base,
                'character_similarity':SequenceMatcher(None,base['message'],action['message'],autojunk=False).ratio()})
    by_mode=[]
    for mode in MODES:
        if mode=='rotating':continue
        subset=[c for c in contrasts if c['mode']==mode]
        by_mode.append({'mode':mode,'blocks':len(subset),
            'opinion_changes':sum(c['opinion_changed'] for c in subset),
            'public_message_changes':sum(c['public_message_changed'] for c in subset),
            'whole_action_changes':sum(c['whole_action_changed'] for c in subset),
            'mean_absolute_opinion_delta':statistics.mean(abs(c['opinion_delta']) for c in subset) if subset else None,
            'mean_character_similarity':statistics.mean(c['character_similarity'] for c in subset) if subset else None})
    return {'folder':folder.relative_to(ROOT).as_posix(),'backend':protocol['backend'],'status':data['status'],
        'calls':len(data['calls']),'completed_cases':len(rows),'complete_blocks':sum(set(c)==set(MODES) for c in blocks.values()),
        'usage':usage(data['calls']),'beliefs_correct':sum(r['checks']['beliefs_correct'] for r in rows),
        'unknown_citation_cases':sum(bool(r['checks']['unknown_citations']) for r in rows),
        'verbatim_own_repeats':sum(r['checks']['verbatim_previous_own_message'] for r in rows),
        'verbatim_peer_matches':sum(r['checks']['verbatim_received_peer_message'] for r in rows),
        'contrasts':contrasts,'by_mode':by_mode,
        'warning':'Character similarity and changed wording do not establish semantic or social influence. One duplicate per state provides a small variability check, not a significance test.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,nargs='+',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise FileExistsError('Choose a new analysis file')
    result={'date':'2026-11-30','new_model_calls':0,
        'scope':'Matched one-step responses; not closed-loop simulations of the group.',
        'studies':[analyze(p.resolve()) for p in args.input]}
    dump(args.output,result)
    for study in result['studies']:print(json.dumps({k:v for k,v in study.items() if k!='contrasts'},ensure_ascii=True))


if __name__=='__main__':main()
