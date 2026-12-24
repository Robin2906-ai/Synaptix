import unittest
from unittest.mock import patch, MagicMock
from source_validation import public_http_url, clean_web_result
from research_engine import collect_web_sources, merge_sources
from web_scraper import scrape_websites


class SourceValidationTests(unittest.TestCase):
    def test_rejects_unsafe_urls(self):
        for url in ('javascript:alert(1)', 'http://localhost/a', 'http://127.0.0.1/a',
                    'http://169.254.169.254/a', 'http://127.1/a', 'http://2130706433/a', 'http://[::1]/a', 'https://x.internal/a',
                    'https://secret:token@example.org/a', 'https://example.org:8080/a',
                    'https://example.org\\@evil.com', 'https://example.org/a\n'):
            self.assertFalse(public_http_url(url), url)
        self.assertTrue(public_http_url('https://www.example.org/article'))

    def test_result_bounds_and_invalid_score(self):
        cleaned = clean_web_result({'url':'https://example.org/a','title':'x'*700,'content':'y'*20000,'score':float('nan')})
        self.assertEqual((len(cleaned['title']), len(cleaned['content']), cleaned['score']), (500,16000,0))
        self.assertIsNone(clean_web_result(None))

    def test_bad_provider_record_does_not_break_other_sources(self):
        good={'url':'https://example.org/a','title':'Fixture','content':'short','score':0.8}
        with patch('research_engine.search_web', return_value=[None, {'url':'javascript:x'}, good]), patch('research_engine.scrape_websites', return_value=[good]) as extract:
            sources = collect_web_sources(['fixture'])
        self.assertEqual(sources,[good])
        extract.assert_called_once_with([good])
        self.assertEqual(merge_sources([good], [{'url':'javascript:x'}])[0]['url'],good['url'])
        self.assertEqual(len(merge_sources([good], [{'url':'javascript:x'}])),1)

    def test_extraction_never_follows_unrequested_urls(self):
        good={'url':'https://example.org/a','title':'Fixture','content':'short','score':0.8}
        client=MagicMock()
        client.extract.return_value={'results':[{'url':'https://example.org/unrequested','raw_content':'ignored'}, {'url':good['url'],'raw_content':'enriched'}]}
        with patch('web_scraper.get_client', return_value=client):
            out=scrape_websites([good,{'url':'http://127.0.0.1/'}])
        client.extract.assert_called_once_with(urls=[good['url']], timeout=15)
        self.assertEqual(out[0]['content'],'enriched')

if __name__ == '__main__':
    unittest.main()
