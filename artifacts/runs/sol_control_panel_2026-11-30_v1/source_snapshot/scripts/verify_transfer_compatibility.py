"""Replay all old transfer decisions to verify default prompts did not change."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.codex_model import PrefixReplayModel
from src.information_transfer import TransferStub,simulate
from src.experiment import dump


def main():
    checks=[]
    for name in ('information_bonsai_2026-11-30_v1','information_luna_2026-11-30_v2','information_astra_2026-11-30_v2'):
        for condition in ('silent','rotating'):
            path=ROOT/'artifacts/runs'/name/(condition+'.json')
            old=json.loads(path.read_text(encoding='utf-8'));fresh=TransferStub(max_calls=0)
            model=PrefixReplayModel(fresh,old['calls'])
            current=simulate(model,communication=condition=='rotating')
            if current['actions']!=old['actions'] or fresh.calls:raise ValueError('Historical default changed')
            checks.append({'file':path.relative_to(ROOT).as_posix(),'matched_user_prompts':len(model.calls),'new_inference_calls':0})
    output={'scope':'New holder/horizon parameters retain all 96 old user prompts byte-for-byte under defaults.',
        'checks':checks,'matched_prompts':sum(c['matched_user_prompts'] for c in checks),'new_inference_calls':0}
    dump(ROOT/'artifacts/setup/transfer_robustness_backward_compatibility_2026-11-30.json',output)
    print(json.dumps({'matched_prompts':output['matched_prompts'],'new_inference_calls':0}))


if __name__=='__main__':main()
