"""Force one local process interruption and show the evidence to a reviewer."""
import hashlib, json, os, signal, subprocess, sys, tempfile
from html import escape
from pathlib import Path
from intake import sample, intake
from batch import decide,evidence

ROOT=Path(__file__).resolve().parent
INTERRUPT="""
import {readFileSync} from 'node:fs'
import {run} from './workflow.mjs'
const batch=JSON.parse(readFileSync(0,'utf8'))
await run(batch,process.argv[1],()=>process.kill(process.pid,'SIGKILL'))
"""
def check(flag):
    if not flag:raise RuntimeError('Recovery could not be verified')

def rehearse(folder,out):
    job=intake(folder)
    expected=decide(evidence(job))
    settings=dict(cwd=ROOT,text=True,capture_output=True,env={'PATH':os.environ['PATH']},timeout=100)
    started=subprocess.run(['node','--input-type=module','-e',INTERRUPT,str(out)],
                           input=json.dumps(job),**settings)
    check(started.returncode==-signal.SIGKILL)
    work,=out.iterdir()
    queue=work/'queue.json'
    first=queue.read_bytes()
    completed=json.loads((work/'checkpoint.json').read_text())['completedNodeIds']
    check('decide' in completed and 'persist' not in completed and not (work/'receipt.json').exists())
    final=subprocess.run(['node','workflow.mjs','--folder',str(folder),str(out)],**settings)
    check(final.returncode==0 and list(out.iterdir())==[work])
    receipt=json.loads((work/'receipt.json').read_text())
    steps=(work/'steps.log').read_text().splitlines()
    check(steps==['inspect_reports','plan_review','save_queue','created','resume','save_queue','reused'])
    check(first==queue.read_bytes() and json.loads(first)==expected==json.loads(final.stdout))
    check(receipt['job']==work.name and hashlib.sha256(first).hexdigest()==receipt['digest'])
    return job,expected,receipt,steps

def render(job,result,receipt,steps):
    groups={x['lead']:x for x in job}
    cards=[]
    for row in result['queue']:
        g=groups[row['lead']]
        facts=[a.upper()+' / '+b for a,b in g['events']]
        facts+=['reply / '+x for x in g['signals']]
        if g['unresolved']:facts.append(str(g['unresolved'])+' unmatched')
        draft=('<p>'+escape(row['draft'])+'</p>') if row['draft'] else ''
        action=row['action'].replace('_',' ').capitalize()
        cards.append('<details><summary><b>'+escape(row['lead'])+'</b><strong>'+escape(action)+'</strong><span>'+
                     str(len(g['attempts']))+' attempted</span></summary><section>'+
                     ''.join('<i>'+escape(f)+'</i>' for f in facts or ['No report yet'])+draft+'</section></details>')
    metrics=[('Cases',len(cards)),('Queues created',steps.count('created')),('Reused',steps.count('reused')),('Emails sent',result['sent'])]
    html=(ROOT/'proof.html').read_text()
    for name,content in [('metrics',''.join(f'<div><b>{n}</b>{label}</div>' for label,n in metrics)),
                          ('rows',''.join(cards)),('digest',receipt['digest']),('job',receipt['job']),
                          ('trace',' → '.join(steps))]:
        html=html.replace('@@'+name+'@@',content)
    return html

if __name__=='__main__':
    if len(sys.argv)>2:sys.exit('Usage: python3 -B rehearse.py [case-directory]')
    with tempfile.TemporaryDirectory() as temp:
        tmp=Path(temp).resolve()
        folder=Path(sys.argv[1]).absolute() if len(sys.argv)>1 else tmp/'mail'
        if len(sys.argv)==1:sample(folder)
        results=rehearse(folder,tmp/'runs')
        print(render(*results))
