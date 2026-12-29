import unittest
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
from batch import decide, evidence
from intake import intake, sample
from consent import check, cases
from agent import classify

class Objections(unittest.TestCase):
    def test_cases(self):
        rows=list(check())
        self.assertEqual(len(rows),45)
        self.assertEqual([row for row in rows if not row['ok']],[])

    def test_collisions(self):
        # Batch with opt-outs, stale pricing requests and repeated uploads.
        stops=[r['reply'] for r in cases() if r['expected']=='stop']
        for order in permutations(range(3)):
            batch=[]
            for j,text in enumerate(stops):
                replies=[text,'How much will the pilot cost?',text]
                batch.append(dict(lead='c'+str(j),attempts=['one'],events=[['one','bounce']],
                                  verified=[replies[k] for k in order]))
            output=decide(evidence(batch))
            self.assertEqual(output['sent'],0)
            for item in output['queue']:
                self.assertEqual(item['action'],'suppress_contact')
                self.assertFalse(item['draft'])

    def test_separate_clause(self):
        self.assertEqual(classify("I can opt out of the meeting. Please don’t email me again."),'stop')
        for text in ('Take me off the meeting','I want to opt out of the demo','Remove me from the calendar'):
            self.assertEqual(classify(text),'review')

    def test_file_adapter(self):
        with TemporaryDirectory() as d:
            root=Path(d)/'fixture'
            sample(root)
            f=root/'case-002'/'verified.txt'
            f.write_text('Can we schedule a demo?\nNão me mande mais mensagens.\n',encoding='utf-8')
            rows=intake(root)
            self.assertEqual(rows[1]['signals'],['meeting','stop'])
            self.assertNotIn('mande',str(rows))
            action=decide(evidence(rows))['queue'][1]
            self.assertEqual(action['action'],'suppress_contact')
            self.assertFalse(action['draft'])
