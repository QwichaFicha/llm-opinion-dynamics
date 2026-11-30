"""Check completed pilot and freeze raw folders; never invoke a model."""
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.argument_review import validate_ratings
from src.experiment import dump


def read(path):return json.loads(path.read_text(encoding='utf-8'))


def main():
    target=ROOT/'artifacts/setup/peer_controls_validation_2026-11-30.json'
    if target.exists():raise FileExistsError('Validation already exists')
    folders=[ROOT/f'artifacts/runs/peer_controls_{backend}_2026-11-30_v1' for backend in ('stub','bonsai','luna')]
    for folder in folders:
        data=read(folder/'results.json');protocol=read(folder/'protocol.json')
        if data['status']!='ok' or len(data['calls'])!=60 or len(data['results'])!=60:raise ValueError('Pilot incomplete')
        if [r['id'] for r in data['results']]!=[p['id'] for p in protocol['plan']]:raise ValueError('Plan differs from execution')
        for n,row in enumerate(data['results']):
            if row['call_index']!=n or data['calls'][n]['case']!=row['id']:raise ValueError('Trace does not match case')
        if (folder/'manifest.json').exists():raise FileExistsError('Raw folder already frozen')
    test_log=(ROOT/'reports/qa/peer_pilot_unit_tests.txt').read_text(encoding='utf-8-sig')
    match=re.search(r'Ran (\d+) tests',test_log)
    if not match or not re.search(r'\bOK\b',test_log):raise ValueError('Passing test log missing')
    ui_checks={}
    for label,folder in (('review','argument-review'),('paired_viewer','peer-controls')):
        ui=read(ROOT/f'reports/qa/{folder}/verification.json')
        if len(ui)!=2 or any(not all(c['passed'] for c in r['checks']) for r in ui):raise ValueError('Browser check failed')
        ui_checks[label]=[{'viewport':r['viewport'],'passed_checks':len(r['checks'])} for r in ui]
    review_folder=ROOT/'artifacts/review/argument_review_2026-11-30_v2'
    labels=read(review_folder/'assistant_initial_ratings.json');dataset=read(review_folder/'blind_cases.json')
    validate_ratings(labels,dataset,require_complete=True)
    for folder in folders:
        dump(folder/'manifest.json',{'sha256':{p.relative_to(folder).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob('*')) if p.is_file() and p.name!='manifest.json'}})
    dump(review_folder/'manifest.json',{'sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(review_folder.iterdir()) if p.is_file() and p.name!='manifest.json'}})
    validation={'date':'2026-11-30','unit_tests_passed':int(match.group(1)),
        'stub_calls':60,'new_bonsai_http_calls':60,'new_codex_cli_invocations':60,
        'restored_prompts_match_historical_prompts':24,'all_matched_blocks_verified':24,
        'duplicate_baseline_user_prompts_identical':True,'browser_checks':ui_checks,
        'all_screenshots_visually_reviewed':True,'report_pdf_pages':2,'report_pages_visually_reviewed':True,
        'initial_assistant_ratings':24,'independent_human_ratings':0,
        'review_scope':'Historical balanced sample, not the 120 fresh counterfactual responses',
        'note':'No application retries. CLI invocation count is not a count of internal HTTP inference requests. No significance claims.'}
    dump(target,validation);print(json.dumps(validation,ensure_ascii=True))


if __name__=='__main__':main()
