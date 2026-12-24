import os
import unittest
from unittest.mock import patch
from chat_guard import ChatGate, ChatPolicy, GuardError


class GuardTests(unittest.TestCase):
    def test_beta_requires_configured_key(self):
        with patch.dict(os.environ, {"SYNAPTIX_DEPLOYMENT_MODE": "beta"}, clear=True):
            with self.assertRaises(ValueError):
                ChatPolicy.from_env()

    def test_local_default_does_not_require_key(self):
        with patch.dict(os.environ, {}, clear=True):
            lease = ChatGate(ChatPolicy.from_env()).acquire()
            lease.release()

    def test_key_required_and_constant_time_comparison_input(self):
        token = "test-invite-" + "0" * 30
        gate = ChatGate(ChatPolicy(token=token))
        for header in (None, "Bearer wrong", "Basic " + token, "Bearer ü"):
            with self.subTest(header=header), self.assertRaises(GuardError) as error:
                gate.acquire(header)
            self.assertEqual(error.exception.status, 401)
        gate.acquire("Bearer " + token).release()

    def test_rolling_minute_limit(self):
        now = [0]
        gate = ChatGate(ChatPolicy(per_minute=2, per_day=5), clock=lambda: now[0])
        gate.acquire().release()
        gate.acquire().release()
        with self.assertRaises(GuardError) as e:
            gate.acquire()
        self.assertEqual(e.exception.status, 429)
        now[0] = 60
        gate.acquire().release()

    def test_daily_limit_rolls_over(self):
        now = [0]
        gate = ChatGate(ChatPolicy(per_minute=10, per_day=1), clock=lambda: now[0])
        gate.acquire().release()
        with self.assertRaises(GuardError):
            gate.acquire()
        now[0] = 86400
        gate.acquire().release()

    def test_concurrency_and_idempotent_release(self):
        gate = ChatGate(ChatPolicy(concurrent=1))
        lease = gate.acquire()
        with self.assertRaises(GuardError):
            gate.acquire()
        lease.release()
        lease.release()
        second = gate.acquire()
        with self.assertRaises(GuardError):
            gate.acquire()
        second.release()

    def test_bad_limit_fails_closed(self):
        with patch.dict(os.environ, {"SYNAPTIX_CHAT_PER_DAY": "-1"}, clear=True):
            with self.assertRaises(ValueError):
                ChatPolicy.from_env()


if __name__ == "__main__":
    unittest.main()
