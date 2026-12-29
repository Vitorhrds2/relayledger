"""One replacement worker on abrupt loss. Publish only a verified snapshot."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

from intake import intake

ROOT = Path(__file__).resolve().parent
FAULTS = ('inspect', 'decide', 'write', 'persist', 'result')

def worker(batch, dest, fault):
    return subprocess.run(
        ['node', 'worker.mjs', str(dest.resolve()), fault or ''],
        input=json.dumps(batch), env={'PATH': os.environ['PATH']},
        cwd=ROOT, capture_output=True, text=True, timeout=100)

def verify(batch, dest, result):
    # Folder intake emits only ASCII labels, integers and arrays of the same.
    job = sha256(json.dumps([3, batch], separators=(',', ':')).encode()).hexdigest()
    directory = dest / job
    receipt = json.loads((directory / 'receipt.json').read_bytes())
    queue = (directory / 'queue.json').read_bytes()
    data = json.loads(result.stdout)
    if (receipt != dict(job=job, digest=sha256(queue).hexdigest()) or
        data != json.loads(queue) or data['sent'] != 0 or
        [r['lead'] for r in data['queue']] != [r['lead'] for r in batch]):
        raise RuntimeError('Invalid result or receipt')
    return dict(receipt=receipt, **data)

def supervise(source, dest, fault=None, launch=worker):
    source, dest = source.absolute(), dest.absolute()
    if source.resolve() in (dest.resolve(), *dest.resolve().parents):
        raise ValueError('Output must be outside the input folder')
    if fault is not None and (fault not in FAULTS or dest.exists()):
        raise ValueError('Choose an unused rehearsal directory and a valid stage')
    first = intake(source)
    for attempt in range(2):
        batch = intake(source) if attempt else first
        result = launch(batch, dest, None if attempt else fault)
        if attempt == 0 and fault and result.returncode != -signal.SIGKILL:
            raise RuntimeError('The rehearsal did not reach the requested interruption')
        if result.returncode == -signal.SIGKILL and attempt == 0:
            print('Worker lost. Checking current evidence before one retry.', file=sys.stderr)
            continue
        if result.returncode:
            raise RuntimeError('Worker stopped. No review released.')
        output = verify(batch, dest, result)
        if intake(source) != batch:
            raise RuntimeError('Evidence changed during processing. Run again for a fresh review.')
        return dict(restarts=attempt, revised=batch != first, **output)

if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source', type=Path)
    cli.add_argument('dest', type=Path)
    cli.add_argument('--rehearse', choices=FAULTS)
    args = cli.parse_args()
    print(json.dumps(supervise(args.source, args.dest, args.rehearse), indent=2))
