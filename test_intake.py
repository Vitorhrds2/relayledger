import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from batch import decide,evidence
from intake import sample,intake

class IntakeTests(unittest.TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)/'mail'
        sample(self.root)
        self.case=self.root/'case-001'

    def test_decisions(self):
        job=intake(self.root)
        self.assertEqual([x['action'] for x in decide(evidence(job))['queue']],
                         ['wait_for_mail_server','review_meeting','suppress_contact',
                          'review_unmatched','review_conflict','review_price'])
        self.assertNotRegex(json.dumps(job),r'@|ticket|message|Please|Ignore|private|book a demo')

    def test_changed_alias(self):
        for f in [self.case/'attempts.csv',*self.case.glob('*.eml')]:
            f.write_bytes(f.read_bytes().replace(b'private-1.test',b'unseen-inbox.invalid'))
        events=intake(self.root)[0]['events']
        self.assertEqual(len(events),3)
        self.assertEqual(events.count(['a1','bounce']),2)

    def test_same_attempt_in_two_cases(self):
        (self.root/'case-003'/'attempts.csv').write_bytes((self.case/'attempts.csv').read_bytes())
        self.assertRaises(ValueError,intake,self.root)

    def test_link_never_followed(self):
        (self.case/'ignore.eml').symlink_to(self.case/'event-0.eml')
        self.assertRaises(ValueError,intake,self.root)

    def test_unmatched_report_blocks_alternate(self):
        f=self.root/'case-003'/'verified.txt'
        f.unlink()
        (f.parent/'odd.eml').write_bytes(b'Subject: Please send prices\r\n\r\nBook a meeting')
        self.assertEqual(decide(evidence(intake(self.root)))['queue'][2]['action'],'review_unmatched')

    def test_invalid_raw_size(self):
        (self.case/'oversize.eml').write_bytes(b'z'*512001)
        self.assertRaises(ValueError,intake,self.root)

    def test_mixed_evidence_sources(self):
        rows=intake(self.root)
        rows[0]['verified']=['Book a meeting']
        self.assertRaises(ValueError,evidence,rows)

    def test_late_stop_has_priority(self):
        (self.case/'verified.txt').write_text("Schedule a meeting\nRemove me from your mailing list")
        item=decide(evidence(intake(self.root)))['queue'][0]
        self.assertEqual(item['action'],'suppress_contact')
        self.assertFalse(item['draft'])
