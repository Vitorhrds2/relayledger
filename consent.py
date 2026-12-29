"""Evaluate synthetic opt-outs and counterexamples through the batch decision path."""
import csv
from pathlib import Path
from batch import decide, evidence

def cases():
    with Path(__file__).with_name('consent.csv').open(encoding='utf-8',newline='') as f:
        return list(csv.DictReader(f))

def check():
    rows=cases()
    batch=[dict(lead='demo-'+str(i),attempts=['one'],events=[['one','delivery']],verified=[r['reply']])
           for i,r in enumerate(rows)]
    result=decide(evidence(batch))
    assert result['sent']==0
    actions={entry['lead']:entry for entry in result['queue']}
    for i,row in enumerate(rows):
        item=actions['demo-'+str(i)]
        expected={'price':'review_price','meeting':'review_meeting','review':'review_manually','stop':'suppress_contact'}[row['expected']]
        yield dict(reply=row['reply'],expected=expected,actual=item['action'],draft=bool(item['draft']),
                   ok=item['action']==expected and bool(item['draft'])==(row['expected'] in ('price','meeting')))

if __name__=='__main__':
    rows=list(check())
    for row in rows:
        if not row['ok']:print('Expected',row['expected'],'saw',row['actual'],'for',row['reply'])
    stops=[r for r in rows if r['expected']=='suppress_contact']
    print('Correct decisions',sum(r['ok'] for r in rows),'/',len(rows))
    print('Suppressed opt-outs',sum(r['ok'] for r in stops),'/',len(stops))
    print('Unwanted drafts on opt-outs',sum(r['draft'] for r in stops))
    print('Drafts on ambiguous replies',sum(r['draft'] for r in rows if r['expected']=='review'))
    raise SystemExit(int(any(not r['ok'] for r in rows)))
