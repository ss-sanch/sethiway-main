from playwright.sync_api import sync_playwright
from pathlib import Path
import sys
if __name__ == '__main__':
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path=sys.argv[1],args=['--no-sandbox'])
  page=b.new_page(color_scheme='light')
  page.set_default_timeout(2700)
  def stub(route):
   url=route.request.url
   path=url.split('/')[-1].split('?')[0]
   if not url.startswith('https://offline.test/') or not Path(path).is_file():return route.abort()
   if path=='sethiway-members.js':return route.fulfill(content_type='application/javascript',body=Path('tests/home-member.js').read_text())
   route.fulfill(path=path)
  page.route('**/*',stub)
  for name in ('account','index','sethistock','sethimacro','sethiportfolio','sethiquant','sethigames'):
   page.goto('https://offline.test/'+name+'.html',wait_until='domcontentloaded')
   page.locator('#sw-appearance').wait_for()
   def mode(value):
    page.click('#sw-appearance')
    page.click('#sw-modes [value='+value+']')
   if name=='account':
    page.fill('#workspace-ticker','ABC')
    mode('dark')
    assert page.input_value('#workspace-ticker')=='ABC'
    page.screenshot(path='/tmp/night.png',full_page=True)
    page.reload()
    assert page.evaluate("document.documentElement.dataset.theme")=='dark'
    mode('match')
    page.emulate_media(color_scheme='dark')
    page.wait_for_function("document.documentElement.dataset.theme==='dark'")
    page.emulate_media(color_scheme='light')
    page.wait_for_function("document.documentElement.dataset.theme==='light'")
   mode('dark')
   for width in [1440,1280,1150,1024,768,640,390,320]:
    page.set_viewport_size({'width':width,'height':900})
    page.wait_for_timeout(50)
    problem=page.evaluate("""()=>{
    const row=document.querySelector('.site-header__row');
    let last=0;
    return [...row.children].filter(e=>!e.hasAttribute('popover')&&e.offsetWidth).map(e=>{
      let r=e.getBoundingClientRect(),bad=r.left<last-1||r.right>innerWidth+1||e.scrollWidth>e.clientWidth+1;
      last=r.right;return bad?e.className:null
    }).filter(Boolean)
    }""")
    if name!='account' or width>590: assert not problem,(name,width,problem)
    if width==320:
     mode('light')
     assert page.evaluate("document.documentElement.dataset.theme")=='light'
   print(name,'controls OK')
