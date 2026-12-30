import unittest
from journal_topic_policy import eligible_business_news, SOURCE_SCOPE_ISSUE
from audit_publication import audit
from datetime import date

class NewsScopeTests(unittest.TestCase):
    def check(self, title, url, expected, **extra):
        self.assertIs(eligible_business_news(dict(title=title,url=url,**extra)), expected)
    def test_mislabeled_actual_dec30_source(self):
        self.check('6 ways to stick to your 2027 resolutions with Search',
                   'https://blog.google/products-and-platforms/products/search/new-years-resolutions-tips-2027/',
                   False, source='Google Ads', primary_text='marketing ads analytics')
    def test_analytics_news(self):
        self.check('Spot market shifts faster with Google Trends in Ask Advisor.',
                   'https://blog.google/products/marketingplatform/analytics/google-trends-ask-advisor/', True)
    def test_search_central(self):
        self.check('December update', 'https://developers.google.com/search/blog/2026/12/update', True)
    def test_meta_business(self):
        self.check('New tools for advertisers', 'https://about.fb.com/news/2026/12/tools/', True)
    def test_consumer_ai(self):
        self.check('Try AI on your phone', 'https://blog.google/technology/ai/phone/', False)
    def test_consumer_title_overrides_specialized(self):
        self.check('New Year resolutions', 'https://blog.google/products/ads-commerce/redirected/', False)
    def test_untrusted_domain(self):
        self.check('Advertising tools', 'https://blog.google.example.com/products/ads-commerce/', False)
    def test_missing_title(self):
        self.assertFalse(eligible_business_news({'source':'Google Ads','url':'https://blog.google/products/ads-commerce/test/'}))
    def test_audit_blocks_existing_bad_candidate(self):
        url='https://blog.google/products-and-platforms/products/search/new-years-resolutions-tips-2027/'
        a={'title':'AI Mode', 'content_type':'flow','body':'個人の目標','sources':[url]}
        r={'title':'AI Mode','article_type':'flow','automatic_checks_passed':True,'statistics_test':False,'history':[{'score':95,'issues':[]}],'selected_announcement':{'url':url,'date_iso':'2026-12-28'}}
        research={'articles':[{'title':'6 ways to stick to your 2027 resolutions with Search','url':url,'date_iso':'2026-12-28','primary_text':'Personal goals', 'source':'Google Ads'}]}
        issues,_=audit(a,r,research,date(2026,12,30))
        self.assertIn(SOURCE_SCOPE_ISSUE,issues)
    def test_stock_not_affected(self):
        url='https://www.sba.gov/example'
        a={'title':'Customer research','content_type':'stock','body':'顧客調査の手順','sources':[url]}
        r={'title':a['title'],'article_type':'stock','automatic_checks_passed':True,'statistics_test':False,'history':[{'score':95,'issues':[]}]}
        issues,_=audit(a,r,{'articles':[{'url':url,'primary_text':'Market research'}]},date(2026,12,30))
        self.assertNotIn(SOURCE_SCOPE_ISSUE,issues)

if __name__ == '__main__':
    unittest.main()
