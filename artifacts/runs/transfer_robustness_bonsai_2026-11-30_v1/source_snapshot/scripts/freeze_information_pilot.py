"""Freeze completed and failed attempts, preserving replay and inference accounting."""
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.experiment import dump
from pypdf import PdfReader


def main():
    output=ROOT/'artifacts/setup/information_transfer_validation_2026-11-30.json'
    if output.exists():raise FileExistsError('Validation already frozen')
    folders=sorted((ROOT/'artifacts/runs').glob('information_*_2026-11-30_v*'))
    folders+=sorted((ROOT/'artifacts/runs').glob('diagnostics_astra_2026-11-30_v*'))
    summary=json.loads((ROOT/'artifacts/analysis/information_transfer_summary_2026-11-30.json').read_text(encoding='utf-8'))
    if len(summary['runs'])!=3 or not summary['initial_user_prompts_matched_across_routes']:raise ValueError('Need three complete routes')
    diagnostic=json.loads((ROOT/'artifacts/runs/diagnostics_astra_2026-11-30_v3/diagnostics.json').read_text(encoding='utf-8'))
    if diagnostic['status']!='ok' or len(diagnostic['results'])!=24:raise ValueError('Need completed Astra diagnostics')
    browser=json.loads((ROOT/'reports/qa/information/verification.json').read_text(encoding='utf-8'))
    if len(browser)!=2 or any(len(v['checks'])!=11 or not all(c['passed'] for c in v['checks']) or v['overflow'] for v in browser):
        raise ValueError('Require browser verification')
    if len(PdfReader(ROOT/'reports/information_transfer_report.pdf').pages)!=2:raise ValueError('Require two-page report')
    tests=(ROOT/'reports/qa/information_unit_tests.txt').read_text(encoding='utf-8-sig')
    if 'Ran 62 tests' not in tests or '\nOK' not in tests:raise ValueError('Require final 62-test log')
    inventory=[];pending=[]
    for folder in folders:
        manifest=folder/'manifest.json'
        if manifest.exists():raise FileExistsError(manifest)
        protocol=json.loads((folder/'protocol.json').read_text(encoding='utf-8'))
        for name,digest in protocol['source_sha256'].items():
            if hashlib.sha256((folder/'source_snapshot'/name).read_bytes()).hexdigest()!=digest:
                raise ValueError('Frozen source snapshot mismatch')
        parent=protocol.get('resume_parent')
        if parent and hashlib.sha256((ROOT/parent/'protocol.json').read_bytes()).hexdigest()!=protocol['resume_parent_protocol_sha256']:
            raise ValueError('Resume parent changed')
        calls=[]
        names=['diagnostics'] if folder.name.startswith('diagnostics_') else ['silent','rotating']
        for name in names:
            for suffix in ('.json','.error.json','.checkpoint.json'):
                file=folder/(name+suffix)
                if file.exists():
                    records=json.loads(file.read_text(encoding='utf-8')).get('calls',[])
                    if parent:
                        parent_records=[]
                        for parent_suffix in ('.json','.checkpoint.json'):
                            original=ROOT/parent/(name+parent_suffix)
                            if original.exists():
                                parent_records=json.loads(original.read_text(encoding='utf-8')).get('calls',[])
                                # Interrupted diagnostics.json includes the failed call;
                                # only the uninterrupted successful prefix can be replayed.
                                parent_records=[c for c in parent_records if c['status']=='ok'];break
                        replayed=[c for c in records if c.get('replayed_from_parent',False)]
                        if len(replayed)!=len(parent_records):raise ValueError('Replay count mismatch')
                        for a,b in zip(replayed,parent_records):
                            if any(a.get(k)!=b.get(k) for k in ('prompt','response','agent','round','case','condition')):
                                raise ValueError('Replayed parent response mismatch')
                    calls+=records;break
        new=[c for c in calls if not c.get('replayed_from_parent',False)]
        inventory.append({'folder':folder.relative_to(ROOT).as_posix(),'backend':protocol['backend'],
            'recorded_calls_including_replay':len(calls),'new_invocation_attempts':len(new),
            'successful_new_responses':sum(c['status']=='ok' for c in new),
            'new_error_attempts':sum(c['status']!='ok' for c in new),
            'resume_parent':parent})
        files={p.relative_to(folder).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
               for p in sorted(folder.rglob('*')) if p.is_file() and p!=manifest}
        pending.append((manifest,{'sha256':files,'scope':'Immutable attempt files, including source snapshots; failed attempts retained.'}))
    for manifest,content in pending:dump(manifest,content)
    dump(output,{'unit_tests':62,'matched_initial_user_prompts':True,'completed_information_routes':len(summary['runs']),
        'information_actions_per_complete_route':32,'independent_human_ratings_of_new_responses':0,'attempts':inventory,
        'astra_diagnostic_answers':24,'browser_checks_per_layout':11,'browser_viewports':[1280,420],
        'report_pages':2,'report_and_viewer_screenshots_visually_inspected':True,
        'note':'Replayed successful parent responses reconstruct state and consume no new inference. CLI attempts do not equal guaranteed server-side inference counts. Two separate arithmetic probes are stored in artifacts/setup/codex_astra_probe_* and excluded from this attempt inventory.'})
    print(json.dumps({'attempts_frozen':len(inventory),'validation':output.relative_to(ROOT).as_posix()}))


if __name__=='__main__':main()
