# RelayLedger judging guide

A second sales pitch after an opt-out can cost a team a customer. This demo follows one account through a delayed delivery, a worker crash and a change of mind. Everything here is synthetic. There is no mailbox connection or send action.

## Reproduce the run

From this directory on macOS or Linux, use Python 3.10+, Node.js 22.18+ and npm.

    npm ci --ignore-scripts --no-audit --no-fund
    python3 -B live.py

The console prints the result as each event happens. For the structured evidence, run the same experiment again with the following command.

    python3 -B walkthrough.py

The silent video uses timed playback of a captured local run. Diagrams explain the recorded evidence. Runtime will vary on another machine.

| Time | What to check |
|---|---|
| 00:00 | Two attempts, duplicate notices and the cost of acting on the last event |
| 00:10 | Six synthetic accounts and the distinction between a delivery report and a verified reply |
| 00:33 | Actual console output, including a deliberately terminated worker |
| 00:51 | Queue on disk before checkpoint completion |
| 01:03 | Recovery with matching SHA-256 digests |
| 01:15 | Decisions and drafts for human review |
| 01:26 | A verified withdrawal changes case 002 |
| 01:37 | Different job identifier, no draft for that customer |
| 01:48 | Mixed requests and the local consent regression |
| 02:01 | Two examples where event order misleads the baseline |
| 02:13 | Audit of the saved Future AGI evaluation exports |
| 02:25 | Results on synthetic decisions |
| 02:37 | A separate seven-event run captured with Future AGI traceAI in memory |
| 02:47 | Replay commands |

For the last trace, install the optional packages from requirements-trace.txt and run python3 -B trace_report.py in a clean directory with the project files. The visual summary uses a real local SDK export. Only the evaluation runs were hosted.

## Change a decision yourself

Use fresh folders. The first run deliberately interrupts its own temporary worker. The second run should keep the original evidence and produce a new queue without a draft for case 002.

    python3 -B intake.py sample mail
    python3 -B supervise.py mail runs --rehearse write
    printf '%s\n' 'Please take my address off your mailing list.' >> mail/case-002/verified.txt
    python3 -B supervise.py mail runs
    python3 -B verify_hosted.py

The 32 paired comparisons cover 12 synthetic development scenarios in different orders. They measure the hold/check decision only. Consent tests, intent classification, crash recovery and trace structure are separate local checks. The video makes no claim about a hosted trace or real-world conversion rates.
