"""Standalone paired-trajectory viewer from completed robustness-series data."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.information_transfer import mentions_cost


def main():
    summary=json.loads((ROOT/'artifacts/analysis/transfer_robustness_summary_2026-11-30.json').read_text(encoding='utf-8'))
    models=[]
    for study in summary['studies']:
        if study['status']!='ok' or len(study['cases'])!=9:raise ValueError('Need complete series')
        runs={}
        for name,row in study['cases'].items():
            raw=json.loads((ROOT/study['folder']/row['file']).read_text(encoding='utf-8'));raw.pop('calls',None)
            for observation in raw['rows']:
                observation['price_memory']=[record for record in observation['received']
                    if record.get('id')=='PRIVATE_COST' or
                    (record['kind']=='peer' and record['round']<observation['round'] and mentions_cost(record['message'],raw['private_cost']))]
            runs[name]=raw
        provider=study['provider'];model=provider.get('model',provider.get('requested_model'))
        models.append({'label':'Bonsai / API' if study['backend']=='bonsai' else 'Luna / Codex',
            'provider':model+' · '+provider['route'],'runs':runs,'summary':study})
    if len(models)!=2:raise ValueError('Need both real model routes')
    data=json.dumps({'models':models},ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('&','\\u0026')
    template=(ROOT/'demo/transfer_robustness.template.html').read_text(encoding='utf-8')
    (ROOT/'demo/transfer_robustness.html').write_text(template.replace('__DATA__',data),encoding='utf-8')
    print('Built demo/transfer_robustness.html')


if __name__=='__main__':main()
