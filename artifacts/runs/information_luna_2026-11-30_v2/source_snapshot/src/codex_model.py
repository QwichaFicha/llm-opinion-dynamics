"""Concordia adapter for the explicitly requested Codex CLI route."""
import hashlib
import copy
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from concordia.language_model.language_model import LanguageModel
from .deliberation import SYSTEM

SCHEMA={'type':'object','properties':{
    'opinion':{'type':'number'},'message':{'type':'string'},'reason':{'type':'string'},
    'evidence_ids':{'type':'array','items':{'type':'string'}},
    'beliefs':{'type':'object','properties':{'digital_offline':{'type':'boolean'},
        'digital_cost':{'type':'number'},'printed_cost':{'type':'number'}},
        'required':['digital_offline','digital_cost','printed_cost'],'additionalProperties':False}},
    'required':['opinion','message','reason','evidence_ids','beliefs'],'additionalProperties':False}


class CodexModel(LanguageModel):
    def __init__(self,max_calls=36,model='gpt-6-luna',workdir=None,executable=None,*,schema=None,system_message=SYSTEM):
        self.calls=[];self.context={};self.max_calls=max_calls;self.model=model
        self.schema=copy.deepcopy(SCHEMA if schema is None else schema)
        self.system_message=system_message
        self.executable=executable or shutil.which('codex')
        if not self.executable:raise ValueError('Codex CLI is not installed')
        self.workdir=Path(workdir or Path(__file__).resolve().parents[1]/'reports/qa/codex-calls')
        self.workdir.mkdir(parents=True,exist_ok=True)

    def sample_text(self,prompt,**kwargs):
        if len(self.calls)>=self.max_calls:raise RuntimeError('CLI invocation budget exhausted')
        record={**self.context,'backend':'codex','requested_model':self.model,'prompt':prompt,
            'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),
            'sampling_note':'Codex controls its own system context and generation settings; temperature is not matched to the gateway.',
            'system_message':self.system_message}
        self.calls.append(record);started=time.perf_counter()
        try:
            with tempfile.TemporaryDirectory(prefix='call-',dir=self.workdir) as folder:
                folder=Path(folder);schema=folder/'schema.json';answer=folder/'answer.json'
                schema.write_text(json.dumps(self.schema),encoding='utf-8')
                command=[self.executable,'exec','--ignore-user-config','--ephemeral','--skip-git-repo-check',
                    '--sandbox','read-only','--model',self.model,'--json','--color','never',
                    '--output-schema',str(schema),'-o',str(answer),'-']
                proc=subprocess.run(command,input=self.system_message+'\n'+prompt,encoding='utf-8',capture_output=True,
                    timeout=180,cwd=folder,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                events=[]
                for line in proc.stdout.splitlines():
                    try:events.append(json.loads(line))
                    except ValueError:pass
                record['cli_exit_code']=proc.returncode
                # Preserve only allow-listed diagnostics, never launcher text or credentials.
                launcher_text=(proc.stdout+'\n'+proc.stderr).lower()
                record['failure_signals']=[label for label,needle in (
                    ('rate_limit','rate limit'),('quota','usage limit'),('quota','quota'),
                    ('authentication','unauthorized'),('http_429','429'),('http_503','503'),
                    ('network','stream disconnected'),('network','connection'),
                    ('unsupported_model','model is not supported')) if needle in launcher_text] if proc.returncode else []
                record['usage']=next((e['usage'] for e in reversed(events) if e.get('usage')),None)
                record['tool_items']=[e['item'].get('type') for e in events
                    if e.get('item',{}).get('type') not in (None,'agent_message','reasoning')]
                if proc.returncode or not answer.is_file():
                    raise RuntimeError('Codex invocation failed; private launcher output omitted')
                if record['tool_items']:raise RuntimeError('Unexpected Codex tool activity')
                raw=answer.read_text(encoding='utf-8');record.update(status='ok',response=raw)
                return raw
        except Exception as exc:
            record.update(status='error',error_type=type(exc).__name__);raise
        finally:record['latency_seconds']=time.perf_counter()-started

    def sample_choice(self,prompt,responses,**kwargs):raise NotImplementedError('Only free actions are used')


class PrefixReplayModel(LanguageModel):
    """Reconstruct an interrupted trajectory without paying for old successful calls.

    A fresh output directory must record the parent trace. Exact prompt matching is
    mandatory; replay is never allowed after a new call has started.
    """
    def __init__(self,model,prefix):
        self.model=model;self.prefix=copy.deepcopy(prefix);self.calls=[];self.context={}
        if any(c.get('status')!='ok' for c in prefix):raise ValueError('Only successful prefix calls can be replayed')

    def sample_text(self,prompt,**kwargs):
        index=len(self.calls)
        if index<len(self.prefix):
            old=self.prefix[index]
            if old['prompt']!=prompt or any(old.get(k)!=v for k,v in self.context.items()):
                raise ValueError('Resume prefix prompt/context mismatch; no inference performed')
            call=copy.deepcopy(old);call['replayed_from_parent']=True;self.calls.append(call)
            return call['response']
        self.model.context=self.context
        before=len(self.model.calls)
        try:return self.model.sample_text(prompt,**kwargs)
        finally:
            if len(self.model.calls)>before:self.calls.append(copy.deepcopy(self.model.calls[-1]))

    def sample_choice(self,*args,**kwargs):raise NotImplementedError
