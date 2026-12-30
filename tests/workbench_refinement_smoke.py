"""Exercise real Clinical ARM Studio preview and isolated synthetic extraction UI.

Build the frontend first (see frontend_refinement_smoke.py), then run this file
with Python and Playwright. The real preview server has no model weights. Only
the separate fixture context intercepts /health and /extract to simulate an
NDJSON response; that proves the frontend's result contract, not inference.
All documents and decisions are synthetic. External requests are blocked.
"""
from hashlib import sha256
import json
import os
import re
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from frontend_refinement_smoke import capture, preview


DOC_NAME = 'Synthetic workbench.txt'
DOC_TEXT = 'Study title: Synthetic protocol. Phase 2. This is fabricated test data.'
DOC_BYTES = DOC_TEXT.encode()


def local_only(route):
    if urlsplit(route.request.url).hostname in ('127.0.0.1', None):
        route.continue_()
    else:
        route.abort()


def new_context(browser, **kwargs):
    context = browser.new_context(viewport={'width': 1440, 'height': 920},
                                  reduced_motion='reduce', accept_downloads=True,
                                  permissions=['clipboard-read', 'clipboard-write'], **kwargs)
    context.route('**/*', local_only)
    return context


def sidebar(page):
    return page.get_by_role('complementary', name='Clinical ARM sidebar')


def dialog(page, name):
    return page.get_by_role('dialog', name=name, exact=True)


def select_tab(page, name):
    tab = page.get_by_role('tab', name=name, exact=True)
    tab.click()
    expect(tab).to_have_attribute('aria-selected', 'true')
    return page.get_by_role('tabpanel')


def open_sample(page):
    card = page.get_by_role('region', name='Protocol files')
    with page.expect_response(lambda res: urlsplit(res.url).path == '/sample.pdf') as fetched:
        card.get_by_role('button', name='Try a sample', exact=True).click()
    data = fetched.value.body()
    expect(page.locator('.viewer .sheet')).to_have_count(2)
    assert data.startswith(b'%PDF-')
    return data


def return_home(page):
    sidebar(page).get_by_role('button', name='Home', exact=True).click()
    expect(page.get_by_role('heading', name='Research overview')).to_be_visible()


def download_bytes(page, action):
    with page.expect_download() as download:
        action.click()
    return download.value.suggested_filename, download.value.path().read_bytes()


def check_find_in_document(page, query, expected_pages, capture_name=None):
    """Real PDF.js/text search must be local and use actual page text/counts."""
    viewer = page.locator('.viewer')
    trigger = viewer.get_by_role('button', name='Find in document', exact=True)
    posts = []

    def observe(request):
        if request.method == 'POST':
            posts.append(request.url)

    page.on('request', observe)
    try:
        trigger.focus()
        trigger.press('Enter')
        popover = page.get_by_role('dialog', name='Find in document', exact=True)
        expect(popover).to_be_visible()
        search = popover.get_by_role('searchbox', name='Find text', exact=True)
        expect(search).to_be_focused()
        search.fill('no-such-synthetic-search-token-ZX91')
        expect(popover.get_by_role('status')).to_contain_text(re.compile(r'no match|0 match', re.I))
        expect(popover.get_by_role('button', name='Next matching page')).to_be_disabled()
        search.fill(query)
        total = sum(expected_pages.values())
        summary = f'{total} {"match" if total == 1 else "matches"} on {len(expected_pages)} {"page" if len(expected_pages) == 1 else "pages"}'
        expect(popover.get_by_role('status')).to_have_text(summary)
        for number, count in expected_pages.items():
            count_label = f'{count} {"match" if count == 1 else "matches"}'
            row = popover.get_by_role('button', name=f'Page {number} {count_label}', exact=True)
            expect(row).to_be_visible()
            expect(row.locator('span')).to_have_text(count_label)
        if capture_name:
            capture(page, capture_name)
        search.press('Enter')
        first_page = min(expected_pages)
        expect(viewer.locator('.viewer-page-counter')).to_contain_text(f'{first_page} / ')
        expect(popover.get_by_role('button', name=re.compile(rf'^Page {first_page}\b', re.I))).to_have_attribute('aria-current', 'page')
        expect(popover.get_by_role('button', name='Previous matching page')).to_be_disabled()
        if len(expected_pages) > 1:
            search.press('Enter')
            second_page = sorted(expected_pages)[1]
            expect(viewer.locator('.viewer-page-counter')).to_contain_text(f'{second_page} / ')
            search.press('Shift+Enter')
            expect(viewer.locator('.viewer-page-counter')).to_contain_text(f'{first_page} / ')
        focus_page = max(expected_pages)
        popover.get_by_role('button', name=re.compile(rf'^Page {focus_page}\b', re.I)).click()
        expect(viewer.locator('.viewer-page-counter')).to_contain_text(f'{focus_page} / ')
        # Choosing a result may close the popover; explicitly exercise Escape
        # from an open search and confirm that its trigger regains focus.
        if not popover.is_visible():
            trigger.click()
        expect(popover).to_be_visible()
        page.keyboard.press('Escape')
        expect(popover).to_have_count(0)
        expect(trigger).to_be_focused()
        # Control+F is intercepted only when focus is inside this viewer.
        viewer.get_by_role('region', name='Document pages').focus()
        page.keyboard.press('Control+f')
        expect(popover).to_be_visible()
        expect(search).to_be_focused()
        page.keyboard.press('Escape')
        expect(popover).to_have_count(0)
        expect(trigger).to_be_focused()
        assert not posts, f'Find sent local protocol data in a POST: {posts}'
    finally:
        page.remove_listener('request', observe)
    print(f'PASS local find: {query!r}, counts {expected_pages}, no matches, page jump, Escape/focus and no POST')


