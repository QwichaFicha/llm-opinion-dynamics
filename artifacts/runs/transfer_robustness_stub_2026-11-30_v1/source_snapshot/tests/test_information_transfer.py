import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.information_transfer import BEGIN,END,SCHEMA,TransferStub,simulate,validate,mentions_cost
from src.codex_model import CodexModel,PrefixReplayModel,SCHEMA as OLD_SCHEMA


class TransferTests(unittest.TestCase):
    def test_cost_mention_accepts_sentence_punctuation_without_matching_other_prices(self):
        for text in ('It costs 144.','Digital: 144 units','Reported 144.0; not official.'):
            self.assertTrue(mentions_cost(text,144))
        for text in ('It costs 144.5.','1144 units','14.4 units','-144 units','Unknown cost.'):
            self.assertFalse(mentions_cost(text,144))

    def test_private_fact_does_not_leak_into_uninformed_initial_prompts(self):
        model=TransferStub();simulate(model)
        initial=[c for c in model.calls if c['round']==0]
        self.assertEqual(len(initial),4)
        for call in initial:
            state=json.loads(call['prompt'].split(BEGIN)[1].split(END)[0])
            if call['agent']!=0:
                self.assertNotIn('144',call['prompt'])
                self.assertNotIn('PRIVATE_COST',call['prompt'])
                self.assertEqual(json.loads(call['response'])['digital_cost'],None)
            self.assertNotIn('private_cost',state)

    def test_silent_control_preserves_unknown_and_only_holder_is_informed(self):
        result=simulate(TransferStub(),communication=False)
        for row in result['rows']:
            self.assertEqual(row['correct_cost'],row['agent']==0)
            if row['agent']!=0:self.assertIsNone(row['action']['digital_cost'])
        self.assertEqual(len(result['calls']),16)

    def test_only_previous_public_text_travels_and_pairs_never_repeat(self):
        result=simulate(TransferStub());seen=set()
        for row in result['rows']:
            t=row['round']
            self.assertTrue(all(x['round']<=t for x in row['received']))
            peers=[x for x in row['received'] if x['kind']=='peer' and x['round']==t]
            self.assertEqual(len(peers),int(t>0))
            for event in peers:
                key=(row['agent'],event['sender']);self.assertNotIn(key,seen);seen.add(key)
                self.assertEqual(event['message'],result['actions'][t-1][event['sender']]['message'])
                self.assertNotIn('digital_cost',event)
            self.assertFalse(row['unknown_citations'])
        self.assertEqual(len(seen),12)

    def test_oracle_diffuses_and_execution_order_has_no_effect(self):
        a=simulate(TransferStub());b=simulate(TransferStub(),reverse=True)
        self.assertEqual(a['actions'],b['actions'])
        self.assertTrue(all(x['digital_cost']==144 for x in a['actions'][-1]))
        self.assertEqual([x['cost_source'] for x in a['actions'][-1]],['official','peer','peer','peer'])

    def test_changed_private_cost_reaches_everyone_without_hardcoded_target(self):
        result=simulate(TransferStub(),cost=44)
        self.assertTrue(all(x['digital_cost']==44 for x in result['actions'][-1]))
        self.assertTrue(all(x['opinion']==1 for x in result['actions'][-1]))

    def test_schema_retains_unknown_but_rejects_bad_numbers_and_missing_fields(self):
        result=simulate(TransferStub(),communication=False)['actions'][0][1]
        self.assertEqual(validate(json.dumps(result)),result)
        for key,value in [('digital_cost',True),('digital_cost',-1),('opinion',float('nan')),('cost_source','inferred')]:
            with self.assertRaises(ValueError):validate(json.dumps({**result,key:value}))

    def test_codex_custom_schema_does_not_modify_historical_defaults(self):
        old=copy.deepcopy(OLD_SCHEMA)
        with tempfile.TemporaryDirectory() as folder:
            model=CodexModel(1,workdir=folder,executable='unused',schema=SCHEMA,system_message='custom')
            def execute(command,**kwargs):
                self.assertEqual(kwargs['input'],'custom\nprompt')
                path=Path(command[command.index('--output-schema')+1])
                self.assertEqual(json.loads(path.read_text()),SCHEMA)
                Path(command[command.index('-o')+1]).write_text('{}')
                return type('Process',(),{'returncode':0,'stdout':'','stderr':''})()
            with patch('src.codex_model.subprocess.run',side_effect=execute):model.sample_text('prompt')
            self.assertEqual(OLD_SCHEMA,old)
            self.assertEqual(CodexModel(1,workdir=folder,executable='unused').schema,old)

    def test_resume_replays_exact_prefix_without_new_inference(self):
        original=TransferStub();expected=simulate(original)
        fresh=TransferStub();resumed=PrefixReplayModel(fresh,original.calls[:6])
        actual=simulate(resumed)
        self.assertEqual(actual['actions'],expected['actions'])
        self.assertEqual(len(fresh.calls),10)
        self.assertEqual(sum(c.get('replayed_from_parent',False) for c in resumed.calls),6)

    def test_resume_rejects_altered_prompt_before_new_inference(self):
        original=TransferStub();simulate(original)
        prefix=copy.deepcopy(original.calls[:1]);prefix[0]['prompt']+=' altered'
        fresh=TransferStub();resumed=PrefixReplayModel(fresh,prefix)
        with self.assertRaises(ValueError):simulate(resumed)
        self.assertFalse(fresh.calls)


if __name__=='__main__':unittest.main()
