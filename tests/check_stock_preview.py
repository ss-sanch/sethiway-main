"""Check a standalone sample without using a real account or a data provider.

Run python tests/check_stock_preview.py /path/to/chromium preview.html /path/to/axe.min.js
Requires Python Playwright and a local copy of axe-core (checked with 4.14.1).
"""
from argparse import ArgumentParser
from pathlib import Path

from playwright.sync_api import sync_playwright


PANES = {
    'overview': '#ss-charts',
    'key-metrics': '#ss-fin table',
    'valuation': '#ss-val input',
    'competitors': '#ss-study .ss-profile',
    'ownership': '#ss-holders tbody tr',
    'research': '#ss-research .ss-card',
}
AUDIT = """async () => {
    const options = {runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa']}};
    const result = await axe.run(document.querySelector('#dashboard'), options);
    return result.violations.map(v => [v.id, v.nodes.length, v.nodes[0].target]);
}"""


def check(browser, sample, axe, width, theme):
    problems = []
    page = browser.new_page(viewport={'width': width, 'height': 920},
                            has_touch=width < 768, is_mobile=width < 768,
                            color_scheme=theme, service_workers='block')
    page.set_default_timeout(15000)
    page.on('pageerror', lambda err: problems.append(str(err)))
    page.route('**/*', lambda route: route.continue_() if route.request.url == sample else route.abort())
    page.goto(sample)
    page.wait_for_function("window.__sethiStockLastAnalysisReady?.ticker === 'MSFT'")
    page.add_script_tag(content=axe)
    for pane, selector in PANES.items():
        link = page.locator(f'.site-header__link[data-stock-page="{pane}"]')
        link.evaluate('element => element.click()')
        page.locator(selector).first.wait_for(state='visible')
        page.wait_for_function("document.documentElement.scrollWidth <= innerWidth")
        if page.evaluate('document.documentElement.dataset.theme') != theme:
            problems.append([pane, 'unexpected theme'])
        for issue in page.evaluate(AUDIT):
            problems.append([pane, *issue])
    page.close()
    print(width, theme, problems or 'Six dashboard sections passed', flush=True)
    return problems


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ('chromium', 'sample', 'axe'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    sample = args.sample.resolve().as_uri()
    axe = args.axe.read_text(encoding='utf-8')
    with sync_playwright() as engine:
        browser = engine.chromium.launch(executable_path=str(args.chromium.resolve()))
        results = [check(browser, sample, axe, width, theme)
                   for width in (390, 1440) for theme in ('light', 'dark')]
        browser.close()
    return int(any(results))


if __name__ == '__main__':
    raise SystemExit(main())
