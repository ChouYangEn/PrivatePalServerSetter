// 重新產生 palsetter/assets 與 docs/img 的 banner.png、download.png（改了 scene.html 或 icons/ 才需要）：
//   node packaging/art/make_art.js        需要 Playwright、Chromium 與 ImageMagick
const fs = require('fs'), path = require('path'), zlib = require('zlib');
const { execFileSync } = require('child_process');
const { chromium } = require('playwright');
const here = __dirname, assets = path.join(here, '../../palsetter/assets'), docs = path.join(here, '../../docs/img');
const small = f => execFileSync('convert', [f, '-dither', 'FloydSteinberg', '-colors', '256', 'PNG8:' + f]);   // 檔案小三分之二
const BG = '#0d141d', SIZE = 120;

(async () => {
  const browser = await chromium.launch();
  const scene = 'file://' + path.join(here, 'scene.html');
  for (const scale of [1, 1.25, 1.5, 2, 3]) {          // 對應 Windows 的顯示縮放
    const page = await browser.newPage({ viewport: { width: 1000, height: 232 }, deviceScaleFactor: scale });
    await page.goto(scene);
    await page.evaluate(([s, bg]) => draw(1000, 232, s, { focus: .77, shade: .74, fade: bg }), [scale, BG]);
    await page.screenshot({ path: path.join(assets, `hero-${scale * 100}.png`), clip: { x: 0, y: 0, width: 1000, height: 232 } });
    small(path.join(assets, `hero-${scale * 100}.png`));
    await page.close();
  }
  const page = await browser.newPage({ viewport: { width: 1280, height: 400 }, deviceScaleFactor: 2 });
  await page.goto(scene);
  await page.evaluate(() => {
    draw(1280, 400, 2, { focus: .75, shade: .7 });
    document.body.insertAdjacentHTML('beforeend', `<div style="position:absolute;left:64px;top:62px;color:#fff;font-family:'Noto Sans CJK TC','Noto Sans TC',sans-serif">
      <div style="font:600 15px 'Segoe UI','Noto Sans',sans-serif;letter-spacing:.28em;color:#7fe6d6">PRIVATE PALWORLD SERVER</div>
      <div style="font-size:58px;font-weight:800;margin:10px 0 14px;letter-spacing:.02em">帕魯私人伺服器</div>
      <div style="font-size:21px;line-height:1.6;color:#d3e2ea">用自己的電腦開服，朋友一起玩。<br>安裝、開服、設定、備份，都在同一個視窗。</div></div>`);
  });
  await page.screenshot({ path: path.join(docs, 'banner.png') });
  small(path.join(docs, 'banner.png'));
  await page.setContent(`<body style="margin:0;background:transparent"><div id="b" style="display:inline-flex;align-items:center;gap:14px;padding:16px 34px;border-radius:14px;
    background:linear-gradient(#5ff0a0,#2fbf77);color:#052413;font:700 22px 'Noto Sans CJK TC','Noto Sans TC',sans-serif">
    ${fs.readFileSync(path.join(here, 'icons/download.svg'), 'utf8')} 下載 Windows 安裝檔</div>`);
  await page.locator('#b').screenshot({ path: path.join(docs, 'download.png'), omitBackground: true });
  // 圖示存成透明度（SIZE x SIZE，zlib＋base64），顏色與大小由 theme.py 決定
  const icons = {};
  for (const f of fs.readdirSync(path.join(here, 'icons')).filter(f => f.endsWith('.svg')).sort()) {
    const svg = fs.readFileSync(path.join(here, 'icons', f), 'utf8').replace(/<!--.*?-->/s, '').replace(/currentColor/g, '#fff')
      .replace('width="24"', `width="${SIZE}"`).replace('height="24"', `height="${SIZE}"`);
    const alpha = await page.evaluate(async ([svg, n]) => {
      const img = new Image(); img.src = 'data:image/svg+xml;base64,' + btoa(svg); await img.decode();
      const c = new OffscreenCanvas(n, n), g = c.getContext('2d'); g.drawImage(img, 0, 0, n, n);
      return Array.from(g.getImageData(0, 0, n, n).data.filter((_, i) => i % 4 === 3));
    }, [svg, SIZE]);
    icons[f.slice(0, -4)] = zlib.deflateSync(Buffer.from(alpha), { level: 9 }).toString('base64');
  }
  fs.writeFileSync(path.join(assets, 'icons.json'), JSON.stringify({ size: SIZE, icons }, null, 0).replace(/","/g, '",\n"') + '\n');
  await browser.close();
})();
