import unittest
from collections import defaultdict,Counter
from paired import paired
class PairedTest(unittest.TestCase):
    def setUp(self):
        self.rows=list(paired())
    def test_one_pair_per_permutation(self):
        by_case=defaultdict(list)
        for row in self.rows:by_case[row['case_id']].append(row)
        self.assertEqual(len(by_case),32)
        for a,b in by_case.values():
            self.assertEqual([a['policy'],b['policy']],['last_notice','ledger'])
            for key in ('input','expected'):self.assertEqual(a[key],b[key])
    def test_confusion_matrix(self):
        for name,expect in [('last_notice',(5,12,2,13)),('ledger',(7,0,0,25))]:
            counts=Counter((r['output'],r['expected']) for r in self.rows if r['policy']==name)
            actual=tuple(counts[x,y] for x in ('check','hold') for y in ('check','hold'))
            self.assertEqual(actual,expect)
    def test_synthetic_only(self):
        for row in self.rows:
            self.assertEqual(set(row),{'case_id','input','expected','output','policy'})
            for value in row.values():self.assertRegex(value,r'^[a-zA-Z][a-zA-Z0-9 _/-]*$')
    def test_pair_where_late_failure_changes_baseline(self):
        selected={r['policy']:r for r in self.rows if r['case_id']=='delivered_DSA'}
        self.assertEqual(selected['ledger']['expected'],'hold')
        self.assertEqual(selected['ledger']['output'],'hold')
        self.assertEqual(selected['last_notice']['output'],'check')

    def test_delay_after_two_failed_attempts_is_not_recovery(self):
        # One single failure and six permutations of two failures plus a delay.
        positives={r['case_id'] for r in self.rows if r['expected']=='check'}
        self.assertEqual(positives, {'single-bounce_A'} | {'both-failed_'+s for s in ('ABD','ADB','BAD','BDA','DAB','DBA')})
        missed={r['case_id'] for r in self.rows if r['expected']=='check' and r['output']=='hold'}
        self.assertEqual(missed,{'both-failed_ABD','both-failed_BAD'})
