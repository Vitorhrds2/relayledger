from pathlib import Path
import signal
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from intake import sample
from supervise import FAULTS, supervise, worker


class Supervision(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name) / 'mail'
        self.base = Path(tmp.name) / 'evidence'
        sample(self.src)
        self.reply = self.src / 'case-002' / 'verified.txt'

    def test_interruptions(self):
        baseline = supervise(self.src, self.base / 'normal')
        self.assertEqual(baseline['restarts'], 0)
        for point in FAULTS:
            with self.subTest(point=point):
                dest = self.base / point
                got = supervise(self.src, dest, point)
                self.assertEqual(got, dict(baseline, restarts=1))
                steps = (dest / got['receipt']['job'] / 'steps.log').read_text().splitlines()
                for label in ('resume', 'created', 'inspect_reports', 'plan_review'):
                    self.assertEqual(steps.count(label), 1)
                self.assertEqual(steps.count('reused'), int(point == 'write'))
                print(point, ' '.join(steps), flush=True)

    def test_changed_input_gets_new_receipt(self):
        def change(batch, dest, fault):
            p = worker(batch, dest, fault)
            if fault:
                self.reply.write_text('Can we book a demo?\nPlease unsubscribe.')
            return p
        got = supervise(self.src, self.base, 'write', change)
        self.assertTrue(got['revised'])
        self.assertEqual(got['restarts'], 1)
        self.assertEqual(got['queue'][1]['action'], 'suppress_contact')
        self.assertEqual(got['queue'][1]['draft'], '')
        self.assertEqual(got['sent'], 0)
        self.assertEqual(len(list(self.base.glob('*/queue.json'))), 2)
        self.assertEqual(len(list(self.base.glob('*/receipt.json'))), 1)

    def test_change_during_run_blocks_output(self):
        def change(batch, dest, fault):
            p = worker(batch, dest, fault)
            self.reply.write_text('Please unsubscribe.')
            return p
        with self.assertRaisesRegex(RuntimeError, 'Evidence changed'):
            supervise(self.src, self.base, launch=change)

    def test_bounded_and_respects_stop(self):
        for code, calls in ((-signal.SIGKILL, 2), (-signal.SIGTERM, 1), (-signal.SIGINT, 1), (1, 1)):
            launch = Mock(return_value=CompletedProcess([], code))
            with self.assertRaisesRegex(RuntimeError, 'Worker stopped'):
                supervise(self.src, self.base, launch=launch)
            self.assertEqual(launch.call_count, calls)

    def test_no_rehearsal_on_existing_path(self):
        self.base.mkdir()
        with self.assertRaises(ValueError):
            supervise(self.src, self.base, 'write')
        with self.assertRaises(ValueError):
            supervise(self.src, self.src / 'bad')
