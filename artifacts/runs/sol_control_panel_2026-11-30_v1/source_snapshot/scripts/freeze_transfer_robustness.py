"""Validate and freeze the repeated price/informant series after all runs finish."""
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.experiment import dump
from src.transfer_robustness import plan,validate_result
from pypdf import PdfReader


def read(path):return json.loads(path.read_text(encoding='utf-8'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    output=ROOT/'artifacts/setup/transfer_robustness_validation_2026-11-30.json'
    if output.exists():raise FileExistsError('Already frozen')
    summary=read(ROOT/'artifacts/analysis/transfer_robustness_summary_2026-11-30.json')
    if len(summary['studies'])!=2 or any(s['status']!='ok' or len(s['cases'])!=9 for s in summary['studies']):
        raise ValueError('Need completed real series')
    tests=(ROOT/'reports/qa/transfer_robustness_unit_tests.txt').read_text(encoding='utf-8-sig')
    if 'Ran 68 tests' not in tests or '\nOK' not in tests:raise ValueError('Require 68-test log')
    old=read(ROOT/'artifacts/setup/transfer_robustness_backward_compatibility_2026-11-30.json')
    if old['matched_prompts']!=96 or old['new_inference_calls']!=0:raise ValueError('Require old prompt regression')
    browser=read(ROOT/'reports/qa/transfer-robustness/verification.json')
    if len(browser)!=2 or any(len(v['checks'])!=13 or not all(c['passed'] for c in v['checks']) or v['overflow'] for v in browser):
        raise ValueError('Require browser check at both widths')
    if len(PdfReader(ROOT/'reports/transfer_robustness_report.pdf').pages)!=2:raise ValueError('Require two-page report')
    folders=[ROOT/f'artifacts/runs/transfer_robustness_{name}_2026-11-30_v1' for name in ('stub','bonsai','luna')]
    pending=[];inventory=[]
    for folder in folders:
        manifest=folder/'manifest.json'
        if manifest.exists():raise FileExistsError(manifest)
        protocol=read(folder/'protocol.json');execution=read(folder/'execution.json')
        if protocol['plan']!=plan() or execution['status']!='ok' or len(execution['completed'])!=9:
            raise ValueError('Unexpected or incomplete series')
        for name,digest in protocol['source_sha256'].items():
            if sha(folder/'source_snapshot'/name)!=digest:raise ValueError('Frozen source changed')
        lookup={c['id']:c for c in plan()}
        for item in execution['completed']:validate_result(read(folder/item['result']),lookup[item['id']])
        attempts=[];all_new=[]
        for attempt in sorted((folder/'cases').glob('*/attempt_*')):
            meta=read(attempt/'attempt.json')
            source=next((attempt/name for name in ('results.json','error.json','checkpoint.json') if (attempt/name).exists()),None)
            if source is None:raise ValueError('Attempt has no saved trace')
            calls=read(source)['calls'];replayed=[c for c in calls if c.get('replayed_from_parent',False)]
            if len(replayed)!=meta['replayed_prefix']:raise ValueError('Replay count mismatch')
            if meta['parent']:
                checkpoint=folder/meta['parent']/'checkpoint.json'
                if replayed:
                    if sha(checkpoint)!=meta['parent_checkpoint_sha256']:raise ValueError('Parent checkpoint changed')
                    parent=read(checkpoint)['calls']
                    if len(parent)!=len(replayed):raise ValueError('Parent prefix count mismatch')
                    if any(a['prompt']!=b['prompt'] or a['response']!=b['response'] for a,b in zip(parent,replayed)):
                        raise ValueError('Parent prefix changed')
            fresh=[c for c in calls if not c.get('replayed_from_parent',False)]
            if len(fresh)>meta['new_invocation_cap']:raise ValueError('Invocation cap exceeded')
            all_new+=fresh;attempts.append({'path':attempt.relative_to(folder).as_posix(),'new_invocations':len(fresh),
                                          'replayed':len(replayed),'outcome_file':source.name})
        inventory.append({'folder':folder.relative_to(ROOT).as_posix(),'backend':protocol['backend'],
            'completed_cases':9,'logical_decisions':108,'external_invocation_attempts':len(all_new) if protocol['backend']!='stub' else 0,
            'attempts':attempts})
        hashes={p.relative_to(folder).as_posix():sha(p) for p in sorted(folder.rglob('*')) if p.is_file() and p!=manifest}
        pending.append((manifest,{'sha256':hashes,'scope':'All saved attempts, frozen plan, source snapshots and final series execution.'}))
    for manifest,content in pending:dump(manifest,content)
    dump(output,{'unit_tests':68,'historical_user_prompts_matched':96,'historical_regression_new_calls':0,
        'real_routes':2,'prices':[44,144],'holders':[0,1],'repetitions':2,'meeting_rounds':2,
        'primary_trajectories_per_route':8,'additional_silent_controls_per_route':1,'decisions_per_complete_series':108,
        'browser_checks_per_layout':13,'browser_selection_combinations_per_layout':96,'browser_viewports':[1280,420],
        'report_pages':2,'report_and_viewer_screenshots_visually_inspected':True,
        'independent_human_ratings_of_new_responses':0,'inventory':inventory,
        'note':'Descriptive exploratory series. No statistical significance, pure model ranking or independent semantic validation. CLI attempts do not attest backend inference count.'})
    print(json.dumps({'frozen_series':len(pending),'validation':output.relative_to(ROOT).as_posix()}))


if __name__=='__main__':main()
