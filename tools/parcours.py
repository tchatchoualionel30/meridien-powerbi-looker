"""Vérifier l'interface locale ou publiée avec Playwright pour Python et Google Chrome."""
import argparse
import csv
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parents[1]


def exercise(page, width, dest, url):
    errors=[]
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(6500)
    page.goto(url, wait_until='domcontentloaded', timeout=30000)
    def snap(name):
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth+1'),name
        page.screenshot(path=str(dest/f'{name}-{width}.png'))
    def show(s):
        return ' '.join(page.locator(s).first.inner_text().split())
    def numbers():
        return [' '.join(x.split()) for x in page.locator('.num').all_inner_texts()]
    def click(s):
        page.locator(s).first.click()
    def choose(s,v):
        page.locator(s).select_option(v)
    def download():
        with page.expect_download() as e: click('button[onclick="download()"]')
        with e.value.path().open(encoding='utf-8-sig', newline='') as f:
            return list(csv.reader(f, delimiter=';'))
    assert numbers()==['9 325 141,98 £','19 140','523,35 £','6,91 %'],numbers()
    snap('ventes')
    assert len(download())==39
    click('button[aria-label="Page suivante"]')
    assert 'Page 2' in show('.pager')
    click('.story button')
    assert show('#naive')=='925,90 £'
    click('dialog .choice button:nth-child(2)')
    assert show('#naive')=='520,56 £'
    click('dialog .choice button:nth-child(3)')
    assert show('#naive')=='1 016,80 £'
    click('dialog .dark')
    assert 'DIVIDE' in show('dialog') and 'NULLIF' in show('dialog')
    click('.close')
    choose('#market','France')
    choose('#month','2011-11')
    assert numbers()[:3]==['30 697,51 £','64','496,23 £']
    click('.choice button:nth-child(2)')
    click('g.hover[aria-label^="janvier"]')
    choose('#market','Japan')
    assert numbers()==['-109,80 £','0','—','—'],numbers()
    choose('#market','Brazil')
    assert numbers()==['—']*4
    click('[data-t="retail"]')
    assert numbers()==['101,38','102,39','-0,98 %','-1,01']
    snap('retail')
    assert len(download())==8
    click('g.hover[aria-label^="décembre"]')
    assert numbers()[:3]==['132,70','131,60','+0,84 %']
    choose('#sector','Total du détail')
    assert numbers()[:3]==['124,00','119,60','+3,68 %']
    choose('#year','2021')
    assert numbers()[1:]==['—']*3
    click('.story button')
    click('dialog .dark')
    assert 'EDATE' in show('dialog')
    click('dialog .dark')
    assert page.locator('#metric').input_value()=='previous'
    assert len(download())==529
    click('button[onclick="go(\'audit\')"]')
    assert numbers()==['9','872','3 648','0']
    assert len(download())==3649
    choose('#mode','empty')
    assert len(download())==413
    for kind in ['basket','sign','add']:
        choose('#fault',kind)
        n=int(show('#fail'))
        assert n>0
        data=download()
        assert len(data)==n+1 and all(r[6]=='Écart' for r in data[1:])
        if kind=='basket':
            assert n==13
            snap('ecart')
        if kind=='add': assert n==66
        print(width,kind,n,flush=True)
    click('tbody .link')
    assert 'LookML' in show('dialog')
    click('.close')
    click('.auditbar .btn')
    assert show('#fail')=='0'
    click('#guide')
    click('dialog .btn')
    assert show('#naive')=='925,90 £'
    page.reload()
    assert numbers()[2]=='523,35 £'
    assert not errors,errors
    print(width,'px · ventes, retail, navigation, erreurs, DAX, LookML et exports vérifiés',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',default=(BASE/'docs/index.html').as_uri())
    parser.add_argument('--sortie',type=Path,required=True)
    opt=parser.parse_args()
    opt.sortie.mkdir(exist_ok=True,parents=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',headless=True)
        for width,height in [(1440,1010),(390,844)]:
            p=browser.new_page(viewport=dict(width=width,height=height),device_scale_factor=1.25 if width>500 else 1)
            exercise(p,width,opt.sortie,opt.url)
            p.close()
        browser.close()


if __name__=='__main__':
    main()
