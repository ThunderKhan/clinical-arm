"""Local history opt-in, restore, export, clear and opt-out (synthetic result only)."""
import json
import os
import re
from playwright.sync_api import expect, sync_playwright
from frontend_refinement_smoke import capture, preview
from workbench_refinement_smoke import synthetic_runs, open_sample, download_bytes


def main():
    with preview() as url, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM'), args=['--no-sandbox'])
        context = browser.new_context(viewport={'width': 1440, 'height': 920}, accept_downloads=True, reduced_motion='reduce')
        page = context.new_page()
        health = page.request.get(url + '/health').json()
        assert not health['ready']
        runs = {'v3': synthetic_runs(health)['v3']}
        total = len(health['fields'])
        events = [{'event':'start','total':total,'pages':2}]
        events += [{'event':'field','variant':'v3','field':field,'result':runs['v3']['details'][field]} for field in health['fields']]
        events += [{'event':'complete','pages':2,'runs':runs}]
        context.route(url+'/health', lambda route: route.fulfill(json={**health,'ready': True}))
        context.route(url+'/extract?stream=true', lambda route: route.fulfill(status=200, content_type='application/x-ndjson',body=''.join(json.dumps(x)+'\n' for x in events)))
        page.goto(url)
        side = page.get_by_role('complementary',name='Clinical ARM sidebar')

        def settings():
            side.get_by_role('button',name='Settings',exact=True).click()
            return page.get_by_role('dialog',name='Settings',exact=True)

        def usage():
            side.get_by_role('button',name='Usage',exact=True).click()
            return page.get_by_role('dialog',name='Usage',exact=True)

        s = settings()
        switch = s.get_by_role('switch',name='Save run history on this browser')
        expect(switch).not_to_be_checked()
        switch.check()
        capture(page,'clinical-arm-history-optin.png')
        s.get_by_role('button',name='Save settings',exact=True).click()
        open_sample(page)
        page.get_by_role('button',name='Run',exact=True).click()
        expect(page.get_by_text('Extraction complete',exact=True)).to_be_visible()
        u = usage()
        expect(u).to_contain_text('1 completed run · saved on this browser')
        capture(page,'clinical-arm-saved-run-history.png')
        # Discard all React state and confirm the identical JSON is restored from local storage.
        page.reload(wait_until='networkidle')
        u = usage()
        expect(u).to_contain_text('1 completed run · saved on this browser')
        _, data = download_bytes(page, u.get_by_role('button',name=re.compile(r'^healthcare-parse\.pdf')))
        assert json.loads(data) == runs
        rows = page.evaluate("""async () => {const db=await new Promise((resolve,reject)=>{const r=indexedDB.open('clinical-arm-run-history-v1',1);r.onsuccess=()=>resolve(r.result);r.onerror=reject}); let entries=await new Promise((resolve,reject)=>{const t=db.transaction('runs','readonly').objectStore('runs').getAll();t.onsuccess=()=>resolve(t.result);t.onerror=reject}); db.close();return entries.map(x=>Object.keys(x).sort())}""")
        assert rows == [['id','mode','name','runs','time']], rows
        u.get_by_role('button',name='Clear run history',exact=True).click()
        expect(u).to_contain_text('This does not remove results in open pipelines.')
        capture(page,'clinical-arm-clear-history.png')
        u.get_by_role('button',name='Cancel',exact=True).click()
        expect(u).to_contain_text('1 completed run')
        u.get_by_role('button',name='Clear run history',exact=True).click()
        u.get_by_role('button',name='Clear history',exact=True).click()
        expect(u).to_contain_text('No completed runs yet')
        page.reload(wait_until='networkidle')
        u = usage()
        expect(u).to_contain_text('No completed runs yet')
        u.get_by_role('button',name='Close',exact=True).click()
        s = settings()
        s.get_by_role('switch',name='Save run history on this browser').uncheck()
        expect(s).to_contain_text('Saving will remove previously saved runs')
        s.get_by_role('button',name='Save settings',exact=True).click()
        page.reload(wait_until='networkidle')
        s = settings()
        expect(s.get_by_role('switch',name='Save run history on this browser')).not_to_be_checked()
        browser.close()
        print('PASS opt-in local history; synthetic result restored byte-equivalent, no document bytes saved; clear cancellation and confirmation, restart and opt-out')


if __name__ == '__main__':
    main()
