"""Mixed messages that reached draft review in the second development round."""
import unittest
from agent import classify
from batch import evidence,decide

PREFACE='Can we book a demo? '
WITHDRAWALS=[
    'Take my email off your list.', 'Please take my address off your mailing list.',
    'Take our e-mail addresses off this list.', 'Kindly cease all communications.',
    'Retirem meu contato da lista.', 'Me descadastrem.', 'Excluir meu e-mail.',
    'Deixem de me enviar mensagens.', 'Me descadastre, por favor.',
    'Eliminad mi correo de la lista.', 'No me vuelvan a escribir.', 'Elimine mi dirección de correo.',
]
UNCLEAR=[
    'Do not take my email off your list.', 'How do I take my address off your mailing list?',
    'Não me descadastrem.', 'No elimine mi correo de la lista.', 'Cease the demo after five minutes.',
    'Não excluam meu contato da lista.', 'If I switch plans, will you take my email off your list?',
    'She wrote "Please take my email off your list".',
]
class WithdrawalTest(unittest.TestCase):
    def test_objections_before_and_after_a_request(self):
        for text in WITHDRAWALS:
            for message in (PREFACE+text, text+' '+PREFACE):
                with self.subTest(message=message):
                    self.assertEqual(classify(message),'stop')
    def test_review_scope_and_negation(self):
        for text in UNCLEAR:
            with self.subTest(message=text):
                self.assertEqual(classify(PREFACE+text),'review')
    def test_no_templates(self):
        batch=[dict(lead='lead-'+str(i),verified=['How much will this cost? '+s],attempts=['a'],events=[])
               for i,s in enumerate(WITHDRAWALS+UNCLEAR)]
        result=decide(evidence(batch))
        self.assertFalse(any(row['draft'] for row in result['queue']))
        self.assertEqual(result['sent'],0)
    def test_do_not_overblock(self):
        self.assertEqual(classify('Can we book a demo? Please take your time.'),'meeting')
        self.assertEqual(classify('What is your price for a mailing list?'),'price')

if __name__=='__main__':
    print('Meeting request followed by each of 12 opt-outs')
    from collections import Counter
    print(dict(Counter(classify(PREFACE+t) for t in WITHDRAWALS)))
    unittest.main()
