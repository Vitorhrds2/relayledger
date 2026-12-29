"""Offline traceAI evidence. No registration, HTTP exporter or live mail."""
from html import escape
from importlib.metadata import version
from pathlib import Path
import json

from trace_demo import ReviewTracer, STEPS, run
from verify_hosted import verify


def capture():
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    exporter = InMemorySpanExporter()
    provider = TracerProvider(shutdown_on_exit=False)
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    try:
        result = run(ReviewTracer(provider))
        if not provider.force_flush():
            raise RuntimeError("Trace did not flush")
        return extract(exporter.get_finished_spans(), result)
    finally:
        provider.shutdown()


def extract(spans, result):
    """Copy only the named fields from this known fixture. Exclude SDK resource data."""
    roots = [s for s in spans if not s.parent]
    if len(roots) != 1 or len(spans) != len(STEPS)+1:
        raise ValueError("Incomplete trace")
    root, = roots
    ctx, attrs = root.context, root.attributes
    if (root.name != "relayledger.review" or not ctx.is_valid or
            attrs["gen_ai.span.kind"] != "AGENT" or attrs["relayledger.steps"] != 7 or
            attrs["output.value"] != "suppress_contact" or attrs["relayledger.sent"] != 0
            or result != run() or len({s.context.span_id for s in spans}) != len(spans)):
        raise ValueError("Unexpected trace root or replay drift")
    rows = []
    previous = root.start_time
    for span in sorted((s for s in spans if s.parent), key=lambda s:s.start_time):
        i = len(rows)
        a = span.attributes
        event = result["log"][i]
        if (span.parent.span_id != ctx.span_id or span.context.trace_id != ctx.trace_id
                or span.name != "relayledger.agent" or a["gen_ai.span.kind"] != "CHAIN"
                or not previous <= span.start_time <= span.end_time <= root.end_time
                or a["relayledger.index"] != i+1 or a["input.value"] != STEPS[i]
                or a["relayledger.sent"] != 0 or a["relayledger.event"] != event["event"]
                or a["output.value"] != event["action"] or a["relayledger.revision"] != event["revision"]
                or a["relayledger.draft_ready"] is not (2 <= i <= 5)
                or a["relayledger.approved"] is not (i in (3,4))):
            raise ValueError(f"Unexpected decision at step {i+1}")
        previous = span.end_time
        rows.append(dict(step=i+1, span_id=f"{span.context.span_id:016x}", kind=a["gen_ai.span.kind"],
                         input=a["input.value"], event=a["relayledger.event"], action=a["output.value"],
                         revision=a["relayledger.revision"], approved=a["relayledger.approved"],
                         draft=a["relayledger.draft_ready"], sent=a["relayledger.sent"],
                         duration_ns=span.end_time-span.start_time))
    return dict(sdk=version("fi-instrumentation-otel"), transport="in-memory",
                trace_id=f"{ctx.trace_id:032x}", root_id=f"{ctx.span_id:016x}",
                kind=attrs["gen_ai.span.kind"], duration_ns=root.end_time-root.start_time,
                sent=attrs["relayledger.sent"], steps=rows)


def report(trace, scores, recovered):
    rows = []
    for item in trace['steps']:
        status = "Reviewed" if item['approved'] else ("Review needed" if item["draft"] else "No draft")
        if item["action"] == "suppress_contact":
            status = "Suppressed"
        cls = "pass" if status in ("Reviewed","Suppressed") else "hold" if item['draft'] else ""
        rows.append(f"""<tr><td>{item['step']:02d}</td><th scope="row">{escape(item['event'])}</th>
        <td>{item['revision']}</td><td><code>{escape(item['action'])}</code></td>
        <td><span class="{cls}">{status}</span></td><td>{item['duration_ns']/1000:.1f} μs</td></tr>""")
    return (Path(__file__).with_name("trace_template.html").read_text(encoding="utf-8")
        .replace("{{rows}}","".join(rows)).replace("{{sdk}}",escape(trace["sdk"]))
        .replace("{{trace_id}}",trace["trace_id"]).replace("{{sent}}",str(trace["sent"]))
        .replace("{{ms}}",f'{trace["duration_ns"]/1e6:.2f}')
        .replace("{{recovered}}",str(recovered)).replace("{{original}}",str(64-recovered))
        .replace("{{base}}",str(scores["last_notice"]["matches"]))
        .replace("{{current}}",str(scores["ledger"]["matches"])))


if __name__ == "__main__":
    trace = capture()
    scores, recovered = verify()
    html = report(trace,scores,recovered)
    out = Path("trace-output")
    out.mkdir(exist_ok=True)
    for name, content in (("trace.json",json.dumps(trace,indent=2)),("index.html",html)):
        with (out/name).open("x",encoding="utf-8") as f:
            f.write(content)
    print("Verified a local AGENT span with seven CHAIN children and 64 hosted scores.")
    print("Open trace-output/index.html. No spans were uploaded.")
