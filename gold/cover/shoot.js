// node cover/shoot.js -> output/cover_16x9.jpg, output/cover_3x4.jpg
const { chromium } = require('playwright');
const http = require('http'), fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..');
const T = { '.html': 'text/html', '.otf': 'font/otf', '.ttf': 'font/ttf', '.png': 'image/png' };
const server = http.createServer((q, r) => { const p = path.join(ROOT, decodeURIComponent(q.url.split('?')[0]));
  if (!p.startsWith(ROOT) || !fs.existsSync(p)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'Content-Type': T[path.extname(p)] || 'application/octet-stream' }); fs.createReadStream(p).pipe(r); });
server.listen(0, '127.0.0.1', async () => {
  const port = server.address().port, browser = await chromium.launch();
  for (const [k, w, h] of [['16x9', 1920, 1080], ['3x4', 1080, 1440]]) {
    const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
    await page.goto(`http://127.0.0.1:${port}/cover/cover.html?k=${k}`);
    await page.waitForFunction('window.READY === true');
    await page.screenshot({ path: path.join(ROOT, 'output', `cover_${k}.png`) });
    await page.close();
  }
  await browser.close(); server.close();
});
