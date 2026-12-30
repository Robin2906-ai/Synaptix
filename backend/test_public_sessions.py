import os
import unittest
from unittest.mock import patch, MagicMock, Mock
from fastapi import FastAPI
from fastapi.testclient import TestClient
from chat_guard import ChatPolicy, ChatGate, GuardError, _load_chat_gate
from durable_chat_guard import PostgresChatGate
from public_sessions import issue_token, session_digest, TTL_SECONDS, COOKIE_NAME
import api
import research_engine

KEY = 'ab' * 32


class PublicSessionTests(unittest.TestCase):
    def test_signed_expiry_and_tamper(self):
        token=issue_token(KEY, now=1000)
        self.assertEqual(len(session_digest(KEY,token,now=1001)),64)
        self.assertIsNone(session_digest(KEY, token, now=1000+TTL_SECONDS))
        self.assertIsNone(session_digest('cd'*32, token, now=1001))
        self.assertIsNone(session_digest(KEY,token[:-1]+('0' if token[-1]!='0' else '1'),now=1001))
        self.assertIsNone(session_digest(KEY,'invalid',now=1001))

    def test_public_config_requires_durable_valid_key(self):
        with patch.dict(os.environ, {'SYNAPTIX_DEPLOYMENT_MODE':'public'},clear=True):
            with self.assertRaises(ValueError): ChatPolicy.from_env()
        with patch.dict(os.environ, {'SYNAPTIX_DEPLOYMENT_MODE':'public','SYNAPTIX_PUBLIC_SESSION_KEY':KEY},clear=True):
            policy=ChatPolicy.from_env()
            self.assertEqual(policy.invite_per_day,3)
            self.assertEqual(policy.invite_per_minute,1)
            self.assertNotIn(KEY, repr(policy))
            _load_chat_gate.cache_clear()
            try:
                with self.assertRaises(ValueError): _load_chat_gate()
            finally: _load_chat_gate.cache_clear()
            with self.assertRaises(GuardError): ChatGate(policy).acquire()

    def test_invalid_token_does_not_touch_database(self):
        connect=Mock(side_effect=AssertionError)
        gate=PostgresChatGate(ChatPolicy(public_session_key=KEY),connect=connect)
        with self.assertRaises(GuardError): gate.acquire('Bearer fake')
        connect.assert_not_called()

    def test_new_pass_limit_is_atomic_and_fail_closed(self):
        conn=MagicMock();conn.__enter__.return_value=conn
        cursor=conn.cursor.return_value.__enter__.return_value
        cursor.fetchone.side_effect=[(0,0,0),(0,0,0),(1,)]
        gate=PostgresChatGate(ChatPolicy(public_session_key=KEY,free_passes_per_day=1),connect=lambda:conn)
        with self.assertRaises(GuardError) as error:
            gate.acquire('Bearer '+issue_token(KEY),newly_issued=True)
        self.assertEqual(error.exception.status,429)
        self.assertFalse(any('INSERT INTO synaptix_chat_leases' in str(call) for call in cursor.execute.call_args_list))

    def test_same_origin_cookie_sent_and_reused(self):
        parent=FastAPI();parent.mount('/api',api.app)
        gate=MagicMock();gate.policy=ChatPolicy(public_session_key=KEY)
        client=TestClient(parent,base_url='https://synaptix.example.invalid')
        with patch.object(api,'get_chat_gate',return_value=gate), patch.object(api,'answer_question',return_value=('fixture',[])) as answer:
            first=client.post('/api/chat',json={'question':'Synthetic question'})
            second=client.post('/api/chat',json={'question':'Second synthetic question'})
        self.assertEqual((first.status_code,second.status_code),(200,200))
        cookie=first.headers['set-cookie']
        for attribute in ('HttpOnly','Secure','SameSite=strict','Path=/api/chat','Max-Age=86400'):
            self.assertIn(attribute,cookie)
        self.assertEqual(first.headers['cache-control'],'no-store')
        self.assertNotIn('set-cookie',second.headers)
        first_call,second_call=gate.acquire.call_args_list
        self.assertTrue(first_call.kwargs['newly_issued'])
        self.assertFalse(second_call.kwargs['newly_issued'])
        self.assertEqual(first_call.args,second_call.args)
        self.assertEqual(answer.call_count,2)

    def test_stream_first_response_has_secure_cookie(self):
        parent=FastAPI();parent.mount('/api',api.app)
        gate=MagicMock();gate.policy=ChatPolicy(public_session_key=KEY)
        with patch.dict(os.environ,{'SYNAPTIX_EXPERIMENTAL_RESEARCH':'1'}), patch.object(api,'get_chat_gate',return_value=gate), patch.object(api,'stream_answer_events',return_value=iter(['{"type":"done","answer":"ok","sources":[]}\n'])):
            result=TestClient(parent,base_url='https://synaptix.example.invalid').post('/api/chat/stream',json={'question':'fixture'})
        self.assertEqual(result.status_code,200)
        self.assertIn('HttpOnly',result.headers['set-cookie'])
        self.assertIn('no-store',result.headers['cache-control'])

    def test_public_web_budget_and_generation_limit(self):
        with patch.dict(os.environ,{'SYNAPTIX_DEPLOYMENT_MODE':'public','SYNAPTIX_PUBLIC_WEB_RESEARCH':'0'}), patch.object(research_engine,'search_web') as search:
            self.assertFalse(research_engine.web_allowed(True))
            self.assertEqual(research_engine.collect_web_sources(['fixture']),[])
            self.assertEqual(research_engine.completion_limit(5000),2500)
            search.assert_not_called()
        with patch.dict(os.environ,{'SYNAPTIX_DEPLOYMENT_MODE':'public','SYNAPTIX_PUBLIC_WEB_RESEARCH':'1'}),patch.object(research_engine,'search_web',return_value=[]) as search:
            self.assertEqual(research_engine.collect_web_sources(['a','b','c','d'],results_per_query=10),[])
            self.assertEqual(search.call_count,2)
            self.assertTrue(all(call.kwargs['max_results']==5 for call in search.call_args_list))

    def test_local_only_baseline_never_calls_paid_planner(self):
        with patch.dict(os.environ, {'SYNAPTIX_DEPLOYMENT_MODE':'public', 'SYNAPTIX_PUBLIC_WEB_RESEARCH':'0','SYNAPTIX_EXPERIMENTAL_RESEARCH':'0'}), patch.object(research_engine,'plan_research') as plan, patch.object(research_engine,'collect_database_sources',return_value=([], False)), patch.object(research_engine,'generate_research_answer',return_value='Synthetic answer') as generate:
            answer, sources = research_engine.answer_question('fixture')
            self.assertEqual(answer,'Synthetic answer')
            self.assertEqual(sources,[])
            plan.assert_not_called()
            generate.assert_called_once()

if __name__=='__main__': unittest.main()