def check_pdf_viewer_and_split(page, sample_bytes):
    viewer = page.locator('.viewer')
    expect(viewer.locator('[data-page="1"] canvas')).to_be_visible()
    capture(page, 'workbench-configure-default.png')
    expect(viewer.get_by_role('button', name='Previous page')).to_be_disabled()
    viewer.get_by_role('button', name='Go to page').click()
    viewer.get_by_role('button', name='Page 2', exact=True).click()
    expect(viewer.locator('[data-page="2"] canvas')).to_be_visible()
    expect(viewer.get_by_role('button', name='Previous page')).to_be_enabled()
    expect(viewer.get_by_role('button', name='Next page')).to_be_disabled()
    viewer.get_by_role('button', name='Previous page').click()
    expect(viewer.get_by_role('button', name='Previous page')).to_be_disabled()
    page_width = viewer.locator('[data-page="1"]').bounding_box()['width']
    viewer.get_by_role('button', name='Zoom in').click()
    expect(viewer.get_by_role('button', name='Fit to width')).to_have_text('110%')
    assert viewer.locator('[data-page="1"]').bounding_box()['width'] > page_width
    viewer.get_by_role('button', name='Zoom out').click()
    expect(viewer.get_by_role('button', name='Fit to width')).to_have_text('100%')
    viewer.get_by_role('button', name='Zoom out').click()
    viewer.get_by_role('button', name='Fit to width').click()
    expect(viewer.get_by_role('button', name='Fit to width')).to_have_text('100%')
    name, data = download_bytes(page, viewer.get_by_role('button', name='Download document'))
    assert name == 'healthcare-parse.pdf' and data == sample_bytes
    check_find_in_document(page, 'PARTICIPANTS', {1: 1, 2: 4}, 'workbench-pdf-find.png')
    viewer.get_by_role('button', name='Previous page').click()
    expect(viewer.get_by_role('button', name='Previous page')).to_be_disabled()
    panel = page.get_by_role('tabpanel')
    expect(panel).to_be_visible()
    handle = page.get_by_role('separator', name='Resize document and analysis panels', exact=True)
    expect(handle).to_be_visible()
    expect(handle).to_have_attribute('aria-orientation', 'vertical')
    before = viewer.bounding_box()['width']
    handle.focus()
    handle.press('ArrowLeft')
    after = viewer.bounding_box()['width']
    assert after < before, f'Keyboard resize did not narrow document pane: {before}, {after}'
    handle.press('ArrowRight')
    assert viewer.bounding_box()['width'] > after, 'Keyboard resize did not widen document pane'
    handle_box = handle.bounding_box()
    x, y = handle_box['x'] + handle_box['width']/2, handle_box['y'] + handle_box['height']/2
    previous = viewer.bounding_box()['width']
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 75, y, steps=8)
    page.mouse.up()
    assert viewer.bounding_box()['width'] > previous + 10, 'Pointer resize did not move the split'
    capture(page, 'workbench-pdf.png')

    page.set_viewport_size({'width': 390, 'height': 844})
    expect(viewer).not_to_be_visible()
    expect(panel).to_be_visible()
    page.get_by_role('button', name='Document', exact=True).click()
    expect(viewer).to_be_visible()
    expect(panel).not_to_be_visible()
    capture(page, 'workbench-document-mobile.png')
    page.get_by_role('button', name='Analysis', exact=True).click()
    expect(panel).to_be_visible()
    expect(viewer).not_to_be_visible()
    capture(page, 'workbench-analysis-mobile.png')
    page.set_viewport_size({'width': 1440, 'height': 920})
    expect(viewer).to_be_visible()
    expect(panel).to_be_visible()
    print('PASS real PDF: page navigation, zoom, identical-byte download, keyboard/pointer resize and mobile panes')


