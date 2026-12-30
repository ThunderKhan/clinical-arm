"""Smoke-test the real Studio preview, without weights or external services.

Build the UI with ``npm ci --prefix web && npm run build --prefix web``.
Install the server + Playwright dependencies and a Chromium browser, then run
``python tests/frontend_refinement_smoke.py`` from any directory. Optionally set
CHROMIUM to a compatible executable. Only synthetic, in-memory documents are used.
"""
from contextlib import contextmanager
import os
from pathlib import Path
import re
import socket
import sys
import threading
import time
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from clinical_arm.server import create_app


@contextmanager
def preview():
    if not (ROOT / 'web/dist/index.html').is_file():
        raise RuntimeError('Build the frontend first: npm run build --prefix web')
    # An OS-assigned loopback port supports parallel smoke tests without attaching
    # to somebody else's server. Use the application's own preview-mode ASGI app.
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        server = uvicorn.Server(uvicorn.Config(create_app(None, None), log_level='warning'))
        thread = threading.Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 15
            while not server.started:
                if not thread.is_alive() or time.monotonic() >= deadline:
                    raise RuntimeError('Local Studio preview failed to start')
                time.sleep(.05)
            yield f'http://127.0.0.1:{sock.getsockname()[1]}'
        finally:
            server.should_exit = True
            thread.join(timeout=10)


def capture(page, filename):
    folder = os.environ.get('SCREENSHOTS')
    if folder:
        dest = Path(folder)
        dest.mkdir(exist_ok=True, parents=True)
        page.mouse.move(800, 15)
        page.screenshot(path=dest / filename)


def check_shared_gutter(page, elements):
    # Use rendered bounding boxes, not classes with parallel-looking CSS rules.
    # Every primary part of the dashboard should start on the same visible axis.
    bounds = {}
    for name, element in elements.items():
        expect(element).to_be_visible()
        bounds[name] = element.bounding_box()
    gutter = bounds['title']['x']
    for name, box in bounds.items():
        assert abs(box['x'] - gutter) <= 1, f'{name} does not share the title gutter: {bounds}'
        assert box['x'] >= 0 and box['x'] + box['width'] <= page.viewport_size['width'] + 1, (
            f'{name} extends outside the viewport: {box}'
        )
    # A hidden clip at the document level is not enough: the workbench's own
    # scroller and dashboard container must also fit. Internal table overflow
    # may be contained in its own scroller if needed, not in the whole page.
    overflow = page.evaluate("""() => [document.documentElement, document.body,
        document.querySelector('.main'), document.querySelector('.home')]
        .filter(Boolean).map(e => ({element: e.className || e.tagName,
            inner: e.clientWidth, scroll: e.scrollWidth})).filter(item => item.scroll > item.inner + 1)""")
    assert not overflow, f'Dashboard has horizontal page overflow: {overflow}'


def check_centered_dropper(page, intake, card):
    home = page.locator('.research-home').bounding_box()
    box = card.bounding_box()
    assert abs((home['x'] + home['width'] / 2) - (box['x'] + box['width'] / 2)) <= 1, (home, box)
    assert abs(intake.bounding_box()['x'] - box['x']) <= 1


def check_pipeline_count(page, visible, total):
    count = page.locator('.research-count')
    expect(count).to_have_attribute('aria-label', f'{visible} of {total} pipelines')
    expect(count).to_have_text(str(total) if visible == total else f'{visible} of {total}')
    expect(page.locator('.research-projects .record')).to_have_count(visible)


