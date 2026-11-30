import importlib.util
from pathlib import Path
import tempfile
import unittest
import sys
import hashlib

from src.model_pool import ACTIVE_MODELS,ARCHIVED_MODELS,profile,default_scenario

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('active_launcher',ROOT/'scripts/run_experiment.py')
launcher=importlib.util.module_from_spec(spec);spec.loader.exec_module(launcher)
sys.path.insert(0,str(ROOT/'scripts'))
from run_control_panel import packet


class ModelPoolTests(unittest.TestCase):
    def test_only_luna_and_sol_have_active_roles(self):
        self.assertEqual(profile().model,'gpt-6-luna')
        self.assertEqual(profile('control').model,'gpt-6.2-sol')
        self.assertFalse(set(p.model for p in ACTIVE_MODELS.values())&set(ARCHIVED_MODELS))
        with self.assertRaises(ValueError):profile('bonsai')

    def test_main_defaults_to_experiment_control_to_small_panel(self):
        self.assertEqual(default_scenario('main'),'transfer')
        self.assertEqual(default_scenario('control'),'panel')

    def test_all_regular_scenarios_use_selected_codex_model_without_gateway_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            for role in ('main','control'):
                for scenario in ('transfer','discussion','diagnostics','robustness'):
                    command=launcher.command_for(role,scenario,Path(folder)/'run',python='python')
                    self.assertEqual(command[command.index('--backend')+1],'codex')
                    self.assertEqual(command[command.index('--codex-model')+1],profile(role).model)
                    self.assertFalse(any(value in command for value in ARCHIVED_MODELS))
            command=launcher.command_for('control',None,Path(folder)/'panel',python='python')
            self.assertEqual(Path(command[1]).name,'run_control_panel.py')
            self.assertEqual(command[command.index('--role')+1],'control')

    def test_invalid_role_or_scenario_does_not_silently_select_a_model(self):
        with self.assertRaises(ValueError):launcher.command_for('unknown','transfer','unused')
        with self.assertRaises(ValueError):launcher.command_for('main','unknown','unused')

    def test_control_packet_is_bounded_and_covers_unknown_official_and_peer_facts(self):
        cases,references=packet()
        self.assertEqual(len(cases),8)
        self.assertEqual([c['expected_cost'] for c in cases],[144,None,None,None,44,144,44,144])
        self.assertEqual([c['expected_source'] for c in cases],['official']+['unknown']*3+['peer']*4)
        self.assertTrue(all(len(digest)==64 for digest in references.values()))

    def test_control_packet_keeps_archived_user_prompts_and_system_message(self):
        cases,_=packet()
        for case in cases:
            self.assertEqual(case['prompt'],case['historical_call']['prompt'])
            self.assertEqual(case['prompt_sha256'],hashlib.sha256(case['prompt'].encode()).hexdigest())


if __name__=='__main__':unittest.main()
