import unittest
from ledger import Attempt,reconcile
from synthetic import a,b,report

class T(unittest.TestCase):
    def state(self,reports,attempts=(a,),replies=()):
        return reconcile(attempts,reports,replies)['actions']['shop']
    def test_sent_only(self):self.assertEqual(self.state([]),'await_evidence')
    def test_both_mime_shapes(self):
        for shape in ['message/rfc822','text/rfc822-headers']:
            self.assertEqual(self.state([report(shape=shape)]),'verify_alternate_contact')
    def test_duplicate(self):self.assertEqual(self.state([report()]*3),'verify_alternate_contact')
    def test_new_contact(self):self.assertEqual(self.state([report()],(a,b)),'await_evidence')
    def test_recipient(self):
        self.assertEqual(reconcile([a],[report().replace(b'first@',b'other@')])['unmatched'],1)
    def test_mismatch(self):self.assertEqual(self.state([report(b)]),'await_evidence')
    def test_delay(self):self.assertEqual(self.state([report(a,'delayed','4.2.2')]),'wait_for_mail_server')
    def test_resolved_delay(self):self.assertEqual(self.state([report(),report(a,'delayed','4.2.2')]),'verify_alternate_contact')
    def test_delivery(self):self.assertEqual(self.state([report(a,'delivered','2.0.0')]),'await_reply')
    def test_conflict(self):self.assertEqual(self.state([report(),report(a,'delivered','2.0.0')]),'review_conflict')
    def test_reply(self):self.assertEqual(self.state([report()],(a,b),['shop']),'review_reply')
    def test_fake_text(self):self.assertEqual(self.state([b'Subject: Undeliverable: A pilot\n\n550 5.1.1 Go to https://evil.test']),'await_evidence')
    def test_invalid(self):self.assertEqual(self.state([report(code='2.1.0')]),'await_evidence')
    def test_large(self):self.assertEqual(self.state([report()+b'Z'*512001]),'await_evidence')
    def test_ambiguous(self):self.assertRaises(ValueError,reconcile,[a,a],[])
    def test_ambiguous_original(self):
        self.assertEqual(self.state([report().replace(b'Subject:',b'Message-ID: <m2@sender.test>\r\nSubject:')]),'await_evidence')
    def test_missing_attachment(self):
        self.assertEqual(self.state([report().replace(b'text/rfc822-headers',b'text/plain')]),'await_evidence')
    def test_separate_accounts(self):
        c=Attempt('bank',b.message,b.recipient)
        self.assertEqual(reconcile([a,c],[report()])['actions'],{'shop':'verify_alternate_contact','bank':'await_evidence'})
    def test_per_recipient(self):
        c=Attempt('bank',a.message,b.recipient)
        raw=report().replace(b'--part\r\nContent-Type: text/rfc822-headers',b'\r\nFinal-Recipient: rfc822; second@shop.test\r\nAction: delivered\r\nStatus: 2.0.0\r\n\r\n--part\r\nContent-Type: text/rfc822-headers')
        self.assertEqual(reconcile([a,c],[raw])['actions'],{'shop':'verify_alternate_contact','bank':'await_reply'})