def check_dashboard(page, exercise_controls=True):
    title = page.get_by_role('heading', level=1, name='Research overview', exact=True)
    intake = page.get_by_role('heading', level=2, name='Start an analysis', exact=True)
    card = page.get_by_role('region', name='Protocol files')
    pipelines = page.locator('.research-pipelines')
    pipeline_heading = pipelines.get_by_role('heading', level=2, name=re.compile(r'^Pipelines\b'))
    table = pipelines.locator('.research-projects')
    expect(page.locator('.research-bar')).to_have_count(0)
    expect(title).to_be_visible()
    expect(page.get_by_text('Extract, compare and review source-backed clinical protocol data.', exact=True)).to_be_visible()
    expect(intake).to_be_visible()
    expect(pipeline_heading).to_be_visible()
    # Preview is supplied by the real local FastAPI server, not a fabricated
    # "ready" dashboard badge. The sample has zero staged files until opened.
    expect(page.locator('#sidebar-model-status')).to_have_text('Preview only (model not loaded)')
    expect(page.locator('#sidebar-model-status')).not_to_have_class(re.compile(r'\bis-loaded\b'))
    expect(card.get_by_role('status')).to_have_text('No files yet')
    check_pipeline_count(page, 1, 1)
    sample = table.locator('.record').filter(has=page.get_by_role('button', name='Healthcare Parse', exact=True))
    expect(sample).to_have_count(1)
    expect(sample.locator('.research-sample')).to_have_text('Sample')
    expect(sample.locator('.research-record-files')).to_have_text(re.compile(r'^0\s*files$'))
    expect(sample.locator('.research-record-files')).to_have_attribute('title', 'No files staged; sample available')
    check_shared_gutter(page, {'title': title, 'pipelines': pipeline_heading, 'table': table})
    check_centered_dropper(page, intake, card)
    # Verify the newly established hierarchy, not just that title text exists.
    font = lambda locator: float(locator.evaluate('el => getComputedStyle(el).fontSize').removesuffix('px'))
    assert font(title) > font(pipeline_heading) > font(table.locator('.tr.head')), 'Dashboard title/section/metadata hierarchy flattened'
    if page.viewport_size['width'] >= 960:
        assert (font(title), font(pipeline_heading), font(intake)) == (34, 22, 17)
    model_filter = pipelines.locator('.research-filter-group')
    expect(model_filter.get_by_role('button', name='All models', exact=True)).to_be_visible()
    if exercise_controls:
        model_filter.get_by_role('button', name='All models', exact=True).click()
        model_filter.get_by_role('button', name='Qwen2.5-0.5B', exact=True).click()
        check_pipeline_count(page, 0, 1)
        expect(table.get_by_text('No matching pipelines.', exact=True)).to_be_visible()
        model_filter.get_by_role('button', name='Qwen2.5-0.5B', exact=True).click()
        model_filter.get_by_role('button', name='All models', exact=True).click()
        check_pipeline_count(page, 1, 1)
        pipelines.get_by_role('button', name='Search', exact=True).click()
        search = pipelines.get_by_role('searchbox', name='Search overview pipelines')
        search.fill('not-an-existing-project')
        check_pipeline_count(page, 0, 1)
        search.fill('Healthcare')
        check_pipeline_count(page, 1, 1)
        pipelines.get_by_role('button', name='Close search', exact=True).click()
        page.keyboard.press('Control+k')
        shortcut_search = pipelines.get_by_role('searchbox', name='Search overview pipelines')
        expect(shortcut_search).to_be_focused()
        pipelines.get_by_role('button', name='Close search', exact=True).click()
        view = pipelines.get_by_role('group', name='Pipeline view')
        view.get_by_role('button', name='Grid view').click()
        expect(view.get_by_role('button', name='Grid view')).to_have_attribute('aria-pressed', 'true')
        expect(table).to_have_class(re.compile(r'\bgrid\b'))
        check_pipeline_count(page, 1, 1)
        view.get_by_role('button', name='List view').click()
        expect(view.get_by_role('button', name='List view')).to_have_attribute('aria-pressed', 'true')
        expect(table).to_have_class(re.compile(r'\btable\b'))
        if page.viewport_size['width'] >= 960:
            expect(pipelines.locator('kbd')).to_have_text('n')
        title.click()
        page.keyboard.press('n')
        expect(page.get_by_role('dialog', name='Add document')).to_be_visible()
        page.keyboard.press('Escape')
        check_shared_gutter(page, {'title': title, 'pipelines': pipeline_heading, 'table': table})
        check_centered_dropper(page, intake, card)
    print(f'PASS overview {page.viewport_size["width"]}px: compact header, hierarchy, truthful preview, centered intake and aligned pipeline gutter')


