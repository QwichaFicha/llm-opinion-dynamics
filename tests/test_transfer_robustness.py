import json
import unittest

from src.information_transfer import BEGIN,END,TransferStub,simulate
from src.transfer_robustness import plan,validate_result


class TransferRobustnessTests(unittest.TestCase):
    def test_plan_balances_price_holder_and_repeats_with_one_explicit_silent_check(self):
        cases=plan();active=[c for c in cases if c['communication']]
        self.assertEqual(len(cases),9)
        self.assertEqual({(c['cost'],c['holder'],c['repeat']) for c in active},
                         {(price,holder,repeat) for price in (44,144) for holder in (0,1) for repeat in (1,2)})
        self.assertEqual(len({c['id'] for c in cases}),9)
        self.assertEqual(sum(4*(c['rounds']+1) for c in cases),108)
        self.assertEqual([c['id'] for c in cases if not c['communication']],['silent_price44_holder1'])

    def test_oracle_series_covers_all_and_keeps_price_direction_for_each_holder(self):
        for case in plan():
            result=simulate(TransferStub(),cost=case['cost'],holder=case['holder'],
                            rounds=case['rounds'],seed=case['seed'],communication=case['communication'])
            validate_result(result,case)
            if case['communication']:
                self.assertTrue(all(a['digital_cost']==case['cost'] for a in result['actions'][-1]))
                self.assertTrue(all(a['opinion']==(1 if case['cost']==44 else -1) for a in result['actions'][-1]))
            with self.assertRaises(ValueError):validate_result(result,{**case,'cost':999})

    def test_private_bulletin_moves_without_leaking_to_other_initial_prompts(self):
        for holder in range(4):
            model=TransferStub();result=simulate(model,cost=44,holder=holder,rounds=2)
            self.assertEqual(len(result['calls']),12)
            for row,call in zip(result['rows'][:4],model.calls[:4]):
                state=json.loads(call['prompt'].split(BEGIN)[1].split(END)[0])
                bulletins=[x for x in state['observations'] if x.get('id')=='PRIVATE_COST']
                self.assertEqual(bool(bulletins),row['agent']==holder)
                self.assertEqual(row['has_private_bulletin'],row['agent']==holder)
                if row['agent']!=holder:self.assertNotIn('44',call['prompt'])
            self.assertTrue(all(a['digital_cost']==44 for a in result['actions'][-1]))
            self.assertEqual([a['cost_source'] for a in result['actions'][-1]],
                             ['official' if i==holder else 'peer' for i in range(4)])

    def test_silent_control_keeps_all_other_agents_uninformed_for_each_holder(self):
        for holder in (0,1):
            result=simulate(TransferStub(),communication=False,cost=44,holder=holder,rounds=2)
            for row in result['rows']:
                self.assertEqual(row['action']['digital_cost'],44 if row['agent']==holder else None)
                self.assertFalse(any(x['kind']=='peer' for x in row['received']))

    def test_price_changes_only_the_holders_initial_user_prompt(self):
        for holder in (0,1):
            models=[TransferStub(),TransferStub()]
            for model,cost in zip(models,(44,144)):simulate(model,cost=cost,holder=holder,rounds=2)
            for i,(low,high) in enumerate(zip(models[0].calls[:4],models[1].calls[:4])):
                self.assertEqual(low['prompt']==high['prompt'],i!=holder)

    def test_invalid_holder_and_horizon_fail_before_calls(self):
        for options in ({'holder':4},{'holder':True},{'rounds':4},{'rounds':True}):
            model=TransferStub()
            with self.assertRaises(ValueError):simulate(model,**options)
            self.assertFalse(model.calls)


if __name__=='__main__':unittest.main()
