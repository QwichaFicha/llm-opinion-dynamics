"""Small preregistered design for price, informant identity and generation repeats."""
import random

PRICES=(44,144)
HOLDERS=(0,1)
REPEATS=(1,2)
SEED=713
ROUNDS=2


def plan():
    cases=[{'id':f'price{price}_holder{holder}_rep{repeat}','cost':price,'holder':holder,
            'repeat':repeat,'communication':True,'seed':SEED,'rounds':ROUNDS}
           for price in PRICES for holder in HOLDERS for repeat in REPEATS]
    # Same interleaved order in each provider, independent of the meeting seed.
    random.Random(6073).shuffle(cases)
    cases.append({'id':'silent_price44_holder1','cost':44,'holder':1,'repeat':1,
                  'communication':False,'seed':SEED,'rounds':ROUNDS})
    return cases


def validate_result(result,case):
    if result.get('status')!='ok':raise ValueError('Incomplete result')
    for field in ('private_cost','holder','rounds','seed','communication'):
        expected=case['cost'] if field=='private_cost' else case[field]
        if result.get(field)!=expected:raise ValueError('Result does not match planned case')
    count=4*(case['rounds']+1)
    if len(result['rows'])!=count or len(result['calls'])!=count:raise ValueError('Incomplete actions/calls')
    if {(r['round'],r['agent']) for r in result['rows']}!={(t,i) for t in range(case['rounds']+1) for i in range(4)}:
        raise ValueError('Missing or duplicate decision')
