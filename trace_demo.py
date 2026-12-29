"""Replay an approval invalidation with optional synthetic tracing."""
import argparse
import os
from agent import replay

STEPS = ["A","D","price","approve","A","B","stop"]

class ReviewTracer:
    """Emit an agent root and a chain per event. No LLM calls are simulated."""
    def __init__(self, provider):
        from fi_instrumentation import FITracer
        from fi_instrumentation.fi_types import FiSpanKindValues
        self.tracer = FITracer(provider.get_tracer("relayledger"))
        self.kinds = {"relayledger.review": FiSpanKindValues.AGENT,
                      "relayledger.agent": FiSpanKindValues.CHAIN}

    def start_as_current_span(self, name):
        return self.tracer.start_as_current_span(name, fi_span_kind=self.kinds[name])


def run(tracer=None):
    result=replay(STEPS,tracer)
    assert result['action']=='suppress_contact' and not result['draft']
    assert result['sent']==0 and not result['approved']
    return result

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument('--trace',action='store_true',help='Export synthetic spans to Future AGI')
    args=parser.parse_args()
    provider=None
    if args.trace:
        if not all(os.environ.get(k) for k in ('FI_API_KEY','FI_SECRET_KEY')):
            parser.error('Hosted tracing needs both credentials. Try python3 trace_report.py offline.')
        from fi_instrumentation import register
        from fi_instrumentation.fi_types import ProjectType
        provider=register(project_name='RelayLedger',project_type=ProjectType.OBSERVE,verbose=False)
    try:
        for event in run(ReviewTracer(provider) if provider else None)['log']:
            print(event)
    finally:
        if provider:
            provider.force_flush()
            provider.shutdown()
