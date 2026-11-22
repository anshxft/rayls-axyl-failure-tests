// Renders each #id of a figure page to ../fig_r_<id>.png at 2x. Usage: node shoot_figs.js <page.html> id...
const PWC = process.env.PWC || 'C:/Users/alanl/AppData/Local/npm-cache/_npx/e41f203b7505f1fb/node_modules/playwright-core';
const { chromium } = require(PWC);
const path = require('path');
(async () => {
  const [page, ...ids] = process.argv.slice(2);
  const b = await chromium.launch({ channel: 'msedge', headless: true });
  const p = await b.newPage({ viewport: { width: 1200, height: 800 }, deviceScaleFactor: 2 });
  for (const id of ids) {
    await p.goto('file:///' + path.resolve(page).split(path.sep).join('/') + `?${id}#${id}`);
    await p.waitForTimeout(1200);
    await p.locator('#' + id).screenshot({ path: path.resolve(`fig_r_${id}.png`) });
    console.log('fig_r_' + id + '.png');
  }
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