def check_sidebar(page):
    sidebar = page.get_by_role('complementary', name='Clinical ARM sidebar')
    nav = sidebar.get_by_role('navigation', name='General')
    toggle = sidebar.get_by_role('button', name='Expand sidebar', exact=True)
    expect(toggle).to_have_attribute('aria-expanded', 'false')
    expect(sidebar.get_by_role('button', name='Collapse sidebar', exact=True)).to_have_count(0)
    assert sidebar.bounding_box()['width'] < 100
    # The default avatar is a decoded local SVG, not a remote service or initial.
    for avatar in (sidebar.locator('img.side-avatar'), page.locator('.who img.avatar').first):
        expect(avatar).to_have_attribute('src', '/workspace-avatar.svg')
        expect(avatar).to_have_js_property('complete', True)
        assert avatar.evaluate('(image) => image.naturalWidth > 0')
    capture(page, 'sidebar-compact.png')
    toggle.hover()
    expect(sidebar.locator('.side-toggle-icon')).to_have_css('opacity', '1')
    page.mouse.move(700, 50)
    page.keyboard.press('Tab')
    toggle.focus()
    expect(sidebar.locator('.side-toggle-icon')).to_have_css('opacity', '1')
    toggle.press('Enter')
    collapse = sidebar.get_by_role('button', name='Collapse sidebar', exact=True)
    expect(collapse).to_have_attribute('aria-expanded', 'true')
    expect(collapse).to_be_focused()
    expect(sidebar.get_by_role('button', name='Expand sidebar', exact=True)).to_have_count(0)
    # In the open header, the brand must stay visible. The collapse affordance
    # is a separate, permanently shown button to the right of the wordmark.
    brand = sidebar.locator('.side-brand')
    logo = brand.locator('.side-meridian')
    wordmark = brand.locator('.side-wordmark')
    expect(logo).to_be_visible()
    expect(wordmark).to_contain_text('Clinical ARM')
    expect(wordmark).to_be_visible()
    expect(collapse.locator('svg')).to_be_visible()
    expect(collapse.locator('svg')).to_have_css('opacity', '1')
    logo_box, mark_box, collapse_box = (item.bounding_box() for item in (logo, wordmark, collapse))
    assert logo_box['x'] + logo_box['width'] <= mark_box['x'] + 1, 'Logo is not to the left of the wordmark'
    assert mark_box['x'] + mark_box['width'] <= collapse_box['x'] + 1, 'Collapse button is not independently right-aligned'
    assert collapse_box['y'] < mark_box['y'] + mark_box['height'], 'Collapse button is not in the brand header'
    logo.hover()
    expect(logo).to_have_css('opacity', '1')
    expect(collapse.locator('svg')).to_have_css('opacity', '1')
    assert collapse.evaluate('(button) => !button.contains(button.closest(".side-brand").querySelector(".side-meridian"))')
    expect(nav.get_by_text('General', exact=True)).to_be_visible()
    assert nav.get_by_role('group', name='General', exact=True).get_by_role('button').count() == 3
    assert nav.get_by_role('group', name='Research tools', exact=True).get_by_role('button').count() == 3
    expect(nav.get_by_text('Research tools', exact=True)).to_be_visible()
    capture(page, 'sidebar-expanded.png')
    for group, labels in [('General', ('Home', 'Usage', 'Documents')),
                          ('Research tools', ('Models', 'API reference', 'Settings'))]:
        for label in labels:
            expect(nav.get_by_role('group', name=group, exact=True).get_by_role('button', name=label, exact=True)).to_be_visible()
    models = nav.get_by_role('button', name='Models', exact=True)
    expect(models.locator('.side-status.is-preview')).to_be_visible()
    expect(models.locator('.side-status.is-loaded')).to_have_count(0)
    for label in ('Usage', 'Documents', 'Models', 'Settings'):
        nav.get_by_role('button', name=label, exact=True).click()
        expect(page.get_by_role('dialog', name=label)).to_be_visible()
        if label == 'Usage':
            expect(page.get_by_role('dialog', name=label)).to_contain_text('0 completed runs this session')
        page.keyboard.press('Escape')
    with page.expect_popup() as popup:
        nav.get_by_role('button', name='API reference').click()
    expect(popup.value).to_have_url(re.compile(r'/docs$'))
    popup.value.close()
    search = sidebar.get_by_role('searchbox', name='Search pipelines')
    search.fill('not-a-pipeline')
    expect(page.get_by_text('No matching pipelines.', exact=True)).to_be_visible()
    search.fill('Healthcare')
    expect(page.get_by_role('button', name='Healthcare Parse', exact=True)).to_be_visible()
    search.fill('')
    collapse.click()
    expect(toggle).to_have_attribute('aria-expanded', 'false')
    expect(toggle).to_be_focused()
    expect(collapse).to_have_count(0)
    for name, expected in [('Collapse sidebar', 'true'), ('Expand sidebar', 'false'), ('Collapse sidebar', 'true'), ('Expand sidebar', 'false')]:
        page.keyboard.press('Control+Shift+S')
        expect(sidebar.get_by_role('button', name=name, exact=True)).to_have_attribute('aria-expanded', expected)
    print('PASS sidebar: default rail, hover/focus, separate header collapse, keyboard, destinations and real search')


