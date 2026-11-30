from collections import Counter
import copy
import json
from pathlib import Path
import unittest

from src.deliberation import ACTION,EvidenceStub
from src.peer_controls import (MODES,TARGET_ROUNDS,build_agent,donor_map,peer_event,
    plan,run_case,state_from_prompt)

ROOT=Path(__file__).resolve().parents[1]


class PeerControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources=[json.loads((ROOT/f'artifacts/runs/deliberation_{name}_2026-11-25_v1/rotating_text.json').read_text(encoding='utf-8'))
            for name in ('bonsai','luna')]

    def test_rotating_reconstruction_matches_every_archived_prompt(self):
        for run in self.sources:
            for t in TARGET_ROUNDS:
                for i in range(6):
                    model=EvidenceStub();agent,_=build_agent(run,t,i,'rotating',model);agent.act(ACTION)
                    old=next(c for c in run['calls'] if c['round']==t and c['agent']==i)
                    self.assertEqual(model.calls[0]['prompt'],old['prompt'])

    def test_only_peer_slot_differs_across_interventions(self):
        states=[]
        for mode in MODES:
            model=EvidenceStub();agent,_=build_agent(self.sources[0],4,2,mode,model);agent.act(ACTION)
            state=state_from_prompt(model.calls[0]['prompt']);state.pop('current_partner_statement');states.append(state)
        self.assertTrue(all(s==states[0] for s in states))
        self.assertEqual(len(states[0]['own_statements']),4)
        self.assertEqual(states[0]['current_opinion'],self.sources[0]['actions'][3][2]['opinion'])

    def test_duplicate_baseline_has_identical_prompt(self):
        prompts=[]
        for mode in ('rotating','rotating_repeat'):
            model=EvidenceStub();agent,_=build_agent(self.sources[0],2,5,mode,model);agent.act(ACTION)
            prompts.append(model.calls[0]['prompt'])
        self.assertEqual(*prompts)

    def test_no_peer_condition_is_empty_and_has_no_future_official_records(self):
        model=EvidenceStub();agent,_=build_agent(self.sources[0],2,0,'none',model);agent.act(ACTION)
        state=state_from_prompt(model.calls[0]['prompt'])
        self.assertEqual(state['current_partner_statement'],[])
        self.assertTrue(all(e['round']<=2 for e in state['official_records']))
        self.assertTrue(all(e['round']<2 for e in state['own_statements']))

    def test_shuffle_is_bijection_without_self_or_unchanged_text_donor(self):
        run=self.sources[0]
        for t in TARGET_ROUNDS:
            mapping=donor_map(run,t)
            self.assertEqual(set(mapping.values()),set(range(6)))
            for i in range(6):
                event,meta=peer_event(run,t,i,'shuffled')
                self.assertNotIn(meta['text_donor'],(i,meta['sender_label']))
                original,_=peer_event(run,t,i,'rotating')
                self.assertEqual(event['source'],original['source'])
                self.assertEqual(event['message'],run['actions'][t-1][meta['text_donor']]['message'])

    def test_fixed_and_rotating_have_different_partners_in_sample(self):
        for t in TARGET_ROUNDS:
            for i in range(6):
                a,_=peer_event(self.sources[0],t,i,'fixed');b,_=peer_event(self.sources[0],t,i,'rotating')
                self.assertNotEqual(a['source'],b['source'])

    def test_balanced_randomized_predeclared_plan(self):
        cases=plan();self.assertEqual(cases,plan());self.assertEqual(len(cases),60)
        self.assertEqual(len({c['id'] for c in cases}),60)
        counts=Counter((c['round'],c['agent']) for c in cases)
        self.assertEqual(set(counts.values()),{5})
        self.assertEqual(Counter(c['mode'] for c in cases),Counter({m:12 for m in MODES}))

    def test_source_and_target_guards(self):
        with self.assertRaises(ValueError):build_agent(self.sources[0],1,0,'rotating',EvidenceStub())
        run=copy.deepcopy(self.sources[0]);run['config']['own_history']=False
        with self.assertRaises(ValueError):build_agent(run,2,0,'rotating',EvidenceStub())

    def test_stub_budget_and_check_results(self):
        model=EvidenceStub(1)
        result=run_case(self.sources[0],plan()[0],model)
        self.assertTrue(result['checks']['beliefs_correct'])
        with self.assertRaises(RuntimeError):run_case(self.sources[0],plan()[1],model)


if __name__=='__main__':unittest.main()