def check_configuration_and_code(page, url):
    tablist = page.get_by_role('tablist')
    for label in ('Configure', 'Result', 'Review', 'Code'):
        expect(tablist.get_by_role('tab', name=label, exact=True)).to_be_visible()
    tablist.get_by_role('tab', name='Configure', exact=True).focus()
    page.keyboard.press('ArrowRight')
    expect(tablist.get_by_role('tab', name='Result', exact=True)).to_have_attribute('aria-selected', 'true')
    expect(page.get_by_role('tabpanel')).to_contain_text('Run extraction to review fields and source evidence.')
    panel = select_tab(page, 'Configure')
    base = panel.get_by_role('radio', name=re.compile(r'^Qwen2\.5-0\.5B'))
    adapted = panel.get_by_role('radio', name=re.compile(r'^Clinical ARM v3'))
    expect(adapted).to_be_checked()
    base.click()
    expect(base).to_be_checked()
    adapted.click()
    expect(adapted).to_be_checked()
    for label in ('Show citations', 'Show missing fields', 'Study summary'):
        control = panel.get_by_role('switch', name=re.compile('^' + label))
        expect(control).to_be_checked()
        control.click()
        expect(control).not_to_be_checked()
        control.click()
        expect(control).to_be_checked()
    panel.get_by_text('Compare models', exact=True).click()
    compare = panel.get_by_role('switch', name=re.compile(r'^Run both models'))
    compare.click()
    expect(compare).to_be_checked()
    panel.get_by_text('Extraction fields', exact=True).click()
    panel.get_by_role('combobox', name='Field', exact=True).select_option('study_title')
    expect(panel.get_by_role('combobox', name='Field', exact=True)).to_have_value('study_title')
    code = select_tab(page, 'Code')
    command = f'curl -F "file=@protocol.pdf" -F "variant=both" -F "field=study_title" {url}/extract'
    expect(code.locator('.ui-codec__pre')).to_have_text(command)
    code.get_by_role('button', name='Copy code', exact=True).click()
    expect(code.get_by_role('button', name='Copied', exact=True)).to_be_visible()
    assert page.evaluate('navigator.clipboard.readText()') == command
    expect(code.get_by_role('link', name='Open API reference')).to_have_attribute('href', '/docs')
    capture(page, 'workbench-code.png')
    expect(page.get_by_role('button', name='Preview only', exact=True)).to_be_disabled()
    print('PASS real configuration: accessible tabs, model radios, switches/compare/field, exact local API command and clipboard')


