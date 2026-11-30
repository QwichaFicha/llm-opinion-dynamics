import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from src.argument_review import RUBRIC,digest,validate_ratings

ROOT=Path(__file__).resolve().parents[1]


class ArgumentReviewTests(unittest.TestCase):
    def setUp(self):
        self.dataset=json.loads((ROOT/'artifacts/review/argument_review_2026-11-30_v2/blind_cases.json').read_text(encoding='utf-8'))
        self.package={'dataset_sha256':self.dataset['dataset_sha256'],'ratings':[
            {'id':self.dataset['cases'][0]['id'],'labels':{r['id']:'no' for r in RUBRIC},'evidence':'','comment':''}]}

    def test_digest_binds_cases_and_rubric(self):
        self.assertEqual(digest(self.dataset['cases']),self.dataset['dataset_sha256'])
        changed=copy.deepcopy(RUBRIC);changed[0]['hint']+='changed'
        with patch('src.argument_review.RUBRIC',changed):self.assertNotEqual(digest(self.dataset['cases']),self.dataset['dataset_sha256'])

    def test_error_needs_evidence_but_positive_engagement_is_not_error(self):
        row=self.package['ratings'][0];row['labels']['engages_peer']='yes'
        validate_ratings(self.package,self.dataset)
        row['labels']['budget_error']='yes'
        with self.assertRaises(ValueError):validate_ratings(self.package,self.dataset)
        row['evidence']='quoted evidence';validate_ratings(self.package,self.dataset)

    def test_wrong_dataset_duplicate_unknown_and_missing_labels_rejected(self):
        for mutate in (
            lambda p:p.update(dataset_sha256='wrong'),
            lambda p:p['ratings'].append(copy.deepcopy(p['ratings'][0])),
            lambda p:p['ratings'][0].update(id='unknown'),
            lambda p:p['ratings'][0]['labels'].pop('budget_error')):
            package=copy.deepcopy(self.package);mutate(package)
            with self.assertRaises(ValueError):validate_ratings(package,self.dataset)

    def test_incomplete_review_is_not_counted_as_complete(self):
        validate_ratings(self.package,self.dataset)
        with self.assertRaises(ValueError):validate_ratings(self.package,self.dataset,require_complete=True)

    def test_modified_displayed_rubric_rejected(self):
        dataset=copy.deepcopy(self.dataset);dataset['rubric'][0]['hint']='Different instructions'
        with self.assertRaises(ValueError):validate_ratings(self.package,dataset)

    def test_balanced_sample_has_no_origin_fields(self):
        cases=self.dataset['cases'];self.assertEqual(len(cases),24)
        self.assertEqual({t:sum(c['round']==t for c in cases) for t in (3,4)},{3:12,4:12})
        self.assertNotIn('bonsai',json.dumps(cases).lower());self.assertNotIn('luna',json.dumps(cases).lower())
        for c in cases:
            self.assertNotIn('source',c);self.assertNotIn('backend',c)
            self.assertTrue(all(f['round']<=c['round'] for f in c['official_records']))

    def test_initial_review_remains_complete_and_explicates_its_limitations(self):
        package=json.loads((ROOT/'artifacts/review/argument_review_2026-11-30_v2/assistant_initial_ratings.json').read_text(encoding='utf-8'))
        self.assertEqual(len(validate_ratings(package,self.dataset,require_complete=True)),24)
        self.assertIn('not independent',package['limitations'])


if __name__=='__main__':unittest.main()
