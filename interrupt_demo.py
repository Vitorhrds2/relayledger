"""Observe and interrupt our own ordinary worker, without a rehearsal flag."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time

import supervise as supervisor


def demonstrate(question, withdraw):
    if not question.strip() or len(question) > 500 or len(question.splitlines()) != 1:
        raise ValueError("Provide one short synthetic reply.")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        case = root / "input" / "case-917"
        case.mkdir(parents=True)
        (case / "attempts.csv").write_text(
            "message_id,recipient\n<r917@sender.test>,buyer@example.test\n")
        verified = case / "verified.txt"
        verified.write_text(question.strip() + "\n", encoding="utf-8")
        interrupted = []

        def launch(batch, dest, fault):
            if interrupted:
                return supervisor.worker(batch, dest, None)
            cmd = ["node", "worker.mjs", str(dest.resolve())]
            with subprocess.Popen(cmd, cwd=supervisor.ROOT, env={"PATH": os.environ["PATH"]},
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True) as child:
                try:
                    child.stdin.write(json.dumps(batch))
                    child.stdin.close()
                    child.stdin = None
                    deadline = time.monotonic() + 60
                    while child.poll() is None and time.monotonic() < deadline:
                        checkpoint = next(dest.glob("*/checkpoint.json"), None)
                        if checkpoint:
                            nodes = json.loads(checkpoint.read_bytes())["completedNodeIds"]
                            if ("inspect" if withdraw else "decide") in nodes:
                                child.kill()
                                break
                        time.sleep(0.002)
                    else:
                        raise RuntimeError("Missed the interruption window. No recovery claimed.")
                    stdout, stderr = child.communicate(timeout=10)
                finally:
                    if child.poll() is None:
                        child.kill()
                        child.wait()
                if child.returncode != -signal.SIGKILL or checkpoint.with_name("receipt.json").exists():
                    raise RuntimeError("A pre-receipt interruption could not be verified.")
                interrupted.extend(json.loads(checkpoint.read_bytes())["completedNodeIds"])
                if withdraw:
                    with verified.open("a", encoding="utf-8") as handle:
                        handle.write("Please remove me from your list.\n")
                return subprocess.CompletedProcess(cmd, child.returncode, stdout, stderr)

        output = root / "output"
        result = supervisor.supervise(root / "input", output, launch=launch)
        receipts = list(output.glob("*/receipt.json"))
        if len(receipts) != 1 or result["sent"] or result["restarts"] != 1 or len(result["queue"]) != 1:
            raise RuntimeError("Expected a single restart, receipt and review with no sends.")
        steps = receipts[0].with_name("steps.log").read_text().splitlines()
        row = result["queue"][0]
        if withdraw:
            if row["action"] != "suppress_contact" or row["draft"]:
                raise RuntimeError("A withdrawal did not block the draft.")
        elif result["revised"] or any(steps.count(x) != 1 for x in ("resume", "plan_review", "created")):
            raise RuntimeError("The saved decision was not reused exactly once.")
        return dict(checkpoint=interrupted, receipts=len(receipts), steps=steps, **result)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--question", default="Can you send a price estimate for the Porto installation?")
    cli.add_argument("--withdraw", action="store_true", help="Add an opt-out while the worker is down.")
    args = cli.parse_args()
    print(json.dumps(demonstrate(args.question, args.withdraw), indent=2))