def check_empty_dialogs_and_add(page):
    return_home(page)
    side = sidebar(page)
    side.get_by_role('button', name='Usage', exact=True).click()
    usage = dialog(page, 'Usage')
    expect(usage).to_contain_text('0 completed runs this session')
    expect(usage).to_contain_text('No completed runs yet')
    expect(usage).to_have_attribute('aria-modal', 'true')
    capture(page, 'workbench-usage-empty.png')
    page.keyboard.press('Escape')
    expect(usage).to_have_count(0)
    expect(side.get_by_role('button', name='Usage', exact=True)).to_be_focused()
    side.get_by_role('button', name='Models', exact=True).click()
    models = dialog(page, 'Models')
    expect(models).to_contain_text('Preview only')
    for name in ('Clinical ARM v3', 'Qwen2.5-0.5B', 'Compare both'):
        expect(models.get_by_role('button', name=name, exact=True)).to_be_visible()
    capture(page, 'workbench-models-preview.png')
    models.get_by_role('button', name='Clinical ARM v3', exact=True).click()
    expect(models).to_have_count(0)
    side.get_by_role('button', name='Settings', exact=True).click()
    settings = dialog(page, 'Settings')
    # Tab traversal stays inside the real modal rather than escaping to the
    # background dashboard; Radix restores focus on dismissal.
    for key in ('Tab', 'Tab', 'Tab', 'Tab', 'Shift+Tab'):
        page.keyboard.press(key)
        assert settings.evaluate('el => el.contains(document.activeElement)'), 'Modal focus escaped'
    settings.get_by_role('textbox', name='First name', exact=True).fill('Synthetic')
    settings.get_by_role('textbox', name='Last name (optional)').fill('Research')
    capture(page, 'workbench-settings.png')
    settings.get_by_role('button', name='Save settings', exact=True).click()
    expect(settings).to_have_count(0)
    expect(side.get_by_role('button', name='Synthetic Research Workspace', exact=True)).to_be_visible()
    side.get_by_role('button', name='Add document', exact=True).click()
    add = dialog(page, 'Add document')
    expect(add.get_by_role('textbox', name='Protocol text')).to_be_visible()
    capture(page, 'workbench-add-document.png')
    with page.expect_file_chooser() as chooser:
        add.get_by_role('button', name='Upload PDF or TXT', exact=True).click()
    chooser.value.set_files({'name': DOC_NAME, 'mimeType': 'text/plain', 'buffer': DOC_BYTES})
    expect(add).to_have_count(0)
    expect(page.locator('.viewer')).to_contain_text(DOC_TEXT)
    name, data = download_bytes(page, page.locator('.viewer').get_by_role('button', name='Download document'))
    assert name == DOC_NAME and data == DOC_BYTES
    check_find_in_document(page, 'synthetic', {1: 1}, 'workbench-txt-find.png')
    side.get_by_role('button', name='Documents', exact=True).click()
    documents = dialog(page, 'Documents')
    expect(documents.get_by_role('button', name='Healthcare Parse', exact=True)).to_be_visible()
    capture(page, 'workbench-documents.png')
    documents.get_by_role('button', name='Synthetic workbench', exact=True).click()
    expect(documents).to_have_count(0)
    expect(page.locator('.viewer')).to_contain_text(DOC_TEXT)
    actions = page.get_by_role('button', name='Pipeline actions', exact=True)
    actions.focus()
    actions.press('Enter')
    expect(page.get_by_role('menu')).to_be_visible()
    page.keyboard.press('Escape')
    expect(page.get_by_role('menu')).to_have_count(0)
    expect(actions).to_be_focused()
    actions.press('ArrowDown')
    menu = page.get_by_role('menu')
    expect(menu.get_by_role('menuitem', name='Rename pipeline', exact=True)).to_be_focused()
    page.keyboard.press('Enter')
    rename = dialog(page, 'Rename pipeline')
    rename.get_by_role('textbox', name='Pipeline name').fill('Synthetic testing pipeline')
    rename.get_by_role('button', name='Rename', exact=True).click()
    expect(page.get_by_role('navigation', name='Pipeline breadcrumb')).to_contain_text('Synthetic testing pipeline')
    page.get_by_role('button', name='Add doc', exact=True).click()
    add = dialog(page, 'Add document')
    add.get_by_role('textbox', name='Protocol text').fill('A second synthetic protocol from pasted text.')
    add.get_by_role('button', name='Add document', exact=True).click()
    expect(page.locator('.viewer')).to_contain_text('A second synthetic protocol from pasted text.')
    picker = page.get_by_role('button', name='Pasted protocol.txt', exact=True)
    picker.focus()
    picker.press('Enter')
    menu = page.get_by_role('menu')
    expect(menu.get_by_role('menuitemradio', name='Pasted protocol.txt', exact=True)).to_have_attribute('aria-checked', 'true')
    page.keyboard.press('Escape')
    expect(menu).to_have_count(0)
    expect(picker).to_be_focused()
    picker.press('Enter')
    menu.get_by_role('menuitemradio', name=DOC_NAME, exact=True).focus()
    page.keyboard.press('Enter')
    expect(menu).to_have_count(0)
    expect(page.locator('.viewer')).to_contain_text(DOC_TEXT)
    expect(page.get_by_role('button', name=DOC_NAME, exact=True)).to_be_focused()
    print('PASS real dialogs: Usage empty, Models, Settings rename, focus trap/restore, Add file chooser and paste, Documents, pipeline rename and TXT byte-identical download')


