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


def check_sidebar(page):
    sidebar = page.get_by_role('complementary', name='Clinical ARM sidebar')
    nav = sidebar.get_by_role('navigation', name='General')
    toggle = sidebar.get_by_role('button', name='Expand sidebar', exact=True)
    expect(toggle).to_have_attribute('aria-expanded', 'false')
    assert sidebar.bounding_box()['width'] < 100
    capture(page, 'sidebar-compact.png')
    toggle.hover()
    expect(sidebar.locator('.side-toggle-icon')).to_have_css('opacity', '1')
    page.mouse.move(700, 50)
    page.keyboard.press('Tab')
    toggle.focus()
    expect(sidebar.locator('.side-toggle-icon')).to_have_css('opacity', '1')
    toggle.press('Enter')
    expect(sidebar.get_by_role('button', name='Collapse sidebar')).to_have_attribute('aria-expanded', 'true')
    expect(nav.get_by_text('General', exact=True)).to_be_visible()
    capture(page, 'sidebar-expanded.png')
    for label in ('Home', 'Usage', 'Documents', 'Models', 'API reference', 'Settings'):
        expect(nav.get_by_role('button', name=label, exact=True)).to_be_visible()
    for label in ('Usage', 'Documents', 'Models', 'Settings'):
        nav.get_by_role('button', name=label, exact=True).click()
        expect(page.get_by_role('dialog', name=label)).to_be_visible()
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
    for name, expected in [('Expand sidebar', 'false'), ('Collapse sidebar', 'true'), ('Expand sidebar', 'false')]:
        page.keyboard.press('Control+Shift+S')
        expect(sidebar.get_by_role('button', name=name, exact=True)).to_have_attribute('aria-expanded', expected)
    print('PASS sidebar: default rail, hover/focus, keyboard, destinations and real search')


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
    docs.get_by_role('button', name='protocol-b.txt', exact=True).click()
    expect(docs.get_by_role('button', name='protocol-b.txt', exact=True)).to_be_visible()
    expect(page.locator('.viewer')).to_contain_text('Synthetic second protocol.')
    expect(docs.get_by_role('button', name='Preview only')).to_be_disabled()
    page.locator('.top').get_by_role('button', name='Home', exact=True).click()
    card.get_by_role('button', name='Try a sample', exact=True).click()
    expect(docs.get_by_role('button', name='healthcare-parse.pdf', exact=True)).to_be_visible()
    print('PASS dropper: scoped file drags, rejected files, browse, clear/remove, local staging, grouped pipeline and sample')


def check_mobile(page):
    page.set_viewport_size({'width': 390, 'height': 844})
    page.reload()
    side = page.get_by_role('complementary', name='Clinical ARM sidebar')
    toggle = side.get_by_role('button', name='Expand sidebar')
    expect(toggle).to_have_attribute('aria-expanded', 'false')
    target = page.get_by_role('button', name='Browse protocol files')
    expect(target).to_be_visible()
    assert target.bounding_box()['x'] + target.bounding_box()['width'] <= 391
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
            check_sidebar(page)
            check_dropper(page)
            check_mobile(page)
            assert not errors, f'Uncaught UI errors: {errors}'
        finally:
            browser.close()


if __name__ == '__main__':
    main()
