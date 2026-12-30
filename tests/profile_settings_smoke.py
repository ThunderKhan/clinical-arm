"""Verify profile, local avatar, workspace preferences and Ctrl+K on real Studio."""
import base64
import os
import re
from playwright.sync_api import expect, sync_playwright
from frontend_refinement_smoke import capture, preview


def main():
    with preview() as url, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM'), args=['--no-sandbox'])
        context = browser.new_context(viewport={'width': 1440, 'height': 920}, reduced_motion='reduce')
        errors = []
        page = context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(url)
        side = page.get_by_role('complementary', name='Clinical ARM sidebar')
        side.get_by_role('button', name='Settings', exact=True).click()
        settings = page.get_by_role('dialog', name='Settings', exact=True)
        expect(settings.get_by_role('textbox', name='First name', exact=True)).to_have_value('Research')
        expect(settings.get_by_role('img', name='Profile avatar preview')).to_be_visible()
        expect(settings.get_by_role('button',name='Save settings',exact=True)).to_be_in_viewport(ratio=0.9)
        capture(page, 'clinical-arm-profile-settings.png')
        settings.get_by_role('textbox', name='First name', exact=True).fill('Ada')
        settings.get_by_role('textbox', name='Last name (optional)').fill('Researcher')
        file = settings.locator('input[type=file]')
        file.set_input_files({'name':'invalid.svg','mimeType':'image/svg+xml','buffer':b'<svg/>'})
        expect(settings.get_by_role('alert')).to_contain_text('Choose a PNG')
        data = page.evaluate("""() => { const c=document.createElement('canvas'); c.width=c.height=20; const ctx=c.getContext('2d'); ctx.fillStyle='#244579'; ctx.fillRect(0,0,20,20); return c.toDataURL('image/png').split(',')[1] }""")
        file.set_input_files({'name':'synthetic-avatar.png','mimeType':'image/png','buffer':base64.b64decode(data)})
        expect(settings.get_by_role('button',name='Reset avatar')).to_be_visible()
        expect(settings.get_by_role('img',name='Profile avatar preview')).to_have_attribute('src', re.compile(r'^data:image/png;base64,'))
        settings.get_by_role('button',name='Default model for new pipelines').click()
        page.get_by_role('menuitemradio', name='Qwen2.5-0.5B').click()
        settings.get_by_role('switch',name='Show missing fields').uncheck()
        settings.get_by_role('button',name='Save settings',exact=True).click()
        expect(side.get_by_role('button',name='Ada Researcher Workspace')).to_be_visible()
        expect(side.locator('.side-avatar')).to_have_attribute('src', re.compile(r'^data:image/png;base64,'))
        page.reload(wait_until='networkidle')
        expect(side.get_by_role('button',name='Ada Researcher Workspace')).to_be_visible()
        expect(side.locator('.side-avatar')).to_have_attribute('src', re.compile(r'^data:image/png;base64,'))
        side.get_by_role('button',name='Settings',exact=True).click()
        settings = page.get_by_role('dialog',name='Settings',exact=True)
        expect(settings.get_by_role('button',name='Default model for new pipelines')).to_contain_text('Qwen2.5-0.5B')
        expect(settings.get_by_role('switch',name='Show missing fields')).not_to_be_checked()
        settings.get_by_role('button',name='Reset avatar').click()
        settings.get_by_role('button',name='Save settings',exact=True).click()
        expect(side.locator('.side-avatar')).to_have_attribute('src','/workspace-avatar.svg')
        page.get_by_role('button',name='Healthcare Parse',exact=True).click()
        expect(page.get_by_role('navigation',name='Pipeline breadcrumb')).to_be_visible()
        page.keyboard.press('Control+k')
        expect(page.get_by_role('searchbox',name='Search overview pipelines')).to_be_focused()
        expect(page.get_by_role('heading',name='Research overview')).to_be_visible()
        assert not errors, errors
        browser.close()
        print('PASS profile, validated local avatar/reset, local browser persistence, workspace preferences, Ctrl+K from workbench')


if __name__ == '__main__':
    main()
