"""Generate paired synthetic decisions for exact-match evaluation in Future AGI."""
import csv
import json
from pathlib import Path
from evaluate import evaluate

def paired():
    def classify(value):
        return 'check' if value else 'hold'
    for case in evaluate():
        d = json.loads(case['input'])
        seq = d['events']
        reference = classify(case['expected'] == 'verify_alternate_contact')
        for policy, check in [('last_notice',seq.endswith(('A','B'))),
                              ('ledger',case['output'] == 'verify_alternate_contact')]:
            yield dict(case_id=case['case']+'_'+(seq or 'NONE'), policy=policy,
                       input='Attempts {} / events {} / verified reply {}'.format(
                           d['attempts'],seq or 'none','yes' if d['verified_reply'] else 'no'),
                       expected=reference, output=classify(check))

if __name__=='__main__':
    rows=list(paired())
    with Path('paired.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for policy in ('last_notice','ledger'):
        p=[r for r in rows if r['policy']==policy]
        print(policy,sum(r['expected']==r['output'] for r in p),'/',len(p))
