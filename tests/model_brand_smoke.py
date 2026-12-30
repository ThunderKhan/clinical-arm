"""Verify the real local model marks in model selectors and cards."""
import os
from playwright.sync_api import expect, sync_playwright
from frontend_refinement_smoke import capture, preview


def mark(scope, key):
    item = scope.locator(f'[data-model-mark="{key}"]').first
    expect(item).to_be_visible()
    expect(item.locator('img')).to_have_count(2 if key == 'both' else 1)
    assert item.locator('img').evaluate_all('imgs => imgs.every(i => i.complete && i.naturalWidth > 0)')


def main():
    with preview() as url, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM'), args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': 1440, 'height': 920}, reduced_motion='reduce')
        external, errors = [], []
        page.on('request', lambda request: external.append(request.url) if request.url.startswith('http') and not request.url.startswith(url) else None)
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(url, wait_until='networkidle')
        drop = page.locator('.dz-model .drop')
        mark(drop, 'v3')
        drop.get_by_role('button', name='Clinical ARM v3', exact=True).click()
        menu = drop.locator('.menu')
        for key, name in [('v3','Clinical ARM v3'), ('base','Qwen2.5-0.5B'), ('both','Compare both')]:
            mark(menu.get_by_role('button', name=name, exact=True), key)
        capture(page, 'clinical-arm-model-dropdown.png')
        menu.get_by_role('button', name='Qwen2.5-0.5B', exact=True).click()
        mark(drop, 'base')
        side = page.get_by_role('complementary',name='Clinical ARM sidebar')
        side.get_by_role('button',name='Models',exact=True).click()
        models = page.get_by_role('dialog',name='Models',exact=True)
        for key, name in [('v3','Clinical ARM v3'), ('base','Qwen2.5-0.5B'), ('both','Compare both')]:
            mark(models.get_by_role('button',name=name,exact=True),key)
        mark(models.locator('.studio-model-card'),'base')
        capture(page, 'clinical-arm-models-dialog.png')
        models.get_by_role('button',name='Clinical ARM v3',exact=True).click()
        page.get_by_role('button',name='Healthcare Parse',exact=True).click()
        config = page.get_by_role('region',name='Configure extraction')
        mark(config.locator('.cp-model-option').filter(has=page.get_by_role('radio',name='Qwen2.5-0.5B')), 'base')
        mark(config.locator('.cp-model-option').filter(has=page.get_by_role('radio',name='Clinical ARM v3')), 'v3')
        capture(page, 'clinical-arm-model-configure.png')
        assert not external and not errors, (external, errors)
        browser.close()
        print('PASS official local Qwen and ARM marks, dropdown options, compare pair, models dialog and configuration')


if __name__ == '__main__':
    main()
