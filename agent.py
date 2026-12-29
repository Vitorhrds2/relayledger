"""One synthetic account. No inbox, no send method, no external API."""
from collections import Counter
from math import log
import re
from contextlib import nullcontext
from evaluate import EVENTS
from guard import consent_gate
from ledger import reconcile
from synthetic import a, b

SAMPLES = {
    "price": ["How much will the pilot cost", "Can you send prices",
              "Please quote a price", "What are the rates and fees", "Send a budget estimate"],
    "meeting": ["When can we meet", "How about a meeting on Tuesday",
                "Let's book a call", "Can we schedule a demo", "Which time slot works for you"],
}
def words(text):
    return re.findall("[a-z]+", text.lower())

COUNTS = {intent: Counter(words(" ".join(lines))) for intent, lines in SAMPLES.items()}
VOCAB = set().union(*COUNTS.values())
SIGNALS = {"price":set("price prices rates fees quote budget estimate cost much".split()),
           "meeting":set("meet meeting call slot time demo schedule book".split())}

def classify(text):
    """Multinomial naive Bayes with smoothing and an abstention gate."""
    gate = consent_gate(text)
    if gate:
        return gate
    tokens = words(text)
    hits = [name for name, keys in SIGNALS.items() if keys.intersection(tokens)]
    if len(hits) != 1:
        return "review"
    def score(c):
        return sum(log((1+c[t])/(len(VOCAB)+sum(c.values()))) for t in tokens if t in VOCAB)
    scores = {name:score(c) for name,c in COUNTS.items()}
    other = next(key for key in scores if key != hits[0])
    return hits[0] if scores[hits[0]]-scores[other] >= log(1.45) else "review"

# Only a trusted upstream event may introduce a human reply. DSN text never does.
REPLIES = {
    "price":"Could I get a price estimate for this pilot?",
    "meeting":"Let's schedule a call to meet your team.",
    "mixed":"What is the price and can we book a call?",
    "stop":"Please remove me from your list."
}
DRAFTS = {
    "price":"Happy to put a quote together. Which system should the pilot connect to, and roughly how many records would it process each week?",
    "meeting":"Happy to walk you through it. What time zone are you in, and which two windows would work for a short demo?"
}
LABELS = {"A":"First address bounced","B":"Second address bounced","D":"Second address delayed",
          "S":"Second address delivered","N":"Unverified text","X":"Unrelated recipient",
          "price":"Price request","meeting":"Meeting request","mixed":"Ambiguous reply","stop":"Opt out"}
class Agent:
    def __init__(self):
        self.seen = {}
        self.approved = None
        self.log = []
        self.current = self.plan()

    def plan(self):
        reports = [EVENTS[key] for key in self.seen if key in EVENTS]
        replies = [REPLIES[key] for key in self.seen if key in REPLIES]
        path = ["read attempts", "check reports", "look up verified replies"]
        result = reconcile([a,b], reports, [a.lead] if replies else [])
        action = result["actions"][a.lead]
        draft = ""
        if replies:
            path.append("classify intent")
            intents = {classify(text) for text in replies}
            if "stop" in intents:
                action = "suppress_contact"
            elif len(intents)==1 and next(iter(intents)) in DRAFTS:
                intent = next(iter(intents))
                draft = DRAFTS[intent]
                action = "review_"+intent
                path.append("draft from template")
            else:
                action = "review_manually"
        elif result["unmatched"] and action=="verify_alternate_contact":
            action = "review_unmatched"
        return dict(action=action, draft=draft, tools=path, unmatched=result["unmatched"],
                    revision=len(self.seen), approved=self.approved==len(self.seen), sent=0)

    def step(self, key):
        if key=="approve":
            if not self.current["draft"]: raise ValueError("Nothing to review")
            self.approved = len(self.seen)
            self.current = dict(self.current,approved=True)
            event = "Reviewed locally"
        elif key not in LABELS:
            raise ValueError("Unknown fixture")
        elif key in self.seen:
            event = "Duplicate ignored"
        else:
            self.seen[key]=True
            event = LABELS[key] + (" · review expired" if self.approved is not None else "")
            self.approved = None
            self.current = self.plan()
        self.log.append(dict(event=event,action=self.current["action"],revision=len(self.seen)))
        return self.current

def replay(steps, tracer=None):
    if not isinstance(steps,list) or len(steps)>30 or any(type(s)!=str for s in steps):
        raise ValueError("Expected up to 30 event IDs")
    agent=Agent()
    # Keep the observed work inside its span. Reject unsupported events before
    # starting a trace so a supplied string cannot become a telemetry field.
    if any(key not in LABELS and key != "approve" for key in steps):
        raise ValueError("Unknown fixture")
    def observe(name):
        return tracer.start_as_current_span(name) if tracer is not None else nullcontext()
    with observe("relayledger.review") as root:
        if root is not None:
            root.set_attribute("input.value", "synthetic review")
            root.set_attribute("relayledger.steps", len(steps))
        for index,key in enumerate(steps,1):
            with observe("relayledger.agent") as span:
                result = agent.step(key)
                if span is not None:
                    span.set_attribute("relayledger.index", index)
                    span.set_attribute("relayledger.event", agent.log[-1]["event"])
                    span.set_attribute("relayledger.draft_ready", bool(result["draft"]))
                    span.set_attribute("input.value",key)
                    span.set_attribute("output.value",result["action"])
                    for name in ("revision","approved","sent","unmatched","tools"):
                        span.set_attribute("relayledger."+name,result[name])
        if root is not None:
            root.set_attribute("output.value",agent.current["action"])
            root.set_attribute("relayledger.sent",agent.current["sent"])
    return dict(agent.current,log=agent.log,replies=[REPLIES[k] for k in agent.seen if k in REPLIES])

if __name__=="__main__":
    for row in replay(["A","D","price","approve","A","B","stop"])["log"]:
        print(row)
