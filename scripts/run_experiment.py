"""Regular project entry point: Luna for experiments, Sol for small controls."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.model_pool import profile,default_scenario
from src.experiment import dump


def command_for(role,scenario,output,python=None):
    selected=profile(role);scenario=scenario or default_scenario(role)
    scripts={'transfer':'run_information_transfer.py','discussion':'run_deliberation.py',
             'diagnostics':'run_deliberation.py','robustness':'run_transfer_robustness.py','panel':'run_control_panel.py'}
    if scenario not in scripts:raise ValueError('Unknown experiment scenario')
    command=[python or sys.executable,str(ROOT/'scripts'/scripts[scenario])]
    if scenario=='panel':command+=['--role',role]
    else:
        command+=['--backend','codex','--codex-model',selected.model]
        if scenario in ('discussion','diagnostics'):command+=['--suite','compare' if scenario=='discussion' else 'diagnostics']
    return command+['--output',str(Path(output).resolve())]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--role',choices=['main','control'],default='main')
    p.add_argument('--scenario',choices=['transfer','discussion','diagnostics','robustness','panel'])
    p.add_argument('--output',type=Path,required=True);p.add_argument('--dry-run',action='store_true');args=p.parse_args()
    selected=profile(args.role);scenario=args.scenario or default_scenario(args.role)
    command=command_for(args.role,scenario,args.output)
    launch={'profile':asdict(selected),'scenario':scenario,'command':command}
    if args.dry_run:print(json.dumps(launch,ensure_ascii=True));return
    if args.output.exists():raise FileExistsError('Choose a new output folder')
    result=subprocess.run(command,cwd=ROOT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if args.output.is_dir():dump(args.output/'active_profile.json',{**launch,'exit_code':result.returncode})
    raise SystemExit(result.returncode)


if __name__=='__main__':main()