def review_panel(page):
    select_tab(page, 'Review')
    review = page.get_by_role('region', name='Human review')
    expect(review).to_be_visible()
    return review


def filter_review(review, name):
    control = review.get_by_role('radiogroup', name='Review filter').get_by_role('radio', name=name, exact=True)
    control.click()
    expect(control).to_be_checked()


def check_manual_review(page, fields):
    review = review_panel(page)
    total = len(fields) + 1
    expect(review).to_contain_text(f'0 of {total} reviewed')
    filters = review.get_by_role('radiogroup', name='Review filter')
    filters.get_by_role('radio', name='Pending', exact=True).focus()
    page.keyboard.press('ArrowRight')
    expect(filters.get_by_role('radio', name='Reviewed', exact=True)).to_be_checked()
    expect(review).to_contain_text('No decisions yet.')
    filter_review(review, 'Pending')
    review.get_by_role('button', name=re.compile(r'^Study title\b')).click()
    review.get_by_role('textbox', name='Reviewed value').fill('Synthetic protocol')
    attach = review.get_by_role('button', name='Attach quote', exact=True)
    review.get_by_role('textbox', name='Source quotation').fill('Fabricated source mismatch')
    expect(attach).to_be_disabled()
    review.get_by_role('textbox', name='Source quotation').fill('Synthetic protocol')
    expect(attach).to_be_enabled()
    attach.click()
    expect(review.get_by_role('button', name=re.compile(r'^Page 1\s+Synthetic protocol'))).to_be_visible()
    review.get_by_role('button', name=re.compile(r'^Page 1\s+Synthetic protocol')).click()
    review.get_by_role('textbox', name='Review note').fill('Verified in the synthetic source.')
    review.get_by_role('button', name='Save correction', exact=True).click()
    expect(review).to_contain_text(f'1 of {total} reviewed')
    review.get_by_role('button', name=re.compile(r'^Phase\b')).click()
    review.get_by_role('button', name='Mark unknown', exact=True).click()
    expect(review).to_contain_text(f'2 of {total} reviewed')
    filename, data = download_bytes(page, review.get_by_role('button', name='Export review', exact=True))
    record = json.loads(data)
    assert filename == DOC_NAME + '.review.json'
    assert record['format'] == 'clinical-arm-review/1' and record['sha256'] == sha256(DOC_BYTES).hexdigest()
    assert record['reviewed'] == {'study_title': 'Synthetic protocol', 'phase': 'unknown'}
    assert [event['action'] for event in record['history']] == ['corrected', 'unknown']
    assert record['history'][0]['evidence'] == [{'page': 1, 'snippet': 'Synthetic protocol'}]
    assert record['history'][0]['origin'] is None and record['history'][1]['evidence'] == []
    page.locator('.workbench-content').evaluate('el => { el.scrollTop = 0 }')
    capture(page, 'workbench-manual-review.png')

    # Replay in a fresh Studio session, first rejecting a wrong document hash.
    page.on('dialog', lambda message: message.accept() if message.type == 'beforeunload' else message.dismiss())
    page.reload()
    side = sidebar(page)
    side.get_by_role('button', name='Add document', exact=True).click()
    add = dialog(page, 'Add document')
    with page.expect_file_chooser() as chooser:
        add.get_by_role('button', name='Upload PDF or TXT', exact=True).click()
    chooser.value.set_files({'name': DOC_NAME, 'mimeType': 'text/plain', 'buffer': DOC_BYTES})
    review = review_panel(page)
    expect(review).to_contain_text(f'0 of {total} reviewed')
    upload = review.get_by_label('Resume saved review')
    bad_record = {**record, 'sha256': '0' * 64}
    upload.set_input_files({'name': 'wrong.json', 'mimeType': 'application/json', 'buffer': json.dumps(bad_record).encode()})
    expect(review.get_by_role('alert')).to_have_text('Choose a review JSON exported for this same document.')
    upload.set_input_files({'name': filename, 'mimeType': 'application/json', 'buffer': data})
    expect(review).to_contain_text(f'2 of {total} reviewed')
    filter_review(review, 'Reviewed')
    review.get_by_role('button', name=re.compile(r'^Study title\b')).click()
    review.get_by_role('button', name='Reopen', exact=True).click()
    expect(review).to_contain_text(f'1 of {total} reviewed')
    _, restored_bytes = download_bytes(page, review.get_by_role('button', name='Export review', exact=True))
    restored = json.loads(restored_bytes)
    assert restored['reviewed'] == {'phase': 'unknown'}
    assert restored['history'][-1]['action'] == 'reopened' and 'study_title' in restored['pending']
    print('PASS real human review: source quotation validation, correction/unknown, export, bad hash rejected, resume and reopen')


