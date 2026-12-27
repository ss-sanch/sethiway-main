"""Build the public review copy only. Never deploy this output to production."""
from pathlib import Path
import shutil
import re

out = Path('review-dist')
out.mkdir(exist_ok=True)
for file in Path('.').iterdir():
    if not file.is_file() or file.suffix not in {'.html','.js','.css','.png','.jpg','.svg','.ico','.webp'}:
        continue
    if file.suffix != '.html':
        shutil.copyfile(file, out / file.name)
        continue
    if file.stem not in {"index","account","sethistock","sethimacro","sethiportfolio","sethiquant","sethigames","privacy","terms","404"}:
        continue
    html = file.read_text()
    html = re.sub(r'<input[^>]+name="access_key"[^>]*>', '', html)
    html = html.replace('https://api.web3forms.com/submit', '#')
    html = html.replace('<head>', """<head>
<script>
document.addEventListener('submit', event => {
    if (event.target.querySelector('input[type=email], input[type=password]')) {
        event.preventDefault();
        event.stopImmediatePropagation();
        alert('Account and feedback submissions are disabled in this preview.');
    }
}, true);
const reviewFetch = window.fetch.bind(window);
window.fetch = (url, options) => String(url).includes('/telemetry/')
    ? Promise.resolve(new Response('{}')) : reviewFetch(url, options);
</script>""")
    html = html.replace('</head>', '<meta name="robots" content="noindex,nofollow,noarchive"></head>')
    html = html.replace('<title>', '<title>Preview · ')
    html = re.sub(r'href="(?:sethiportfolio-)?admin.html[^"]*"', 'href="account.html"', html)
    if file.name == 'account.html':
        html = re.sub(r'src="sethiway-members.js[^"]*"', 'src="home-demo.js"', html)
        html = html.replace('<time id="today"></time>', '<time id="today"></time> <small>· Preview with sample data</small>')
    if file.name == 'index.html':
        html = html.replace("if (window.location.hash === '#owner-tools') openAdminModal();", "")
        html = html.replace('>Sign In</a>', '>Try Home</a>')
    (out / file.name).write_text(html)
shutil.copyfile('review/home-demo.js', out / 'home-demo.js')
(out/'robots.txt').write_text('User-agent: *\nDisallow: /\n')
