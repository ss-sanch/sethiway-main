"""Offline check of the homepage shortcut with simulated ownership responses."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import sys
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=sys.argv[1],args=['--no-sandbox'])
    page = browser.new_page()
    page.route('**/*',lambda r:r.abort())
    page.set_content(Path('index.html').read_text().split('<script>\n    const commandPalette')[0])
    page.add_script_tag(content=Path('sethiway-members.js').read_text().replace('    notify();\n    if (readStorage(sessionKey))', '''
    connect = async () => ({rpc:()=>new Promise(resolve=>window.reply=resolve)});
    window.switchTo = id => {session = id ? {user:{id}} : null;notify()};
    notify();
    if (readStorage(sessionKey))'''))
    link = page.locator('[data-owner-dashboard]')
    assert link.count() == 0
    page.evaluate("switchTo('owner')")
    page.evaluate("reply({data:true})")
    assert link.count()==1 and link.get_attribute('href')=='admin.html'
    page.evaluate("switchTo('member')")
    page.evaluate("reply({data:false})")
    assert link.count()==0
    page.evaluate("switchTo('owner')")
    page.evaluate("switchTo(null);reply({data:true})")
    assert link.count()==0
    browser.close()
    print('Guest, owner, member and delayed response after sign-out passed')
