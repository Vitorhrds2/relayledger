"""Offline first pass. All inputs are untrusted. Never sends, retries or opens URLs."""
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
import re

@dataclass(frozen=True)
class Attempt:
    lead: str
    message: str
    recipient: str

def reports(raw):
    """Match only structured reports with one encapsulated original Message-ID."""
    if len(raw)>512_000: return []
    m=BytesParser(policy=policy.default).parsebytes(raw)
    if m.get_content_type()!='multipart/report' or m.get_param('report-type')!='delivery-status':
        return []
    sections=list(m.iter_parts())
    ds=[part for part in sections if part.get_content_type()=='message/delivery-status']
    orig=[part for part in sections if part.get_content_type() in ('message/rfc822','text/rfc822-headers')]
    if len(ds)!=1 or len(orig)!=1: return []
    src=orig[0]
    if src.is_multipart():
        if len(src.get_payload())!=1: return []
        attached=src.get_payload(0)
    else:
        attached=BytesParser(policy=policy.default).parsebytes(src.get_payload(decode=True) or b'',headersonly=True)
    ids=attached.get_all('Message-ID',[])
    if len(ids)!=1 or not re.fullmatch(r'<[^<>\s]+@[^<>\s]+>',str(ids[0])):return []
    out=[]
    if not ds[0].is_multipart():return []
    for block in ds[0].get_payload()[1:]:
        fields=['Final-Recipient','Action','Status']
        if any(len(block.get_all(f,[]))!=1 for f in fields):continue
        dst,action,status=(str(block[f]).strip() for f in fields)
        kind,sep,to=dst.partition(';')
        if not sep or kind.strip().lower()!='rfc822':continue
        if not re.fullmatch(r'[245]\.\d{1,3}\.\d{1,3}',status):continue
        code={('failed','5'):'failure_report',('delayed','4'):'delayed',
              ('delivered','2'):'delivery_report'}.get((action.lower(),status[0]))
        if code:out.append((str(ids[0]),to.strip(),code))
    return out

def reconcile(attempts, messages, confirmed_replies=()):
    """A reply can only be marked by a human or other verified upstream process."""
    index={}
    for a in attempts:
        key=(a.message,a.recipient)
        if key in index or not all([a.message,a.lead,a.recipient]):raise ValueError('ambiguous attempt')
        index[key]=a.lead
    signals={key:set() for key in index}
    unmatched=0
    for raw in messages:
        results=reports(raw)
        if not results: unmatched+=1
        for mid,addr,code in results:
            if (mid,addr) not in index:unmatched+=1
            else:signals[mid,addr].add(code)
    actions={}
    verified=set(confirmed_replies)
    for lead in sorted(set(index.values())):
        evidence=[signals[k] for k in index if index[k]==lead]
        if lead in verified:action='review_reply'
        elif any(len(e-{'delayed'})>1 for e in evidence):action='review_conflict'
        elif any('delivery_report' in e for e in evidence):action='await_reply'
        elif any(not e for e in evidence):action='await_evidence'
        elif any(e=={'delayed'} for e in evidence):action='wait_for_mail_server'
        else:action='verify_alternate_contact'
        actions[lead]=action
    return dict(actions=actions,unmatched=unmatched)
