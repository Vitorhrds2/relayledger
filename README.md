# RelayLedger

A buyer wants a quote. The review worker crashes. While it is down, the buyer asks to be removed. Should the original draft come back?

RelayLedger gives a small sales team one decision per conversation. It can recover a saved decision or abandon it when the evidence changes. The local agent uses Future AGI Omega to inspect delivery reports, plan a review and persist the queue. An operator checks the result. There is no send function.

## Try an interruption with your own synthetic reply

Use macOS or Linux, Node 22.18+, npm and Python 3.10+. Install the locked dependencies once. The next three commands run locally.

    npm ci --ignore-scripts --no-audit --no-fund
    python3 -B interrupt_demo.py
    python3 -B interrupt_demo.py --withdraw
    python3 -B interrupt_demo.py --question "Could we schedule a call for next Tuesday?"

The harness watches for a real checkpoint, stops its own normal Node child and lets the supervisor recover. It never uses a rehearsal flag. The first run should show one planning step and a resume. In the second run a new opt-out arrives during downtime. Expect a revised decision, an empty draft and suppression. Change the quoted line to try a different reply. With an ambiguous question the agent can defer to a person. Check the receipt count and the number of sends. Each run uses an independent temporary directory. A missed interruption window is reported as a failure.

## Evidence and limits

On 32 orderings of 12 synthetic scenarios, the last notice alone matched 18 expected decisions about whether to check another address. Full evidence matched 32. Run `python3 -B verify_hosted.py` to check all 64 scores from Future AGI against a local replay. These examples test ordering, not sales conversions. The traceAI demonstration runs locally. No customer data or external mail service is required.

## Origin and AI use

I worked on workflow automation and tracking freelance opportunities before 15 December. That experience informed the problem. I developed this standalone RelayLedger entry on 28 and 29 December 2026 using the public Omega runtime, traceAI SDK and synthetic cases. My earlier outreach system, customer inboxes and credentials are outside the entry. I used OpenAI Codex to implement the prototype, generate cases, test recovery, analyze errors and prepare the documentation and demo.

## Small Python example

Two addresses, one conversation. When a sales team reaches a second contact, a late rejection for the first address should never trigger another pitch.

Run the synthetic example in this directory. Use Python 3.10 or newer. No packages, credentials, network or mailbox required.

    python3 -B demo.py
    python3 -B -m unittest -v

The first scenario follows one business from a sent message through a failed address and a second attempt. The demo then reorders three reports six ways. The recommendation stays the same in every order.

## Reproduce the demo

A small sales team needs to know whether to check another address, draft a response or leave a customer alone. An operator verifies each human reply. The agent matches delivery evidence, classifies the intent with a local naive Bayes model and runs three Omega tools. Every suggestion needs human review. There is no send function.

Use macOS or Linux, Python 3.10+, Node 22.18+ and npm. In the project folder run the following.

    npm ci --ignore-scripts --no-audit --no-fund
    python3 -B walkthrough.py

For the compact timed output shown in the video, run `python3 -B live.py` instead. The eight JSON lines from walkthrough.py are real observations from that run. The script uses a temporary folder with six synthetic cases. It kills its own worker after the queue write, checks the retry, appends an opt-out, and verifies a fresh result and the earlier history. It then checks the local consent cases and the frozen Future AGI exports. No credentials or hosted calls are required. The video uses these observations with time held for reading. To test a new batch, use the operator instructions below.

### What stops a wrong suggestion?

The agent accepts reports only for known message and recipient pairs. It reads structured fields, ignoring instructions in the message body. The operator confirms replies separately. A consent check runs before the intent classifier. Only a single supported intent can produce a template for review. An uncertain request or a conflicting delivery report can require a person. The supervisor checks the current batch again before returning a queue. This is a local, single-writer prototype. It cannot authenticate the sender.

### What changed after testing?

During a second local test, we appended 12 different objections to a meeting request. Eleven still produced a meeting suggestion and one was routed to review. We expanded the phrase gate and invalidated the old cached decisions. Version 3 catches all 12 on this development set and routes eight ambiguous cases to review. Try it with `python3 -B test_withdrawals.py`. These are separate from the 32 hosted comparisons. The gate can miss new wording.

## When a price request contains an opt-out

    python3 -B consent.py

