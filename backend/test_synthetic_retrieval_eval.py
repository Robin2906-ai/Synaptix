import unittest
from synthetic_retrieval_eval import DOCS, CASES, score, aggregate, evaluate

class SyntheticQualityTests(unittest.TestCase):
    def test_frozen_labels_reference_known_documents(self):
        ids={d[0] for d in DOCS}
        self.assertEqual(len(ids),len(DOCS))
        self.assertEqual(len({case[0] for case in CASES}),len(CASES))
        self.assertTrue(all(set(c[2])<=ids for c in CASES))
        self.assertGreaterEqual(sum(not c[2] for c in CASES),4)

    def test_dry_run_no_models_or_database(self):
        status=evaluate()
        self.assertFalse(status['database_access'])
        self.assertFalse(status['model_downloads'])

    def test_score_positive_and_missing_evidence(self):
        self.assertEqual(score([{'article_id':7},{'article_id':1}],(1,))['mrr'],0.5)
        self.assertEqual(score([],())['correct_rejection'],True)
        self.assertTrue(score([{'article_id':7}],(1,))['incorrect_acceptance'])
        self.assertTrue(score([{'article_id':7}],())['accepted_without_evidence'])

    def test_aggregate_keeps_positive_and_negative_denominators(self):
        rows=[{'strategy':'fixture','context_tokens':5,'elapsed_ms':1,'scores':score([{'article_id':1}],(1,))},
              {'strategy':'fixture','context_tokens':0,'elapsed_ms':2,'scores':score([],())}]
        result=aggregate(rows)['fixture']
        self.assertEqual(result['mrr'],{'mean':1,'n':1})
        self.assertEqual(result['correct_rejection'],{'mean':1,'n':1})

if __name__=='__main__': unittest.main()
