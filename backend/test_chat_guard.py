import os
import unittest
from unittest.mock import patch
from chat_guard import ChatGate, ChatPolicy, GuardError, invitation_digest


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


class InvitationTests(unittest.TestCase):
    # Synthetic test tokens only.
    a = "test-a-" + "0" * 40
    b = "test-b-" + "1" * 40

    def policy(self, **kwargs):
        return ChatPolicy(invitation_hashes=(invitation_digest(self.a), invitation_digest(self.b)), **kwargs)

    def test_pilot_fails_closed(self):
        for env in (
            {},
            {"SYNAPTIX_BETA_TOKEN": self.a},
            {"SYNAPTIX_INVITE_TOKEN_HASHES": "not-a-digest"},
            {"SYNAPTIX_INVITE_TOKEN_HASHES": invitation_digest(self.a) + "," + invitation_digest(self.a)},
            {"SYNAPTIX_INVITE_TOKEN_HASHES": invitation_digest(self.a), "SYNAPTIX_BETA_TOKEN": self.a},
            {"SYNAPTIX_INVITE_TOKEN_HASHES": invitation_digest(self.a), "SYNAPTIX_INVITE_PER_DAY": "-1"},
        ):
            with self.subTest(env=env), patch.dict(os.environ, {"SYNAPTIX_DEPLOYMENT_MODE": "pilot", **env}, clear=True):
                with self.assertRaises(ValueError):
                    ChatPolicy.from_env()

    def test_valid_individual_invites_and_bad_headers(self):
        with patch.dict(os.environ, {"SYNAPTIX_DEPLOYMENT_MODE": "pilot",
                        "SYNAPTIX_INVITE_TOKEN_HASHES": invitation_digest(self.a)}, clear=True):
            policy = ChatPolicy.from_env()
        self.assertNotIn(invitation_digest(self.a), repr(policy))
        gate = ChatGate(policy)
        for header in (None, "Bearer " + self.b, "Basic " + self.a, "Bearer " + "x" * 257):
            with self.assertRaises(GuardError) as error:
                gate.acquire(header)
            self.assertEqual(error.exception.status, 401)
        gate.acquire("Bearer " + self.a).release()

    def test_invite_daily_limit_isolated_and_denial_not_charged_globally(self):
        now = [0]
        gate = ChatGate(self.policy(invite_per_day=1, per_day=2), clock=lambda: now[0])
        gate.acquire("Bearer " + self.a).release()
        with self.assertRaises(GuardError):
            gate.acquire("Bearer " + self.a)
        gate.acquire("Bearer " + self.b).release()
        with self.assertRaises(GuardError):
            gate.acquire("Bearer " + self.b)
        now[0] = 86400
        gate.acquire("Bearer " + self.a).release()

    def test_minute_and_global_concurrency(self):
        now = [0]
        gate = ChatGate(self.policy(invite_per_minute=1, concurrent=1), clock=lambda: now[0])
        lease = gate.acquire("Bearer " + self.a)
        with self.assertRaises(GuardError):
            gate.acquire("Bearer " + self.b)
        lease.release()
        lease.release()
        gate.acquire("Bearer " + self.b).release()
        with self.assertRaises(GuardError):
            gate.acquire("Bearer " + self.a)
        now[0] = 60
        gate.acquire("Bearer " + self.a).release()

    def test_per_invite_concurrency(self):
        gate = ChatGate(self.policy(concurrent=3, invite_concurrent=1))
        first = gate.acquire("Bearer " + self.a)
        with self.assertRaises(GuardError):
            gate.acquire("Bearer " + self.a)
        second = gate.acquire("Bearer " + self.b)
        first.release()
        second.release()
        gate.acquire("Bearer " + self.a).release()

    def test_revocation_by_new_configuration(self):
        gate = ChatGate(ChatPolicy(invitation_hashes=(invitation_digest(self.b),)))
        with self.assertRaises(GuardError):
            gate.acquire("Bearer " + self.a)
        gate.acquire("Bearer " + self.b).release()


if __name__ == "__main__":
    unittest.main()
