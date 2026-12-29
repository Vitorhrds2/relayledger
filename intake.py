"""Convert an operator-prepared folder to an anonymous, replayable input."""
import csv, io, json, re, sys
from pathlib import Path
from ledger import reports, Attempt
from agent import classify
from synthetic import report

CODES={'failure_report':'bounce','delayed':'delay','delivery_report':'delivery'}

def read(path, maximum=512000):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Use regular files only')
    with path.open('rb') as f:
        data=f.read(maximum+1)
    if len(data)>maximum:
        raise ValueError('Input too large')
    return data

def intake(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Expected a folder')
    cases=sorted(root.iterdir())
    if not 1<=len(cases)<=100: raise ValueError('Expected 1–100 case folders')
    batch=[]
    known=set()
    for folder in cases:
        if folder.is_symlink() or not folder.is_dir() or not re.fullmatch(r'case-[0-9]{3}', folder.name):
            raise ValueError('Expected case-NNN')
        manifest=read(folder/'attempts.csv',16000).decode('utf-8-sig')
        records=csv.reader(io.StringIO(manifest),strict=True)
        if next(records,None)!=['message_id','recipient']:raise ValueError('Check CSV header')
        ids={}
        for mid,to in records:
            if not re.fullmatch(r'<[^<>\s@]+@[^<>\s@]+>',mid) or not re.fullmatch(r'[^@\s]+@[^@\s]+',to):
                raise ValueError('Check Message-ID and recipient')
            key=(mid,to)
            if key in known:raise ValueError('Repeated attempt')
            known.add(key)
            ids[key]='a'+str(len(ids)+1)
        if not 1<=len(ids)<=25:raise ValueError('Expected 1–25 distinct attempts')
        events=[]
        unknown=0
        labels=[]
        inputs=sorted(folder.iterdir())
        if len(inputs)>102:raise ValueError('Too many files')
        for path in inputs:
            if path.name=='attempts.csv':continue
            if path.name=='verified.txt':
                lines=read(path,32000).decode().splitlines()
                if not 1<=len(lines)<=20 or any(not s.strip() or len(s)>400 for s in lines):
                    raise ValueError('Check verified replies')
                labels=sorted(set(map(classify,lines)))
                continue
            if path.suffix.lower()!='.eml':raise ValueError('Unexpected input')
            raw=read(path)
            parts=reports(raw)
            if not parts:unknown+=1
            for mid,to,kind in parts:
                alias=ids.get((mid,to))
                if alias:events.append([alias,CODES[kind]])
                else:unknown+=1
            if len(events)+unknown>100:raise ValueError('Too many events')
        batch.append(dict(lead=folder.name,attempts=list(ids.values()),events=sorted(events),
                          verified=[],signals=labels,unresolved=unknown))
    return batch

def sample(root):
    root.mkdir()
    jobs=[
      (['bounce','delay','bounce'],None),
      (['delivery'],'Can we book a demo?'),
      (['bounce'],'Please send a price quote.\nUnsubscribe me.'),
      (['bounce','unknown'],None),
      (['delivery','bounce'],None),
      (['delay','delivery'],'What are the rates and fees?')]
    for i,(events,reply) in enumerate(jobs,1):
        p=root/f'case-{i:03d}'
        p.mkdir()
        refs=[Attempt(p.name,f'<ticket-{i}-{j}@sender.test>',f'team-{j}@private-{i}.test') for j in range(2 if i==1 else 1)]
        with (p/'attempts.csv').open('w',newline='') as f:
            w=csv.writer(f)
            w.writerow(['message_id','recipient'])
            w.writerows((r.message,r.recipient) for r in refs)
        if reply:(p/'verified.txt').write_text(reply+'\n')
        for n,kind in enumerate(events):
            ref=refs[n%len(refs)]
            if kind=='unknown':
                ref=Attempt(p.name,ref.message,'other@private.test')
                kind='delivery'
            action,status={'delivery':('delivered','2.0.0'),'bounce':('failed','5.1.1'),'delay':('delayed','4.2.2')}[kind]
            (p/f'event-{n}.eml').write_bytes(report(ref,action,status,'message/rfc822' if n%2 else 'text/rfc822-headers'))

if __name__=='__main__':
    try:
        if len(sys.argv)==3 and sys.argv[1]=='sample':sample(Path(sys.argv[2]))
        elif len(sys.argv)==2:print(json.dumps(intake(Path(sys.argv[1])),separators=(',',':')))
        else:raise ValueError()
    except Exception:
        sys.exit('Cannot process bundle. Check the format, limits and file types in README.md.')