The 45 synthetic regression examples cover 27 objections, 10 ambiguous or negated requests and 8 valid requests for a price or meeting. The previous classifier suppressed only 3 of 27 objections. It prepared six inappropriate drafts and routed the other 18 to review. The new phrase gate runs ahead of intent scoring. It suppresses all 27, sends the ambiguous examples to manual review and retains all 8 valid drafts. These are development cases used to refine the rules. They do not estimate accuracy on unseen mail.

The gate recognizes selected English, Brazilian Portuguese and Spanish objections. Commercial intent classification is still English-only. Quoted speech, unusual wording and mixed intentions can defeat these heuristics. Keep a human in the loop. The workflow uses a new cache version so an older price draft cannot be silently reused after the upgrade. Remove old queues from operational use and rerun the source batch on upgrade. The tool leaves old artifacts intact.

## Live recovery rehearsal

Use Node 22.18 or newer, npm, and Python 3.10 or newer on macOS or Linux. Run from the project directory with a local filesystem and a single writer. The first command installs the locked dependencies. All examples run offline after installation.

    npm ci --ignore-scripts --no-audit --no-fund
    python3 -B rehearse.py > Recovery.html

Open Recovery.html in a browser. Expand the cases to see how a duplicate bounce, a delayed message, contradictory evidence and an opt-out change the next action. This report comes from an actual run. The harness stops only its own temporary Node worker with SIGKILL after the queue write and before the persist checkpoint. It then runs the normal CLI on the same input, checks the files, compares the recovered queue against the expected decisions and emits HTML only on success. Temporary run data is removed on exit.

### Bring a new case

    python3 -B intake.py sample mail
    python3 -B rehearse.py mail > Recovery.html
    node workflow.mjs --folder mail runs

Try changing a delivery, adding a duplicate .eml, or adding a verified opt-out to case-002. Re-run the last two commands. The rehearsal always starts in a temporary directory. The CLI stores the run and can be interrupted and resumed with the same command. Use a fresh output directory after changing code or switching datasets. Identical normalized evidence produces the same job ID, even when the original recipients differ. Never use a job ID as a customer identifier.

Each folder named case-001 through case-999 contains one attempts.csv with the header message_id,recipient and one row for each original send. Each row pairs an angle-bracketed Message-ID with one recipient. Include up to 100 .eml delivery reports per folder, with at most 100 combined report entries and unknowns. The parser compares both fields exactly and accepts only structured MIME delivery reports. Use a separate optional verified.txt with one independently verified English reply per line. Never populate that file from delivery report text. Unknown or unsupported messages can require manual inspection. A report is a claim, not independent verification of delivery.

Use synthetic or appropriately authorized and de-identified samples. Do not copy a personal inbox into the repository. The folder adapter reads only regular input files, extracts evidence locally and passes ordinal IDs, event categories, reply classes and unmatched counts to Omega. Checkpoints keep those signals. The command does not delete source files. The original JSON mode stores its input directly, so keep that mode synthetic. The classifier is deliberately small and cannot handle every phrasing. A human reviews drafts. No live sending, external assessment or prize is implied.

## Omega batch and recovery

Use Node 22.18 or newer and Python 3.10 or newer from this directory. Install the locked dependencies once. The CLI and tests then run locally without credentials.

    npm ci --ignore-scripts --no-audit --no-fund
    npm test
    python3 -B evaluate.py
    node workflow.mjs batch.json runs

The Omega runner invokes three tools to inspect evidence, plan human review and persist one queue. The example waits on a pending delivery for atelier, proposes a meeting for cove, suppresses mill after an opt-out and flags studio for an unmatched report. No messages are sent. The web demo below runs separately in Python.

To try a new case, copy batch.json and pass the new path to the CLI. Use an array of 1–100 objects under 200,000 characters. Each object contains a unique lead, 1–25 attempt aliases, up to 100 events and up to 20 verified synthetic reply strings of 1–400 characters. Identifiers start with a lowercase letter and use lowercase letters, digits and hyphens up to 40 characters. Pair an alias with bounce, delay or delivery in each event. Unknown aliases simulate unrelated reports. All addresses are constructed under .test. Use only synthetic inputs. The checkpoint retains the input locally.

