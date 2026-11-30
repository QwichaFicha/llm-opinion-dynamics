"""Build a standalone, read-only viewer of actual diffusion traces."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    summary=json.loads((ROOT/'artifacts/analysis/information_transfer_summary_2026-11-30.json').read_text(encoding='utf-8'))
    runs=[]
    labels={'bonsai2-27b':'Bonsai / API','gpt-6-luna':'Luna / Codex','gpt-6.2-astra':'Astra / Codex'}
    for item in summary['runs']:
        folder=ROOT/item['folder'];provider=item['provider'];model=provider.get('requested_model',provider.get('model'))
        runs.append({'label':labels[model],'provider':model+' · '+provider['route'],'summary':item,
            'conditions':{n:json.loads((folder/(n+'.json')).read_text(encoding='utf-8')) for n in ('silent','rotating')}})
    # Strip duplicate full prompts from the downloadable viewer; keep real actions and observations.
    for run in runs:
        for raw in run['conditions'].values():raw.pop('calls',None)
    data=json.dumps({'runs':runs},ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('&','\\u0026')
    template=(ROOT/'demo/information_transfer.template.html').read_text(encoding='utf-8')
    (ROOT/'demo/information_transfer.html').write_text(template.replace('__DATA__',data),encoding='utf-8')
    print('Built demo/information_transfer.html')


if __name__=='__main__':main()
