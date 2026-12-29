import unittest
from itertools import permutations
from agent import classify,replay

class Decisions(unittest.TestCase):
    def test_held_out(self):
        for text,label in [('What is your price','price'),('Cost?','price'),('A call tomorrow?','meeting'),
                           ('How about a demo?','meeting'),('Can I get a price and a demo?','review'),
                           ("Don't schedule a call",'review'),('Please confirm.','review'),('Stop now','stop')]:
            with self.subTest(text=text): self.assertEqual(classify(text),label)

    def test_late_event(self):
        for key in ['A','B','D','S','X','N','mixed','meeting','stop']:
            state=replay(['price','approve',key])
            self.assertFalse(state['approved'])
            self.assertIn('expired',state['log'][-1]['event'])
            self.assertEqual(state['sent'],0)
        self.assertTrue(replay(['price','approve','price'])['approved'])

    def test_stop(self):
        for seq in permutations(['price','meeting','stop','S']):
            state=replay(list(seq))
            self.assertEqual(state['action'],'suppress_contact')
            self.assertFalse(state['draft'])
            self.assertRaises(ValueError,replay,list(seq)+['approve'])

    def test_mixed(self):
        for seq in [['mixed'],['price','meeting'],['meeting','price']]:
            self.assertEqual(replay(seq)['action'],'review_manually')
            self.assertRaises(ValueError,replay,seq+['approve'])

    def test_reports(self):
        for seq,expected in [('A','await_evidence'),('AD','wait_for_mail_server'),
                             ('AS','await_reply'),('SB','review_conflict'),('AB','verify_alternate_contact'),
                             ('ABN','review_unmatched'),('ABX','review_unmatched')]:
            result=replay(list(seq))
            self.assertEqual(result['action'],expected)
            self.assertFalse(result['draft'])

    def test_invalid(self):
        for seq in [['approve'],['arbitrary text'],['price']*31,{},[None]]:
            self.assertRaises(ValueError,replay,seq)

    def test_synthetic_trace(self):
        from contextlib import contextmanager
        from trace_demo import STEPS,run
        from unittest.mock import patch
        from agent import Agent
        rows,stack,observed=[],[],[]
        class Recorder:
            @contextmanager
            def start_as_current_span(self,name):
                rows.append(dict(name=name,parent=stack[-1]["name"] if stack else None))
                stack.append(rows[-1])
                try:
                    yield self
                finally:
                    stack.pop()
            def set_attribute(self,k,v):
                stack[-1][k]=v
        original=Agent.step
        def check(agent,key):
            observed.append(tuple(d["name"] for d in stack))
            return original(agent,key)
        with patch.object(Agent,"step",check):
            result=run(Recorder())
        self.assertEqual(result,run())
        self.assertEqual(stack,[])
        self.assertEqual(observed,[("relayledger.review","relayledger.agent")]*len(STEPS))
        root,*children=rows
        self.assertIsNone(root["parent"])
        self.assertEqual(root["relayledger.steps"],len(STEPS))
        self.assertEqual(root["output.value"],"suppress_contact")
        self.assertEqual([row['input.value'] for row in children],STEPS)
        self.assertEqual([row['relayledger.index'] for row in children],list(range(1,8)))
        self.assertEqual([row['relayledger.approved'] for row in children],[False,False,False,True,True,False,False])
        self.assertTrue(all(row['relayledger.sent']==0 for row in rows))
        self.assertNotIn("@",str(rows))
        self.assertNotIn("quote together",str(rows))
        with self.assertRaises(ValueError):
            replay(["price","untrusted email body"],Recorder())
        self.assertEqual(len(rows),8)