def check_apple_geometry_and_motion(page):
    '''Read real browser-computed styles; inspect fallback rules without faking support.'''
    support = page.evaluate("""() => CSS.supports('corner-shape', 'squircle') &&
        CSS.supports('border-radius', 'calc(1px * 1.840896415)')""")
    sidebar = page.get_by_role('complementary', name='Clinical ARM sidebar')
    home = sidebar.get_by_role('button', name='Home', exact=True)
    card = page.get_by_role('region', name='Protocol files')
    target = card.get_by_role('button', name='Browse protocol files')
    sample = card.get_by_role('button', name='Try a sample', exact=True)
    open_pipeline = card.get_by_role('button', name='Open pipeline', exact=True)
    specs = [(home, 11), (card, 14), (target, 9), (sample, 7)]
    factor = 1.840896415 if support else 1
    for element, base_radius in specs:
        observed = element.evaluate("el => getComputedStyle(el).borderTopLeftRadius")
        assert re.fullmatch(r'[0-9.]+px', observed), f'Unexpected corner radius: {observed}'
        assert abs(float(observed.removesuffix('px')) - base_radius * factor) < .02, (
            f'Expected {base_radius * factor}px for {element}; got {observed}'
        )
        shape = element.evaluate("el => getComputedStyle(el).getPropertyValue('corner-top-left-shape')")
        if support:
            assert shape in ('squircle', 'superellipse(2)'), f'Unsupported computed squircle shape {shape!r}'
        else:
            assert shape in ('', 'round', 'superellipse(1)'), f'Fallback corner is not round: {shape!r}'

    if support:
        # When Chrome can render the squircle, the separate plain-radius CSS is
        # still checked in its real stylesheet CSSOM. Don't patch CSS.supports,
        # mutate app styles, or claim this ran in a different browser.
        fallback = page.evaluate("""() => {
          const styles = [...document.styleSheets].flatMap(sheet => [...sheet.cssRules]);
          const rules = styles.filter(rule => rule instanceof CSSStyleRule);
          const find = (selector, property) => rules.find(rule => rule.selectorText === selector)?.style.getPropertyValue(property).trim();
          return {
            rowRadius: find('.studio-sidebar .side-row, .studio-sidebar .side-account', 'border-radius'),
            cardRadius: find('.protocol-dropper', 'border-radius'),
            cardBase: find('.protocol-dropper', '--dz-outer-radius'),
            targetRadius: find('.protocol-dropper .dz-target', 'border-radius'),
            targetBase: find('.protocol-dropper', '--dz-target-radius'),
            sampleRadius: find('.protocol-dropper .dz-clear, .protocol-dropper .dz-sample', 'border-radius'),
            sampleBase: find('.protocol-dropper', '--dz-control-radius'),
          };
        }""")
        assert fallback == {
            'rowRadius': '11px', 'cardRadius': 'var(--dz-outer-radius)', 'cardBase': '14px',
            'targetRadius': 'var(--dz-target-radius)', 'targetBase': '9px',
            'sampleRadius': 'var(--dz-control-radius)', 'sampleBase': '7px',
        }, f'Plain round-corner fallback missing or changed: {fallback}'

    # The default test context is reduced-motion. Test ordinary fine-pointer
    # motion on that same real browser, then restore reduced-motion for other tests.
    assert page.evaluate("matchMedia('(hover: hover) and (pointer: fine)').matches")
    page.emulate_media(reduced_motion='no-preference')
    assert page.evaluate("matchMedia('(prefers-reduced-motion: no-preference)').matches")
    try:
        for element in (home, sample):
            element.hover()
            expect(element).to_have_css('transform', 'matrix(1.01, 0, 0, 1.01, 0, 0)')
            expect(element).to_have_css('transition-duration', '0.3s')
            expect(element).to_have_css('transition-timing-function', 'cubic-bezier(0, 0, 0.5, 1)')
        target.hover()
        expect(target).to_have_css('transform', 'none')
        expect(card).to_have_css('transform', 'none')
        rejected = transfer(page, [{'name': 'style-probe.png', 'bytes': 10}])
        try:
            drag(target, rejected, 'drop')
        finally:
            rejected.dispose()
        expect(open_pipeline).to_be_disabled()
        open_pipeline.hover()
        expect(open_pipeline).to_have_css('transform', 'none')
        staged = transfer(page, [{'name': 'style-probe.txt', 'content': 'Synthetic UI style test.'}])
        try:
            drag(target, staged, 'dragenter', 'dragover')
            expect(target).to_have_class(re.compile(r'\bis-over\b'))
            expect(target).to_have_css('transform', 'none')
            expect(card).to_have_css('transform', 'none')
            drag(target, staged, 'drop')
        finally:
            staged.dispose()
        expect(open_pipeline).to_be_enabled()
        open_pipeline.hover()
        expect(open_pipeline).to_have_css('transform', 'matrix(1.01, 0, 0, 1.01, 0, 0)')
        expect(open_pipeline).to_have_css('transition-duration', '0.3s')
        expect(open_pipeline).to_have_css('transition-timing-function', 'cubic-bezier(0, 0, 0.5, 1)')
    finally:
        page.emulate_media(reduced_motion='reduce')
    assert page.evaluate("matchMedia('(prefers-reduced-motion: reduce)').matches")
    for element in (home, sample, open_pipeline, target):
        element.hover()
        expect(element).to_have_css('transform', 'none')
        expect(card).to_have_css('transform', 'none')
    card.get_by_role('button', name='Clear', exact=True).click()
    expect(card.get_by_role('status')).to_have_text('No files yet')
    page.mouse.move(800, 15)
    rendered = 'browser squircle radius + inspected round fallback' if support else 'browser round fallback radius'
    print(f'PASS CSS: {rendered}, exact 1.01 desktop hover + timing, reduced-motion and static drop boundary')


