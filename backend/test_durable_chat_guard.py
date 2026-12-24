import unittest
from unittest.mock import MagicMock, Mock, patch

from chat_guard import ChatPolicy, GuardError, invitation_digest
from durable_chat_guard import PostgresChatGate
from refresh_budget import reserve_calls


class DurableGuardTests(unittest.TestCase):
    token = "test-durable-" + "0" * 30

    def test_invalid_key_never_accesses_database(self):
        connect = Mock(side_effect=AssertionError)
        gate = PostgresChatGate(ChatPolicy(invitation_hashes=(invitation_digest(self.token),)), connect=connect)
        with self.assertRaises(GuardError) as error:
            gate.acquire("Bearer wrong")
        self.assertEqual(error.exception.status, 401)
        connect.assert_not_called()

    def test_failure_is_closed_and_redacted(self):
        gate = PostgresChatGate(ChatPolicy(), connect=Mock(side_effect=RuntimeError("private content")))
        with patch("builtins.print") as log, self.assertRaises(GuardError) as error:
            gate.acquire()
        self.assertEqual(error.exception.status, 503)
        self.assertNotIn("private content", str(log.call_args_list))

    def test_admission_checks_both_limits(self):
        conn = MagicMock()
        conn.__enter__.return_value = conn
        cur = conn.cursor.return_value.__enter__.return_value
        cur.fetchone.side_effect = [(0, 0, 0), (1, 1, 1)]
        gate = PostgresChatGate(ChatPolicy(invitation_hashes=(invitation_digest(self.token),)), connect=lambda: conn)
        with self.assertRaises(GuardError) as error:
            gate.acquire("Bearer " + self.token)
        self.assertEqual(error.exception.status, 429)
        self.assertFalse(any("INSERT INTO synaptix_chat_leases" in str(call) for call in cur.execute.call_args_list))

    def test_refresh_pacing_releases_daily_allowance_gradually(self):
        conn = MagicMock()
        conn.__enter__.return_value = conn
        cur = conn.cursor.return_value.__enter__.return_value
        cur.fetchone.side_effect = [(12,), (43200,)]  # noon UTC
        self.assertEqual(reserve_calls(4, 24, connect=lambda: conn, pace_minutes=30), 0)

    def test_refresh_reservation_never_exceeds_daily_remaining(self):
        conn = MagicMock()
        conn.__enter__.return_value = conn
        cur = conn.cursor.return_value.__enter__.return_value
        cur.fetchone.return_value = (23,)
        self.assertEqual(reserve_calls(4, 24, connect=lambda: conn), 1)
        self.assertEqual(cur.execute.call_args.args[1], (1,))


if __name__ == "__main__":
    unittest.main()