def check_invalid_encoding(page):
    return_home(page)
    sidebar(page).get_by_role('button', name='Add document', exact=True).click()
    with page.expect_file_chooser() as chooser:
        dialog(page, 'Add document').get_by_role('button', name='Upload PDF or TXT', exact=True).click()
    chooser.value.set_files({'name': 'Invalid encoding.txt', 'mimeType': 'text/plain', 'buffer': b'\xff\xfe'})
    expect(page.locator('.viewer').get_by_role('alert')).to_contain_text('UTF-8 text file')
    with page.expect_response(lambda res: urlsplit(res.url).path == '/source') as source:
        review = review_panel(page)
    assert source.value.status == 422, f'Expected real /source rejection, got {source.value.status}'
    expect(review.get_by_role('alert')).to_contain_text('Unable to read the source')
    print('PASS real invalid encoding: local TXT preview and source API show an error rather than fabricated content')


def synthetic_runs(health):
    """Make a clearly synthetic API-contract fixture on the fictional sample."""
    fields = ['nct_id', *health['fields']]
    runs = {}
    for variant in ('v3', 'base'):
        details = {field: {'value': 'unknown', 'status': 'not_found', 'evidence': []} for field in fields}
        if variant == 'v3':
            details['study_title'] = {'value': 'Walking and Sleep Quality in Adults', 'status': 'supported',
                                      'evidence': [{'page': 1, 'snippet': 'Walking and Sleep Quality in Adults'}]}
            details['estimated_sample_size'] = {'value': '120 participants', 'status': 'source_estimated_sample_size',
                                                'evidence': [{'page': 2, 'snippet': '120 participants in total'}]}
            details['secondary_endpoints'] = {'value': ['Change in mean daily step count at week 12.', 'Change in diary-reported total sleep time at week 12.'],
                                               'status': 'section_items', 'evidence': [{'page': 2, 'snippet': 'Change in mean daily step count at week 12.'}, {'page': 2, 'snippet': 'Change in diary-reported total sleep time at week 12.'}]}
        runs[variant] = {
            'pipeline': 'synthetic-fixture-not-inference', 'model': health['model'], 'revision': health['revision'],
            'adapted': variant == 'v3', 'variant': variant,
            'adapter_sha256': health['adapter_sha256'] if variant == 'v3' else None,
            'inference_seconds': 0, 'extraction': {field: item['value'] for field, item in details.items()},
            'details': details, 'unknown_fields': [field for field, item in details.items() if item['value'] == 'unknown'],
            'summary': 'Synthetic fixture only; no model inference occurred.',
            'encoding_warning_pages': [2],
        }
    return runs


