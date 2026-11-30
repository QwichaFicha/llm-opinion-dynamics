"""Offline paired-response viewer. Every branch starts from the same frozen state."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.peer_controls import state_from_prompt,MODES


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,nargs='+',required=True)
    parser.add_argument('--analysis',type=Path,required=True)
    args=parser.parse_args();models={}
    summary=json.loads(args.analysis.read_text(encoding='utf-8'))
    for folder in args.input:
        protocol=json.loads((folder/'protocol.json').read_text(encoding='utf-8'))
        run=json.loads((folder/'results.json').read_text(encoding='utf-8'))
        if run['status']!='ok' or len(run['results'])!=60:raise ValueError('Only complete planned pilots can be shown')
        key=protocol['backend'];blocks={}
        for row in run['results']:
            block_key=f'r{row["round"]}_a{row["agent"]}'
            call=run['calls'][row['call_index']];state=state_from_prompt(call['prompt'])
            invariant={k:v for k,v in state.items() if k!='current_partner_statement'}
            block=blocks.setdefault(block_key,{'state':invariant,'modes':{},'hashes':[]})
            if block['state']!=invariant:raise ValueError('Intervention changes non-peer state')
            block['hashes'].append(row['invariant_state_sha256'])
            block['modes'][row['mode']]={'action':row['action'],'peer':state['current_partner_statement'],
                'delivery':row['delivery'],'checks':row['checks']}
        for block in blocks.values():
            if set(block['modes'])!=set(MODES) or len(set(block.pop('hashes')))!=1:raise ValueError('Incomplete matched block')
        models[key]={'blocks':blocks,'by_mode':next(s['by_mode'] for s in summary['studies'] if s['backend']==key)}
    payload=json.dumps({'models':models},ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    template=(ROOT/'demo/peer_controls.template.html').read_text(encoding='utf-8')
    if template.count('__PEER_DATA__')!=1:raise ValueError('Expected one data placeholder')
    (ROOT/'demo/peer_controls.html').write_text(template.replace('__PEER_DATA__',payload),encoding='utf-8')
    print(json.dumps({'routes':len(models),'matched_blocks_per_route':12,'new_model_calls':0}))


if __name__=='__main__':main()