def transfer(page, specs):
    # Specs allow a size instead of transmitting a 25 MiB buffer across the test wire.
    return page.evaluate_handle('''specs => {
      const transfer = new DataTransfer();
      for (const {name, content, bytes} of specs) {
        const blob = content === undefined ? new Uint8Array(bytes) : content;
        transfer.items.add(new File([blob], name, {type:'application/octet-stream'}));
      }
      return transfer;
    }''', specs)


def drag(target, transfer_handle, *events):
    for event in events:
        target.dispatch_event(event, {'dataTransfer': transfer_handle, 'bubbles': True, 'cancelable': True})


def check_dropper(page):
    card = page.get_by_role('region', name='Protocol files')
    target = card.get_by_role('button', name='Browse protocol files')
    summary = card.get_by_role('status')
    outside = page.get_by_role('heading', level=1)
    expect(summary).to_have_text('No files yet')
    good = transfer(page, [
        {'name': 'protocol-a.TXT', 'content': 'Synthetic first protocol.'},
        {'name': 'protocol-b.txt', 'content': 'Synthetic second protocol.'},
    ])
    posts = []
    page.on('request', lambda request: posts.append(request.url) if request.method == 'POST' else None)
    # The outer page can prevent the browser's default file navigation, but it
    # must not create rows, accept files, or activate the drop target.
    drag(outside, good, 'dragenter', 'dragover', 'drop')
    expect(summary).to_have_text('No files yet')
    expect(outside).to_be_visible()
    expect(target).not_to_have_class(re.compile(r'\bis-over\b'))
    drag(target, good, 'dragenter', 'dragover')
    expect(target).to_have_class(re.compile(r'\bis-over\b'))
    expect(target).to_contain_text('2 files')
    drag(target, good, 'dragleave')
    expect(target).not_to_have_class(re.compile(r'\bis-over\b'))
    drag(outside, good, 'drop')
    expect(summary).to_have_text('No files yet')
    # Text selection/URL drags are not desktop files.
    text_drag = page.evaluate_handle("() => {let d = new DataTransfer(); d.setData('text/plain','text'); return d}")
    drag(target, text_drag, 'dragenter', 'dragover', 'drop')
    expect(target).not_to_have_class(re.compile(r'\bis-over\b'))
    expect(summary).to_have_text('No files yet')
    text_drag.dispose()

    invalid = transfer(page, [
        {'name': 'notes.png', 'bytes': 10},
        {'name': 'empty.txt', 'bytes': 0},
        {'name': 'oversized.pdf', 'bytes': 25 * 1024 * 1024 + 1},
    ])
    drag(target, invalid, 'dragenter', 'dragover', 'drop')
    invalid.dispose()
    bad_rows = card.get_by_role('list', name='Staged files')
    expect(bad_rows.get_by_role('listitem')).to_have_count(3)
    for reason in ('Unsupported format', 'empty', 'Too large'):
        expect(bad_rows).to_contain_text(reason)
    expect(card.get_by_role('button', name='Open pipeline')).to_be_disabled()
    card.get_by_role('button', name='Remove empty.txt').click()
    expect(bad_rows.get_by_role('listitem')).to_have_count(2)
    card.get_by_role('button', name='Clear', exact=True).click()
    expect(summary).to_have_text('No files yet')
    # Inject a single local read error (not a network failure). The retry uses
    # the real, restored FileReader, so it verifies recovery without fake timers.
    page.evaluate("""() => {
      const original = FileReader.prototype.readAsArrayBuffer;
      FileReader.prototype.readAsArrayBuffer = function () {
        FileReader.prototype.readAsArrayBuffer = original;
        throw new DOMException('Synthetic test read interruption', 'NotReadableError');
      };
    }""")
    retry_file = transfer(page, [{'name': 'retry.txt', 'content': 'Retry sample.'}])
    drag(target, retry_file, 'drop')
    retry_file.dispose()
    expect(card.get_by_text('Synthetic test read interruption', exact=True)).to_be_visible()
    card.get_by_role('button', name='Retry retry.txt').click()
    expect(summary).to_contain_text('1 of 1 ready')
    card.get_by_role('button', name='Clear', exact=True).click()
    # Keyboard activation opens the actual native file chooser. This path
    # stages locally just like dropping a file: it must not open or POST yet.
    with page.expect_file_chooser() as chooser:
        target.focus()
        target.press('Enter')
    chooser.value.set_files({'name': 'keyboard.txt', 'mimeType': 'text/plain', 'buffer': b'Keyboard staging.'})
    expect(summary).to_contain_text('1 of 1 ready')
    card.get_by_role('button', name='Clear', exact=True).click()
    expect(summary).to_have_text('No files yet')
    drag(target, good, 'dragenter', 'dragover', 'drop')
    good.dispose()
    expect(summary).to_contain_text('2 of 2 ready')
    expect(card.get_by_role('listitem')).to_have_count(2)
    expect(target).not_to_have_class(re.compile(r'\bis-over\b'))
    # A valid batch remains usable alongside a rejected file. Capture the mixed
    # review state, then remove only the rejected row before opening the group.
    extra = transfer(page, [{'name': 'unsupported-image.png', 'bytes': 15}])
    drag(target, extra, 'dragenter', 'drop')
    extra.dispose()
    expect(summary).to_contain_text('2 of 3 ready')
    expect(card.get_by_role('button', name='Open pipeline')).to_be_enabled()
    capture(page, 'staged-files.png')
    card.get_by_role('button', name='Remove unsupported-image.png').click()
    expect(summary).to_contain_text('2 of 2 ready')
    assert not posts, f'Staging sent network data: {posts}'
    card.get_by_role('button', name='Open pipeline', exact=True).click()
    docs = page.locator('.tools')
    expect(docs.get_by_role('button', name='protocol-a.TXT', exact=True)).to_be_visible()
    docs.get_by_role('button', name='protocol-a.TXT', exact=True).click()
    page.get_by_role('menuitemradio', name='protocol-b.txt', exact=True).click()
    expect(docs.get_by_role('button', name='protocol-b.txt', exact=True)).to_be_visible()
    expect(page.locator('.viewer')).to_contain_text('Synthetic second protocol.')
    expect(docs.get_by_role('button', name='Preview only')).to_be_disabled()
    page.locator('.top').get_by_role('button', name='Home', exact=True).click()
    check_pipeline_count(page, 2, 2)
    created = page.locator('.research-projects .record').filter(has=page.get_by_role('button', name='protocol-a', exact=True))
    expect(created.locator('.research-record-files')).to_have_text(re.compile(r'^2\s*files$'))
    card.get_by_role('button', name='Try a sample', exact=True).click()
    expect(docs.get_by_role('button', name='healthcare-parse.pdf', exact=True)).to_be_visible()
    page.locator('.top').get_by_role('button', name='Home', exact=True).click()
    check_pipeline_count(page, 2, 2)
    sample = page.locator('.research-projects .record').filter(has=page.get_by_role('button', name='Healthcare Parse', exact=True))
    expect(sample.locator('.research-record-files')).to_have_text(re.compile(r'^1\s*file$'))
    print('PASS dropper: scoped file drags, rejected files, browse, clear/remove, local staging, grouped pipeline and sample')


