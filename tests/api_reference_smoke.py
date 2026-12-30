"""Verify the locally bundled Scalar reference against the real preview API.

Build web/ first. Run with Playwright and optional CHROMIUM executable.
The preview API has no model weights; only the read-only health request is sent.
"""
import os
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright
from frontend_refinement_smoke import capture, preview


def main():
    with preview() as url, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM'), args=['--no-sandbox'])
        context = browser.new_context(viewport={'width': 1440, 'height': 960})
        external, errors = [], []

        def local_only(route):
            if urlsplit(route.request.url).hostname in ('127.0.0.1', None):
                route.continue_()
            else:
                external.append(route.request.url)
                route.abort()

        context.route('**/*', local_only)
        page = context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        response = page.goto(url + '/docs', wait_until='networkidle')
        assert response.status == 200
        expect(page.get_by_role('heading', name='Clinical ARM', exact=True)).to_be_visible()
        for method, endpoint in (('GET', '/health'), ('POST', '/source'), ('POST', '/extract'), ('GET', '/sample.pdf')):
            expect(page.locator(f'a[href="#{method}{endpoint}"]')).to_be_attached()
        expect(page.get_by_role('link', name='Swagger UI')).to_have_attribute('href', '/swagger')
        assert response.headers['content-security-policy'].find("connect-src 'self'") >= 0
        capture(page, 'clinical-arm-api-reference.png')
        page.get_by_role('button', name='Test Request (get /health)', exact=False).click()
        with page.expect_response(lambda r: r.url == url + '/health' and r.request.method == 'GET') as sent:
            page.get_by_role('button', name=f'Send get request to {url}/health', exact=False).click()
        assert sent.value.status == 200 and sent.value.json()['ready'] is False
        expect(page.get_by_role('button', name='Close Client')).to_be_visible()
        page.wait_for_timeout(500)
        capture(page, 'clinical-arm-api-request.png')
        assert not external and not errors, (external, errors)
        context.close()
        mobile = browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        mobile.route('**/*', local_only)
        page = mobile.new_page()
        page.goto(url + '/docs', wait_until='networkidle')
        expect(page.get_by_role('heading', name='Clinical ARM', exact=True)).to_be_visible()
        capture(page, 'clinical-arm-api-reference-mobile.png')
        assert not external
        mobile.close()
        browser.close()
        print('PASS local Scalar reference, four live endpoints, real GET health request, mobile, no external requests')


if __name__ == '__main__':
    main()