def check_synthetic_results(context, url, health):
    runs = synthetic_runs(health)
    events = [{'event': 'start', 'total': len(health['fields']) * 2, 'pages': 2, 'encoding_warning_pages': [2]}]
    for variant, run in runs.items():
        for field in health['fields']:
            events.append({'event': 'field', 'variant': variant, 'field': field, 'result': run['details'][field]})
    events.append({'event': 'complete', 'pages': 2, 'runs': runs})
    ndjson = ''.join(json.dumps(event) + '\n' for event in events)
    calls = []
    pending_routes = []

    def extract_fixture(route):
        calls.append((route.request.method, route.request.post_data_buffer))
        # Deliberately hold the request so the real controlled loading state can
        # be inspected before a fixture response is released; no fake timers.
        pending_routes.append(route)

    context.route(url + '/health', lambda route: route.fulfill(json={**health, 'ready': True}))
    context.route(url + '/extract?stream=true', extract_fixture)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(url)
    expect(page.locator('#sidebar-model-status')).to_have_text('Model loaded')
    open_sample(page)
    configure = select_tab(page, 'Configure')
    configure.get_by_text('Compare models', exact=True).click()
    configure.get_by_role('switch', name=re.compile(r'^Run both models')).click()
    with page.expect_request(lambda request: request.url == url + '/extract?stream=true'):
        page.get_by_role('button', name='Run', exact=True).click()
    result = page.get_by_role('tabpanel')
    loader = result.locator('.ui-tlc[role=status]')
    expect(loader).to_contain_text('Reading document')
    expect(page.get_by_role('button', name='Stop', exact=True)).to_be_visible()
    expect(result.get_by_role('progressbar', name='Extraction progress')).to_be_visible()
    # The upstream loader can auto-advance after 2200ms, but this integration
    # must remain controlled while the real request has delivered no events.
    page.wait_for_timeout(2400)
    expect(loader).to_contain_text('Reading document')
    expect(loader).not_to_have_attribute('data-done', 'true')
    capture(page, 'workbench-synthetic-loading.png')
    assert len(pending_routes) == 1, 'Expected a single held fixture request'
    pending_routes.pop().fulfill(status=200, content_type='application/x-ndjson', body=ndjson)
    expect(loader).to_have_attribute('data-done', 'true')
    expect(loader).to_contain_text('Extraction complete')
    summary = result.locator('.rp-summary')
    expect(summary.locator('.rp-summary-row')).to_have_count(3)
    expect(summary.locator('li')).to_have_count(2)
    expect(summary).to_contain_text('Walking and Sleep Quality in Adults')
    expect(summary).to_contain_text('120 participants')
    summary.get_by_role('button', name='Estimated sample size summary source page 2', exact=True).click()
    expect(page.locator('.viewer [data-page="2"] mark').first).to_be_visible(timeout=15000)
    summary.get_by_text('Original summary text', exact=True).click()
    expect(summary).to_contain_text('Synthetic fixture only; no model inference occurred.')
    summary.get_by_text('Original summary text', exact=True).click()
    summary.evaluate("el => el.scrollIntoView({block: 'start'})")
    capture(page, 'clinical-arm-study-summary.png')
    expect(result.get_by_role('alert')).to_contain_text('Unreadable characters on pages 2')
    expect(result).to_contain_text('Unreviewed output')
    expect(result).to_contain_text('Walking and Sleep Quality in Adults')
    result.get_by_role('button', name=re.compile(r'^Page 2 · 120 participants in total')).click()
    expect(page.locator('.viewer [data-page="2"] mark').first).to_be_visible(timeout=15000)
    check_find_in_document(page, 'walking', {1: 3, 2: 2})
    expect(page.locator('.viewer [data-page="2"] mark').first).to_be_visible(timeout=15000)
    result.get_by_role('button', name='JSON', exact=True).click()
    parsed = json.loads(result.locator('pre').inner_text())
    assert parsed == runs['v3']['extraction']
    result.get_by_role('button', name='JSON', exact=True).click()
    name, data = download_bytes(page, result.get_by_role('button', name='Export original results', exact=True))
    assert name == 'Healthcare Parse.json' and json.loads(data) == runs
    assert len(calls) == 1
    method, body = calls[0]
    assert method == 'POST' and body and b'name="variant"\r\n\r\nboth\r\n' in body and b'filename="healthcare-parse.pdf"' in body
    capture(page, 'workbench-synthetic-result.png')
    header_export = page.locator('.workbench-header-actions').get_by_role('button', name='Export original results', exact=True)
    header_export.hover()
    expect(page.get_by_role('tooltip')).to_have_text('Export original results')
    # Model results must be independently selectable, and review can use either
    # model's suggestions without rewriting the exported original data.
    result.get_by_role('radio', name='Qwen2.5-0.5B', exact=True).click()
    expect(result).to_contain_text('Original')
    result.get_by_role('radio', name='Clinical ARM v3', exact=True).click()
    configure = select_tab(page, 'Configure')
    for label in ('Show missing fields', 'Show citations', 'Study summary'):
        configure.get_by_role('switch', name=label, exact=True).click()
    result = select_tab(page, 'Result')
    expect(result.locator('.rp-field')).to_have_count(3)
    expect(result.locator('.rp-citation')).to_have_count(0)
    expect(result.locator('.rp-summary')).to_have_count(0)
    configure = select_tab(page, 'Configure')
    for label in ('Show missing fields', 'Show citations', 'Study summary'):
        configure.get_by_role('switch', name=label, exact=True).click()
    result = select_tab(page, 'Result')
    result.get_by_role('button', name='Review fields', exact=True).click()
    review = page.get_by_role('region', name='Human review')
    expect(review.get_by_role('button', name='Suggestions')).to_be_visible()
    review.get_by_role('button', name='Suggestions').click()
    page.get_by_role('menuitemradio', name='Qwen2.5-0.5B').click()
    review.get_by_role('button', name='Suggestions').click()
    page.get_by_role('menuitemradio', name='Clinical ARM v3').click()
    review.get_by_role('button', name=re.compile(r'^Study title\b')).click()
    review.get_by_role('button', name='Accept value', exact=True).click()
    expect(review).to_contain_text(f'1 of {len(health["fields"]) + 1} reviewed')
    result = select_tab(page, 'Result')
    _, after_review = download_bytes(page, result.get_by_role('button', name='Export original results', exact=True))
    assert json.loads(after_review) == runs
    sidebar(page).get_by_role('button', name='Usage', exact=True).click()
    usage = dialog(page, 'Usage')
    expect(usage).to_contain_text('1 completed run this session')
    capture(page, 'workbench-synthetic-usage.png')
    _, history = download_bytes(page, usage.get_by_role('button', name=re.compile(r'^healthcare-parse\.pdf')))
    assert json.loads(history) == runs
    assert not errors, f'Synthetic UI errors: {errors}'
    print('PASS synthetic NDJSON fixture (NOT model inference): encoding/citation highlight, model selection, JSON toggle, original result/usage export, independent review')


def main():
    with preview() as url, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM'), args=['--no-sandbox'])
        try:
            real = new_context(browser)
            page = real.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            health = page.request.get(url + '/health').json()
            assert health['ready'] is False
            page.goto(url)
            expect(page.locator('#sidebar-model-status')).to_have_text('Preview only (model not loaded)')
            sample_bytes = open_sample(page)
            check_pdf_viewer_and_split(page, sample_bytes)
            check_configuration_and_code(page, url)
            check_empty_dialogs_and_add(page)
            check_manual_review(page, health['fields'])
            check_invalid_encoding(page)
            assert not errors, f'Real preview UI errors: {errors}'
            real.close()
            fixture = new_context(browser)
            check_synthetic_results(fixture, url, health)
            fixture.close()
        finally:
            browser.close()


if __name__ == '__main__':
    main()