Run the same command after an interruption. Each batch has a separate directory with a checkpoint, steps.log, queue.json and receipt.json. Omega may warn that a tool can repeat before a checkpoint is saved. The crash test kills a child process immediately after writing the queue, resumes it, and compares it with an uninterrupted run. Repeated writes reuse the identical queue. The receipt checks the queue digest. Use one writer per batch on a local filesystem. This test does not cover concurrent writers, power loss or external delivery.

AI assistance was used to implement the workflow, build synthetic cases, write tests and prepare documentation. The replay uses local classification and rules. Future AGI scored 64 synthetic decisions. The paired analysis below separates the hosted scores from local execution. Hosted tracing is still unverified.

## Decision rules

- Match a structured delivery report to an original Message-ID and a specific final recipient. A subject line is insufficient.
- A delivery report gives no proof that a person saw the email. A verified response comes from a separate human decision.
- Unmatched notices require manual inspection. No contact is suggested from message body text.
- An unresolved attempt or a temporary delay suppresses another approach. A conflicting result goes to review.
- Only when every known attempt failed does the operator get a prompt to verify a different contact.

## Limits

This offline prototype does not authenticate reports, parse all delivery failure formats or resolve forwarded addresses. Treat each output as a review suggestion. Production use would require a trusted mail connector, authenticated inbound events, tested provider-specific parsers and human approval of any recipient. The local sandbox has no email sender, inbox or customer data. Only the optional tracing commands are intended to use an external service.

## Controlled evaluation

Run `python3 -B evaluate.py` to regenerate cases.csv. Each row describes a synthetic decision, the expected action, the observed action, and the number of unmatched notices. A and B denote permanent failure reports for two attempts. D and S are a delay and delivery for B. X is an unknown recipient. N is ordinary untrusted text. The verified_reply flag represents a human verification and cannot come from the message body.

We compare against a deliberately simple baseline that suggests a new contact whenever the last event is a permanent failure. Across 12 handcrafted situations and their 32 distinct orderings, that baseline suggests 12 unnecessary attempts. RelayLedger makes zero such suggestions and matches all expected decisions. These are regression fixtures, not a field estimate. No email is sent.

## Optional Future AGI instrumentation

