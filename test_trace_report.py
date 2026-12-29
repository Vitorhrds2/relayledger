from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import patch
from importlib.util import find_spec
from trace_report import capture, extract, report
from verify_hosted import verify
from trace_demo import run


@skipUnless(find_spec("fi_instrumentation"), "Install requirements-trace.txt for traceAI")
class TraceReportTests(TestCase):
    @classmethod
    def setUpClass(cls):
        with patch("socket.socket.connect", side_effect=AssertionError("Network disabled")), \
             patch("trace_report.extract", wraps=extract) as observed:
            cls.trace_data = capture()
            cls.spans,cls.result = observed.call_args.args

    def test_approval_invalidated_on_new_evidence_only(self):
        t=self.trace_data
        self.assertEqual(t["kind"],"AGENT")
        self.assertEqual(t["sent"],0)
        self.assertEqual([x["revision"] for x in t["steps"]],[1,2,3,3,3,4,5])
        self.assertEqual([x["step"] for x in t["steps"] if x["approved"]],[4,5])
        self.assertTrue(all(x["kind"]=="CHAIN" for x in t["steps"]))
        self.assertEqual(t["steps"][-1]["action"],"suppress_contact")
        self.assertEqual(self.result,run())

    def test_broken_tree(self):
        with self.assertRaises(ValueError):
            extract(self.spans[:-1],self.result)
        with self.assertRaises(ValueError):
            extract([self.spans[1],*self.spans[1:]],self.result)
        with self.assertRaises(ValueError):
            extract(self.spans,dict(self.result,sent=1))

    def test_corrupted_step(self):
        src=self.spans[1]
        for k,v in [("relayledger.event","invalid"),("gen_ai.span.kind","LLM"),("relayledger.sent",1),
                    ("relayledger.approved",True),("output.value","review_price")]:
            bad=SimpleNamespace(**{n:getattr(src,n) for n in ("context","parent","start_time","end_time","name")})
            bad.attributes={**src.attributes,k:v}
            with self.assertRaises(ValueError):
                extract([self.spans[0],bad,*self.spans[2:]],self.result)

    def test_report_is_self_contained(self):
        doc=report(self.trace_data,*verify())
        self.assertNotIn("{{",doc)
        self.assertNotIn("https:",doc)
        self.assertNotIn("<script",doc)
        self.assertIn("18 / 32",doc)
        self.assertIn("32 / 32",doc)
        self.assertIn("Local capture",doc)
        self.assertNotIn("quote together",str(self.trace_data))
        self.assertNotIn("@",str(self.trace_data))
        self.assertNotIn(str(Path.home()),str(self.trace_data))
