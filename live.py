"""Console UI for the synthetic recovery run. Print each observation as it arrives."""
from time import monotonic
from walkthrough import walkthrough

def main():
    start=monotonic()
    def line(s):
        print(f'{monotonic()-start:6.2f}s  {s}',flush=True)
    def observe(event,data):
        if event=='input':
            line(f"Read {len(data['batch'])} cases and {data['reports']} reports. Starting Omega.")
        if event=='interrupted':
            line(' > '.join(data['steps']))
            line(f"Exit {data['status']}   receipt={data['receipt']}   queue={data['digest'][:16]}")
            line('Recheck evidence before retry')
        if event=='recovered':
            line(' > '.join(data['steps'][-3:]))
            line(f"Exit {data['status']}    receipt={data['receipt']}    queue={data['digest'][:16]}")
        if event in ('review','revised'):
            row=data['queue'][1]
            line(f"{data['receipt']['job'][:10]}  {row['lead']}  {row['action']}  sent={data['sent']}")
        if event=='objection':
            line('New verified reply    '+data['messages'][-1])
        if event=='consent':
            line(f"Consent gate    {data['withdrawals'].count('stop')} held    {data['ambiguous'].count('review')} need review")
        if event=='evaluation':
            scores=data['scores']
            line(f"Future AGI exports verified    {scores['last_notice']['matches']}/32 vs {scores['ledger']['matches']}/32")
    walkthrough(observe)

if __name__=='__main__':
    main()
