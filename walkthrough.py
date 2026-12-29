"""Replay a synthetic review and print its evidence. Does not send or export mail."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import signal
import time
import sys
from intake import sample, intake
from supervise import supervise, worker
from verify_hosted import verify
from agent import classify
from test_withdrawals import WITHDRAWALS, PREFACE, UNCLEAR

def require(valid, label):
    if not valid:
        raise RuntimeError(label)

def walkthrough(emit):
    """Each callback runs after the corresponding local observation."""
    with TemporaryDirectory() as root:
        source = Path(root)/'mail'
        dest = Path(root)/'runs'
        sample(source)
        lead = source/'case-002'
        reply = lead/'verified.txt'
        first = intake(source)
        emit('input', dict(batch=first,reply=reply.read_text().strip(),
            reports=len(list(source.glob('*/*.eml'))),
            example=(lead/'event-0.eml').read_text().splitlines()))
        entries=[]
        def record(batch, base, fault):
            start=time.monotonic()
            result=worker(batch,base,fault)
            delay=round(time.monotonic()-start,3)
            folder,=base.iterdir()
            queue=(folder/'queue.json').read_bytes()
            steps=(folder/'steps.log').read_text().splitlines()
            saved=(folder/'receipt.json').is_file()
            if fault:
                require(result.returncode==-signal.SIGKILL and not saved, 'No valid interruption')
                require(steps[-1]=='created', 'Queue not created')
                checkpoint=json.loads((folder/'checkpoint.json').read_bytes())['completedNodeIds']
                require('decide' in checkpoint and 'persist' not in checkpoint, 'Fault timing')
            else:
                require(result.returncode==0 and saved and steps[-1]=='reused', 'Missing recovery')
                require(entries==[queue], 'Queue content changed')
                checkpoint=None
            entries.append(queue)
            emit('interrupted' if fault else 'recovered',dict(steps=steps,job=folder.name,
                status=result.returncode,receipt=saved,digest=sha256(queue).hexdigest(),
                elapsed=delay,checkpoint=checkpoint))
            return result
        result=supervise(source,dest,'write',launch=record)
        require(len(entries)==2 and result['restarts']==1, 'Retry count')
        require(result['queue'][1]['action']=='review_meeting','Expected a draft')
        emit('review',result)
        # This is a new operator-verified message, never text taken from a bounce.
        with reply.open('a') as f:
            f.write('Please take my address off your mailing list.\n')
        emit('objection',dict(messages=reply.read_text().splitlines()))
        updated=supervise(source,dest)
        require(updated['receipt']['job']!=result['receipt']['job'], 'Stale job')
        require(updated['queue'][1]['action']=='suppress_contact' and
                updated['queue'][1]['draft']=='', 'Draft still active')
        require((dest/result['receipt']['job']/'queue.json').read_bytes()==entries[0], 'History altered')
        emit('revised',updated)
        mixed=[classify(PREFACE+t) for t in WITHDRAWALS]
        ambiguous=[classify(PREFACE+t) for t in UNCLEAR]
        require(set(mixed)=={'stop'} and set(ambiguous)=={'review'}, 'Unexpected classification')
        emit('consent',dict(withdrawals=mixed,ambiguous=ambiguous,example=PREFACE+WITHDRAWALS[1]))
        results,recovered=verify()
        emit('evaluation',dict(scores=results,recovered=recovered))

if __name__=='__main__':
    def emit(event,data):
        print(json.dumps(dict(event=event,data=data)),flush=True)
    walkthrough(emit)
