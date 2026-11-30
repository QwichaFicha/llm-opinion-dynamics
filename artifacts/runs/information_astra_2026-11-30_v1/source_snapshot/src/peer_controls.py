"""Matched one-step peer interventions on preserved v2 decision states."""
import copy
import hashlib
import itertools
import json
import random

from .deliberation import (ACTION, BASE_FACTS, EVENTS, BEGIN, END, DiscussionContext,
    current_beliefs, make_agent, validate)

MODES=('none','fixed','rotating','shuffled','rotating_repeat')
TARGET_ROUNDS=(2,4)


def partner(pairs,recipient):
    matches=[b if a==recipient else a for a,b in pairs if recipient in (a,b)]
    if len(matches)!=1:raise ValueError('Expected exactly one partner')
    return matches[0]


def validate_source(run):
    if run['status']!='ok' or len(run['profiles'])!=6:
        raise ValueError('A completed six-agent run is required')
    if not all(run['config'][key] for key in ('own_history','rich_profiles','events')) or run['config']['peer_numbers']:
        raise ValueError('Use the preserved rich-profile text-only baseline with own history and events')


def donor_map(run,round_,seed=3030):
    """Permute text contents; keep sender labels. Never inject one's own text."""
    recipients={partner(run['pair_schedule'][round_-1],i):i for i in range(6)}
    choices=list(itertools.permutations(range(6)))
    random.Random(seed+round_).shuffle(choices)
    for donors in choices:
        if all(donors[s]!=s and donors[s]!=recipients[s] for s in range(6)):
            return dict(enumerate(donors))
    raise ValueError('No admissible derangement')


def peer_event(run,round_,recipient,mode,seed=3030):
    if mode not in MODES:raise ValueError('Unknown peer control')
    if mode=='none':return None,{'sender_label':None,'text_donor':None}
    pairs=run['pair_schedule'][0 if mode=='fixed' else round_-1]
    sender=partner(pairs,recipient)
    donor=donor_map(run,round_,seed)[sender] if mode=='shuffled' else sender
    event={'kind':'peer','round':round_,'source':sender,
        'message':run['actions'][round_-1][donor]['message']}
    return event,{'sender_label':sender,'text_donor':donor}


def build_agent(run,round_,recipient,mode,model,seed=3030):
    validate_source(run)
    if round_ not in TARGET_ROUNDS or not 0<=recipient<6:
        raise ValueError('Decision outside the predeclared sample')
    agent=make_agent(run['profiles'][recipient],model,True)
    for fact in BASE_FACTS:agent.observe(json.dumps(fact))
    for previous in range(round_):
        agent.observe(json.dumps({'kind':'tick','round':previous}))
        if previous:agent.observe(json.dumps(EVENTS[previous-1]))
        agent.observe(json.dumps({'kind':'self','round':previous,**run['actions'][previous][recipient]}))
    event,metadata=peer_event(run,round_,recipient,mode,seed)
    if event:agent.observe(json.dumps(event))
    agent.observe(json.dumps({'kind':'tick','round':round_}))
    agent.observe(json.dumps(EVENTS[round_-1]))
    agent.get_component('decision',type_=DiscussionContext).set_state({
        'profile':copy.deepcopy(run['profiles'][recipient]),'own_history':True,
        'round':round_,'opinion':run['actions'][round_-1][recipient]['opinion']})
    return agent,metadata


def plan(seed=3030):
    rng=random.Random(seed)
    blocks=[(t,i) for t in TARGET_ROUNDS for i in range(6)];rng.shuffle(blocks)
    result=[]
    for t,i in blocks:
        modes=list(MODES);rng.shuffle(modes)
        result.extend({'id':f'r{t}_a{i}_{mode}','round':t,'agent':i,'mode':mode} for mode in modes)
    return result


def state_from_prompt(prompt):
    return json.loads(prompt.split(BEGIN,1)[1].split(END,1)[0])


def assess(action,state):
    oracle={f['id']:f for f in BASE_FACTS+EVENTS}
    target=current_beliefs([oracle[f['id']] for f in state['official_records']])
    valid_ids={f['id'] for f in state['official_records']}
    own=state.get('own_statements',[]);peers=state['current_partner_statement']
    return {'beliefs_correct':action['beliefs']==target,'expected_beliefs':target,
        'unknown_citations':sorted(set(action['evidence_ids'])-valid_ids),
        'verbatim_previous_own_message':bool(own and own[-1]['message']==action['message']),
        'verbatim_received_peer_message':any(p['message']==action['message'] for p in peers),
        'requested_length_exceeded':len(action['message'])>600 or len(action['reason'])>350,
        'note':'Mechanical checks only. They do not establish semantic correctness or causally grounded peer engagement.'}


def run_case(run,case,model,seed=3030):
    agent,metadata=build_agent(run,case['round'],case['agent'],case['mode'],model,seed)
    model.context={'case':case['id'],'agent':case['agent'],'round':case['round']}
    action=validate(agent.act(ACTION));call_index=len(model.calls)-1
    state=state_from_prompt(model.calls[call_index]['prompt'])
    # The intervention label and donor metadata are never shown to the model.
    invariant=copy.deepcopy(state);invariant.pop('current_partner_statement')
    return {**case,'delivery':metadata,'action':action,'call_index':call_index,
        'invariant_state_sha256':hashlib.sha256(json.dumps(invariant,sort_keys=True).encode()).hexdigest(),
        'checks':assess(action,state)}
