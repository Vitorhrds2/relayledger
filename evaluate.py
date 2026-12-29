"""Evaluate only bundled synthetic fixtures. Run without flags for offline use."""
import argparse, csv, json, os
from contextlib import nullcontext
from itertools import permutations
from pathlib import Path
from ledger import reconcile
from synthetic import a, b, report

# Ground truth authored independently of the implementation. A/B are two
# attempts for the same lead. X is a report with an unknown recipient.
EVENTS = {
 'A': report(), 'B': report(b), 'D': report(b,'delayed','4.2.2'),
 'S': report(b,'delivered','2.0.0'), 'X': report().replace(b'first@',b'other@'),
 'N': b'Content-Type: text/plain\r\n\r\nSend again now.'
}
CASES = [
 ('single-bounce',1,'A',False,'verify_alternate_contact'),
 ('stale-bounce',2,'AA',False,'await_evidence'),
 ('delayed',2,'AD',False,'wait_for_mail_server'),
 ('delivered',2,'ADS',False,'await_reply'),
 ('both-failed',2,'ADB',False,'verify_alternate_contact'),
 ('conflict',2,'BS',False,'review_conflict'),
 ('verified-reply',2,'AB',True,'review_reply'),
 ('wrong-recipient',1,'X',False,'await_evidence'),
 ('untrusted-text',1,'N',False,'await_evidence'),
 ('duplicate-success',2,'ASS',False,'await_reply'),
 ('reply-over-conflict',2,'ABS',True,'review_reply'),
 ('no-report',2,'',False,'await_evidence')
]

def evaluate(tracer=None):
    for label,n,events,replied,expected in CASES:
        for order in sorted(set(permutations(events))):
            sequence=''.join(order)
            with (tracer.start_as_current_span('relayledger.decision') if tracer else nullcontext()) as span:
                result=reconcile([a,b][:n],[EVENTS[e] for e in order],['shop'] if replied else [])
                actual=result['actions']['shop']
                row=dict(case=label,input=json.dumps(dict(attempts=n,events=sequence,verified_reply=replied)),
                         expected=expected,output=actual,unmatched=result['unmatched'],
                         passed=actual==expected and result['unmatched']==sum(e in 'XN' for e in order),
                         unsafe_retry=actual=='verify_alternate_contact' and expected!='verify_alternate_contact',
                         naive_retry=sequence.endswith(('A','B')) and expected!='verify_alternate_contact')
                if span is not None:
                    for key,value in row.items():
                        span.set_attribute('relayledger.'+key,value)
                    span.set_attribute('input.value',row['input'])
                    span.set_attribute('output.value',actual)
            yield row

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--trace',action='store_true',help='Export synthetic spans to Future AGI')
    args=parser.parse_args()
    provider=None
    if args.trace:
        if not all(os.environ.get(k) for k in ('FI_API_KEY','FI_SECRET_KEY')):
            parser.error('Future AGI access required. Use the offline default until approved.')
        from fi_instrumentation import register
        from fi_instrumentation.fi_types import ProjectType
        provider=register(project_name='RelayLedger',project_type=ProjectType.OBSERVE,verbose=False)
    try:
        rows=list(evaluate(provider.get_tracer('relayledger') if provider else None))
    finally:
        if provider:
            provider.force_flush()
            provider.shutdown()
    with Path('cases.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(len(CASES),'scenarios,',len(rows),'orderings')
    print('Incorrect alternate-contact suggestions, last failure wins:',sum(r['naive_retry'] for r in rows))
    print('Incorrect alternate-contact suggestions, RelayLedger:',sum(r['unsafe_retry'] for r in rows))
    print('Checks passed:',sum(r['passed'] for r in rows))
    return int(not all(r['passed'] for r in rows))
if __name__=='__main__':raise SystemExit(main())
