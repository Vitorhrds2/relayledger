"""Local adapter. Only synthetic identifiers are turned into .test addresses."""
import json, re, sys
from agent import DRAFTS, classify
from ledger import Attempt, reconcile
from synthetic import report

CODES = {'bounce':('failed','5.1.1'), 'delay':('delayed','4.2.2'), 'delivery':('delivered','2.0.0')}

def identifier(value):
    if type(value)!=str or not re.fullmatch('[a-z][a-z0-9-]{0,39}', value):
        raise ValueError("Use short synthetic lowercase identifiers")
    return value

def evidence(batch):
    if not isinstance(batch,list) or not 1<=len(batch)<=100:
        raise ValueError("Expected 1-100 synthetic cases")
    rows={}
    for case in batch:
        fields={'lead','attempts','events','verified'}
        if not isinstance(case,dict) or set(case) not in (fields,fields|{'signals','unresolved'}):
            raise ValueError('Unexpected fields')
        missing=case.get('unresolved',0)
        signals=case.get('signals',[])
        if type(missing)!=int or not 0<=missing<=100 or type(signals)!=list or len(signals)>4:
            raise ValueError('Bad normalized evidence')
        if any(label not in ('stop','price','meeting','review') for label in signals):
            raise ValueError('Bad intent')
        if 'signals' in case and (case['verified'] or not re.fullmatch('case-[0-9]{3}',case['lead'])):
            raise ValueError('Ambiguous reply source')
        lead=identifier(case['lead'])
        if lead in rows:raise ValueError("Duplicate lead")
        ids=case['attempts']
        if type(ids)!=list or not 1<=len(ids)<=25:raise ValueError("Missing or excess attempts")
        def attempt(k):
            return Attempt(lead,f'<{identifier(k)}@{lead}.test>',f'{k}@{lead}.test')
        attempts=[attempt(k) for k in ids]
        events=case['events']
        if type(events)!=list or len(events)>100:raise ValueError("Invalid events")
        raw=[]
        for event in events:
            if type(event)!=list or len(event)!=2:raise ValueError('Bad event')
            k,signal=event
            if signal not in CODES:raise ValueError("Unsupported report")
            raw.append(report(attempt(k),*CODES[signal]))
        verified=case['verified']
        if type(verified)!=list or len(verified)>20 or not all(type(s)==str and 0<len(s)<=400 for s in verified):
            raise ValueError("Expected short synthetic replies")
        result=reconcile(attempts,raw,[lead] if verified or signals else [])
        result["unmatched"]+=missing
        action=result['actions'][lead]
        if action=='verify_alternate_contact' and result['unmatched']:action='review_unmatched'
        rows[lead]=dict(action=action,unmatched=result['unmatched'],intents=sorted(set(map(classify,verified))|set(signals)))
    return rows

def decide(rows):
    output=[]
    for lead,row in sorted(rows.items()):
        action=row['action']
        labels=row['intents']
        if 'stop' in labels:action='suppress_contact'
        elif labels:action='review_'+labels[0] if len(labels)==1 and labels[0] in DRAFTS else 'review_manually'
        draft=DRAFTS.get(action.removeprefix('review_'),'')
        output.append(dict(lead=lead,action=action,unmatched=row['unmatched'],draft=draft))
    return dict(queue=output,sent=0)

if __name__=='__main__':
    print(json.dumps({'inspect':evidence,'plan':decide}[sys.argv[1]](json.load(sys.stdin)),sort_keys=True))
