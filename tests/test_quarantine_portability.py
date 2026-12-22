import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from pbm import shared_quarantine
from sonar import SonarError


class QuarantinePortability(unittest.TestCase):
    def test_bundled_policy_does_not_consult_user_runtime(self):
        with patch('pathlib.Path.home', side_effect=AssertionError('External runtime lookup')):
            hold = shared_quarantine()
        self.assertEqual(hold.HOLD_SECONDS, 129600)
        captured = '2026-01-01T00:00:00+00:00'
        boundary = hold.timestamp_epoch(captured) + 129600
        self.assertFalse(hold.hold_elapsed(captured, now=boundary - 1))
        self.assertTrue(hold.hold_elapsed(captured, now=boundary))

    def test_missing_bundled_policy_fails_without_external_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch('pbm.__file__', str(Path(directory) / 'pbm.py')):
                with patch('pathlib.Path.home', side_effect=AssertionError('External runtime lookup')):
                    with self.assertRaises(SonarError) as raised:
                        shared_quarantine()
        self.assertEqual(raised.exception.code, 'QUARANTINE_UNAVAILABLE')
