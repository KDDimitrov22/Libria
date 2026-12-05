// Run against the disposable server from mobile/tool/test_server.py.
const assert = require('node:assert/strict');
const { chromium } = require('playwright-core');

async function main() {
  const [port, cover] = process.argv.slice(2);
  assert(/^\d+$/.test(port) && cover, 'Supply the fixture port and Hobbit front-cover path.');
  const base = 'http://127.0.0.1:' + port;
  const browser = await chromium.launch({ channel: 'msedge' });
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(base + '/auth/register');
    const password = 'browser-fixture-password';
    await page.locator('#username').fill('browserreader');
    await page.locator('#email').fill('browser@example.org');
    await page.locator('#password').fill(password);
    await page.locator('#confirm_password').fill(password);
    await page.locator('#submit').click();
    await page.locator('form[action$="/logout"] button').click();
    await page.goto(base + '/auth/login');
    await page.locator('#email').fill('browser@example.org');
    await page.locator('#password').fill(password);
    await page.locator('#submit').click();
    await page.goto(base + '/books');
    await page.locator('[name=q]').fill('Hobbit');
    await page.getByRole('button', {name: 'Apply'}).click();
    await page.locator('h2 a', {hasText: 'The Hobbit'}).click();
    await page.getByRole('button', {name: 'Add to favourites'}).click();
    await page.getByRole('button', {name: 'Remove from favourites'}).waitFor();
    await page.locator('[name=status]').selectOption('read');
    await page.getByRole('button', {name: 'Save status'}).click();
    assert.equal(await page.locator('[name=status]').inputValue(), 'read');
    await page.getByRole('link', {name:'Log pages, review or share this edition'}).click();
    await page.getByLabel('Pages in this edition').fill('240');
    await page.getByLabel('Current position').fill('50');
    await page.getByRole('button',{name:'Save progress'}).click();
    await page.getByText('Current page: 50 of 240').waitFor();
    assert.match(await page.locator('.journal-level').innerText(), /110 lifetime XP/);
    await page.getByRole('link',{name:'Achievements'}).click();
    await page.getByRole('heading',{name:/First Chapter/}).waitFor();
    await page.goto(base + '/recommendations');
    await page.getByText('The Two Towers', {exact: true}).first().waitFor();
    await page.goto(base + '/recognition');
    await page.getByRole('button', {name: 'Find book'}).click();
    assert.match(await page.locator('#scan-status').textContent(), /Choose one/);
    await page.locator('[name=cover]').setInputFiles(cover);
    await page.getByRole('button', {name: 'Find book'}).click({timeout: 180000});
    const edition = page.locator('form').filter({hasText: 'ISBN 0345272579'});
    await edition.getByRole('button', {name: 'Confirm this edition'}).click({timeout: 180000});
    assert.equal(await page.locator('h1').innerText(), 'The Hobbit');
    assert.deepEqual(errors, []);
    console.log('Edge reader workflow passed, including live cover upload and confirmation.');
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
