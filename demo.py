"""Synthetic demo of a double-send decision. No inbox or network access."""
from ledger import reconcile
from synthetic import a,b,report
from itertools import permutations

def run():
    timeline=[
        ('Mail client accepted the first message', [a], [], []),
        ('Mailbox rejected the first address', [a], [report()], []),
        ('Operator picked a second address', [a,b], [report()], []),
        ('Old failure was delivered again', [a,b], [report(),report()], []),
        ('New server asked for more time', [a,b], [report(),report(b,'delayed','4.2.2')], []),
        ('Delivery report arrived', [a,b], [report(),report(b,'delivered','2.0.0')], []),
        ('Operator verified a human reply', [a,b], [report()], ['shop']),
    ]
    for i,(event,attempts,notices,replies) in enumerate(timeline,1):
        result=reconcile(attempts,notices,replies)
        print(f"{i}. {event:<40} {result['actions']['shop']}")
    notices=[report(),report(b,'delayed','4.2.2'),report(b,'delivered','2.0.0')]
    batches=list(permutations(notices))
    for batch in batches:
        if reconcile([a,b],batch)['actions']['shop']!='await_reply':
            raise AssertionError('out-of-order report changed the result')
    print(f"Checked {len(batches)} possible report orders. No messages sent.")

if __name__=='__main__':run()