def check_mobile(page):
    page.set_viewport_size({'width': 390, 'height': 844})
    page.reload()
    page.evaluate("document.fonts.ready")
    side = page.get_by_role('complementary', name='Clinical ARM sidebar')
    toggle = side.get_by_role('button', name='Expand sidebar')
    expect(toggle).to_have_attribute('aria-expanded', 'false')
    target = page.get_by_role('button', name='Browse protocol files')
    expect(target).to_be_visible()
    assert target.bounding_box()['x'] + target.bounding_box()['width'] <= 391
    check_dashboard(page)
    capture(page, 'overview-mobile.png')
    toggle.click()
    expect(side.get_by_role('searchbox', name='Search pipelines')).to_be_visible()
    side.get_by_role('button', name='Collapse sidebar').click()
    expect(toggle).to_have_attribute('aria-expanded', 'false')
    print('PASS mobile: rail toggles and drop target fits at 390px')


def main():
    with preview() as url, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM'), args=['--no-sandbox'])
        try:
            context = browser.new_context(viewport={'width': 1440, 'height': 920}, reduced_motion='reduce')
            # API docs use a remote Swagger renderer. Navigation below tests
            # the local destination, not the availability of a third-party CDN.
            context.route('**/*', lambda route: route.continue_()
                          if urlsplit(route.request.url).hostname in ('127.0.0.1', None)
                          else route.abort())
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            assert page.request.get(url + '/health').json()['ready'] is False
            page.goto(url)
            page.evaluate("document.fonts.ready")
            assert page.evaluate("getComputedStyle(document.documentElement).fontFamily").startswith('"Atkinson Hyperlegible Next Variable"')
            assert page.evaluate("getComputedStyle(document.querySelector('kbd')).fontFamily").startswith('"Atkinson Hyperlegible Mono Variable"')
            assert page.evaluate("""() => [...document.fonts].some(f => f.family.includes('Atkinson Hyperlegible Next Variable') && f.status === 'loaded')
                && [...document.fonts].some(f => f.family.includes('Atkinson Hyperlegible Mono Variable') && f.status === 'loaded')""")
            expect(page.locator('kbd')).to_have_text('n')
            assert page.locator('h1').evaluate('(e)=>getComputedStyle(e).fontSize') == '34px'
            assert page.locator('h1').evaluate('(e)=>getComputedStyle(e).fontWeight') == '600'
            assert page.locator('.tr.head').evaluate('(e)=>getComputedStyle(e).fontSize') == '14px'
            assert page.locator('.record > button').first.evaluate('(e)=>getComputedStyle(e).fontSize') == '16px'
            print('PASS typography: local Next/Mono fonts loaded, title/metadata/record hierarchy and lowercase shortcut')
            check_dashboard(page)
            check_sidebar(page)
            check_apple_geometry_and_motion(page)
            check_dropper(page)
            check_mobile(page)
            assert not errors, f'Uncaught UI errors: {errors}'
        finally:
            browser.close()


if __name__ == '__main__':
    main()
