import unittest
from unittest.mock import Mock
from load_probe import local_base, run, summarize


class ProbeTests(unittest.TestCase):
    def test_default_does_not_send_requests(self):
        sender=Mock(side_effect=AssertionError)
        self.assertEqual(run('http://127.0.0.1:8000',sender=sender)['mode'],'dry-run')
        sender.assert_not_called()

    def test_non_loopback_and_bad_paths_rejected(self):
        for url in ('https://example.com','http://localhost:3000','http://127.0.0.1:3001',
                    'http://user:pass@127.0.0.1:8000','http://127.0.0.1:8000/chat'):
            with self.assertRaises(ValueError):
                local_base(url)

    def test_paid_routes_never_selected(self):
        seen=[]
        def fixture(base, endpoint):
            seen.append(endpoint[1])
            return endpoint[0],True,1.0
        result=run('http://127.0.0.1:3000/api',4,2,apply=True,sender=fixture)
        self.assertEqual(result['errors'],0)
        self.assertEqual(result['paid_api_calls'],0)
        self.assertEqual(len(seen),4)
        self.assertTrue(all('chat' not in path for path in seen))

    def test_p95_and_failures(self):
        value=summarize([('news',True,i) for i in range(1,21)]+[('news',False,99)],2)
        self.assertEqual(value['endpoints']['news']['p95_ms'],19)
        self.assertEqual(value['errors'],1)

if __name__=='__main__':
    unittest.main()