After platform access and quota are confirmed, install fi-instrumentation-otel in a clean virtual environment. Supply FI_API_KEY and FI_SECRET_KEY to that environment privately. Never paste credentials into the repository. Follow the [official setup](https://docs.futureagi.com/docs/sdk/tracing/set-up-tracing). Run `python3 -B evaluate.py --trace` for a single batch of synthetic decisions. Check the RelayLedger Observe dashboard for the 32 spans before claiming delivery. Each custom span records only constructed test fields. This path is staged and has not been tested against a live account. No account access is needed for the default offline evaluation.

## Interactive agent

Run `python3 -B serve.py`, open http://127.0.0.1:8765/ and stop it with Ctrl-C. The server binds only to loopback. It accepts at most 30 predefined event IDs per replay, recalculates the result in Python and stores nothing between requests. Refresh to clear the local history. Each button represents one fixed event. Clicking it twice replays the same ID.

1. Choose **Bounced** under the first address, then **Delayed** under the second. A second email is already in flight.
2. Choose **Price request** and **Mark draft reviewed**. The agent asks for scope, without inventing an amount.
3. Repeat the first bounce. The review survives the duplicate. Add **Opt out**. The previous review expires and the draft disappears.
4. Reset and select **Delivered** and **Bounced** for the second address. The conflict requires a human. Add a **Mixed request** to see the classifier abstain.

Two independent inputs matter. The parser extracts structured reports for known attempts. A separate simulated human verification supplies reply IDs. The agent checks the event history, calls the reconciliation function and only runs a local multinomial naive Bayes model for verified replies. It has ten synthetic English training phrases. The model can select a price or meeting template. Rules handle conflicting signals, low margins, negations and opt-outs. It cannot change recipients, invent facts about delivery, quote a fee, send mail or approve its own draft. Novel language can still be misclassified. The demo only accepts the built-in fixtures and never treats raw text as authority.

An approval belongs to one evidence revision. New evidence invalidates it even if the next proposed text looks identical. Replay is intentionally conservative. To make this useful for real teams, measure how many double contacts, missed replies and needless escalations occur on a customer-approved historical sample before connecting a live sender.

## Inspect a local traceAI run

In a clean environment, use Python 3.13 with the official [traceAI memory exporter pattern](https://docs.futureagi.com/docs/observe/concepts/good-traces). Dependency installation needs a network connection. Capture and score verification run offline.

    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements-trace.txt
    .venv/bin/python -B -m unittest test_trace_report -v
    .venv/bin/python -B trace_report.py

Open trace-output/index.html and trace-output/trace.json. Use a fresh folder for each capture. One AGENT parent contains seven CHAIN operations. Step 5 is a duplicate. Step 6 invalidates approval without changing the proposed text. Step 7 suppresses the draft. The trace excludes bodies, recipients and SDK resource fields. The two evaluation exports measure a separate set of 32 pairs. Trace IDs and timings vary each run.

## Optional hosted trace

Run `python3 -B trace_demo.py` offline. The optional `--trace` flag targets the same project as the evaluation exporter, in a separate run. Expect one parent review span with seven child steps including a duplicate, a late change and an opt-out. The trace carries only synthetic IDs, operation names, counters and decisions. No dashboard receipt has been verified yet.

## One restart with a fresh consent check

Try a new folder prepared as above, or create a synthetic example. Run the following from this directory after npm ci. Use a new destination for each fault rehearsal.

    python3 -B intake.py sample demo-mail
    python3 -B supervise.py demo-mail demo-run --rehearse write
    python3 -B supervise.py demo-mail demo-run

The first supervised command kills its own child after the queue write. The parent reads the evidence again and replaces that worker once. The second command checks the same receipt without restarting. Both produce JSON for a human reviewer. Only use the successful supervisor output as the current suggestion. Queue files in run directories can belong to obsolete or unfinished work.

For the live exercise, omit the rehearsal flag and provide a new input directory. A SIGKILL to the Node child triggers a single recovery attempt. An intentional stop with Ctrl-C, a termination request, a timeout or a processing error stops the command. If the entire process group dies, rerun the normal command against the same folders. A reviewer can rehearse a loss after the inspect, decide, persist or result checkpoint as well as during the write.

When the normalized evidence changes during a restart, the replacement worker uses a separate batch. A late opt-out can therefore supersede a meeting request. The supervisor verifies the batch identifier, queue digest, case list and zero outbound count, then checks for any further change in evidence before displaying results. This is a point-in-time check. Review current consent again before acting. Keep the input folder stable during each read. Use one local writer and a trusted output directory.

    python3 -B -m unittest -v test_supervise

These tests compare five interruption points with an uninterrupted run, add an objection while the worker is down and exercise the stop conditions. They use only synthetic mail in temporary folders and do not require hosted tracing.

## Can the latest notice be trusted?

Run the paired regression offline with Python 3.10 or later.

    python3 -B paired.py
    python3 -B verify_hosted.py
    python3 -B -m unittest test_paired test_hosted

We ask one narrow question. Should a human check for an alternate contact? Neither label triggers a message. A and B represent permanent failures for two attempts. D and S indicate a delay and a delivery for the second attempt. X denotes an unmatched report and N ordinary text. We shuffle the events of 12 hand-authored fixtures to produce 32 distinct case orderings. Each ordering is evaluated twice against the same reference label. Seven call for a check and 25 call for a hold.

| Decision policy | Correct | Unnecessary checks | Missed checks |
| --- | ---: | ---: | ---: |
| Check when the last notice says A or B | 18/32 | 12 | 2 |
| Reconcile the evidence across attempts | 32/32 | 0 | 0 |

In delivered_DSA, the first attempt bounces after a delivery on the second. In both-failed_ABD, an old delay arrives after two failures. Acting on the last notice alone gets both wrong.

On 29 December 2026 we ran Future AGI's SQuAD code evaluator on the synthetic outputs. For the two single-token labels check and hold, exact match and token F1 coincide. The original export (hosted.csv) has 50 scores and 14 rate-limit errors. Only those 14 decisions were rerun (recovery.csv). The verifier joins by case and policy, compares every input and decision with a fresh local run and checks each score and reason. To audit other copies of these same exports, pass --primary and --recovery to verify_hosted.py.

This is a consistency check on a fixed regression set. The hosted service scored precomputed outputs. It did not run the agent. The 32 permutations share underlying scenarios and cannot establish field accuracy or business impact.
