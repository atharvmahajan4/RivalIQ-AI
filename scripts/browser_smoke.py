"""Local browser smoke against a running app with signup enabled; creates a test account."""
import os, uuid
from playwright.sync_api import sync_playwright
base=os.getenv('SMOKE_URL','http://127.0.0.1:8000')
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':900})
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(base,timeout=15000)
    page.locator('#authEmail').fill(uuid.uuid4().hex+'@example.invalid')
    page.locator('#authPassword').fill('local-smoke-password-123')
    page.locator('#signupButton').click()
    page.locator('#authGate').wait_for(state='hidden',timeout=15000)
    for route in ['research','history','system','watch']:
        page.goto(base+'/#'+route)
        page.locator('#'+route).wait_for(state='visible',timeout=10000)
    page.locator('#logoutButton').click()
    page.locator('#authGate').wait_for(state='visible',timeout=10000)
    assert not errors,errors
    browser.close()
print('Browser smoke passed: signup, navigation, logout; no live provider calls.')
