"""Reconcile two frozen Future AGI exports with a fresh synthetic policy run."""
import argparse
import csv
from pathlib import Path
from paired import paired

BASE = Path(__file__).resolve().parent
FIELDS = ['case_id', 'policy', 'input', 'expected', 'output']
LIMIT = 'Rate limit reached. Please try again later or upgrade your plan.'


def read_export(path, metric, required, allow_limit):
    seen, scores = set(), {}
    with Path(path).open(encoding='utf-8-sig', newline='') as handle:
        reader = csv.reader(handle, strict=True)
        if next(reader, None) != FIELDS + [metric, metric + '-reason']:
            raise ValueError('Unexpected export headers')
        for n, row in enumerate(reader, 2):
            if len(row) != len(FIELDS) + 2:
                raise ValueError(f'Invalid column count at line {n}')
            key = tuple(row[:2])
            if key in seen or key not in required:
                raise ValueError(f'Duplicate or unexpected case at line {n}')
            seen.add(key)
            if dict(zip(FIELDS, row)) != required[key]:
                raise ValueError(f'Input or decision changed at line {n}')
            if allow_limit and row[-2:] == ['error', LIMIT]:
                continue
            match = int(row[3] == row[4])
            if row[-2:] != [f'{match}.0', f'SQuAD: EM={match}, F1={match}.0000']:
                raise ValueError(f'Score or explanation mismatch at line {n}')
            scores[key] = match
    if seen != required.keys():
        raise ValueError('Incomplete export')
    return scores


def verify(primary=BASE/'hosted.csv', retry=BASE/'recovery.csv'):
    reference = {}
    for row in paired():
        key = row['case_id'], row['policy']
        if key in reference or not {row['output'], row['expected']} <= {'check', 'hold'}:
            raise ValueError('Invalid synthetic reference')
        reference[key] = row
    policies = ('last_notice', 'ledger')
    cases = sorted(set(key[0] for key in reference))
    if len(cases) != 32 or set(reference) != {(c, p) for c in cases for p in policies}:
        raise ValueError('Expected 32 complete pairs')
    scores = read_export(primary, 'relayledger_contact_decision_v1', reference, True)
    remaining = {k: v for k, v in reference.items() if k not in scores}
    if len(remaining) != 14:
        raise ValueError('Recovery set differs from the recorded run')
    scores.update(read_export(retry, 'relayledger_contact_recovery_v1', remaining, False))
    results = {}
    for policy in policies:
        errors = [c for c in cases if not scores[c, policy]]
        results[policy] = dict(matches=len(cases)-len(errors),
                               unnecessary=[c for c in errors if reference[c, policy]['output']=='check'],
                               missed=[c for c in errors if reference[c, policy]['output']=='hold'])
    return results, len(remaining)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--primary', type=Path, default=BASE/'hosted.csv')
    parser.add_argument('--recovery', type=Path, default=BASE/'recovery.csv')
    args = parser.parse_args()
    results, recovered = verify(args.primary, args.recovery)
    print(f'{64-recovered} original + {recovered} recovered = 64 unique decisions')
    for policy, result in results.items():
        print(f"{policy:12} {result['matches']}/32 matches")
        for name in ('unnecessary', 'missed'):
            print(' ', name, len(result[name]), ', '.join(result[name]))
