// Browser checks for Sabah Grid Atlas. Usage:
//   python3 -m http.server 8000 &   (from the repo root)
//   node tests/browser_checks.js http://localhost:8000/ [screenshot-dir]
// Needs Playwright (require('playwright')). Map tiles are stubbed; this does NOT test real OSM tile loading.
const { chromium } = require('playwright');
const fs=require('fs');
const zlib = require('zlib');
// Flat grey 256x256 PNG used to stub map tiles so the test never hits the OSM tile servers.
function stubPng(){ const w=256,h=256,row=Buffer.concat([Buffer.from([0]),Buffer.alloc(w*3)]); for(let i=0;i<w;i++){row[1+i*3]=232;row[2+i*3]=236;row[3+i*3]=240;}
  const raw=Buffer.concat(Array(h).fill(row)); const crcT=[...Array(256)].map((_,n)=>{let c=n;for(let k=0;k<8;k++)c=c&1?0xedb88320^(c>>>1):c>>>1;return c>>>0;});
  const crc=b=>{let c=~0;for(const x of b)c=crcT[(c^x)&255]^(c>>>8);return(~c)>>>0;};
  const chunk=(t,d)=>{const l=Buffer.alloc(4);l.writeUInt32BE(d.length);const td=Buffer.concat([Buffer.from(t),d]);const c=Buffer.alloc(4);c.writeUInt32BE(crc(td));return Buffer.concat([l,td,c]);};
  const ihdr=Buffer.alloc(13);ihdr.writeUInt32BE(w,0);ihdr.writeUInt32BE(h,4);ihdr[8]=8;ihdr[9]=2;
  return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',ihdr),chunk('IDAT',zlib.deflateSync(raw)),chunk('IEND',Buffer.alloc(0))]); }
const png = stubPng();
const BASE = process.argv[2];
const SHOTS = process.argv[3] || 'shots2';
fs.mkdirSync(SHOTS,{recursive:true});
(async()=>{
 let b = null; const out=[];            // browser handle lives outside try so finally can always close it
 try {
 const cur = await (await fetch(BASE+'data/curated_overlays.json')).json();
 const plottedPer = {}; cur.records.forEach(r=>{ if(r.osm_ref||r.geometry) plottedPer[r.layer]=(plottedPer[r.layer]||0)+1; });
 b = await chromium.launch();
 const ok=(n,c,x='')=>out.push((c?'PASS ':'FAIL ')+n+(x?' '+x:''));
 for (const [label,vp] of [['desktop',{width:1280,height:800}],['mobile',{width:375,height:740}]]) {
  const ctx = await b.newContext({viewport:vp, deviceScaleFactor: 1});
  const page = await ctx.newPage();
  const errs=[], bad=[], tileHdrs=[]; let tiles=0;
  page.on('console', m=>{ if(['error','warning'].includes(m.type())) errs.push(m.text()); });
  page.on('pageerror', e=>errs.push('PAGEERROR '+e.message));
  page.on('requestfailed', r=>{ if(/ERR_ABORTED/.test(r.failure().errorText) && /tile.openstreetmap/.test(r.url())) return; bad.push('FAILED '+r.failure().errorText+' '+r.url()); });
  page.on('response', r=>{ if(r.status()>=400) bad.push(r.status()+' '+r.url()); });
  await page.route('https://tile.openstreetmap.org/**', r=>{ tiles++; if(tileHdrs.length<1) tileHdrs.push(r.request().headers()); r.fulfill({status:200,contentType:'image/png',body:png}); });
  const side = async()=>{ if(label==='mobile' && !(await page.evaluate(()=>document.getElementById('sidebar').classList.contains('open')))){ await page.click('#panel-toggle'); await page.waitForTimeout(350);} };
  const count = async()=> +(/^(\d+) records plotted/.exec(await page.locator('#status-line').textContent())||[])[1];
  const chk = async(id,on)=>page.evaluate(([id,on])=>{const c=document.getElementById('chk-'+id); if(c.checked!==on) c.click();},[id,on]);
  const load = async(hash='')=>{ await page.goto('about:blank'); await page.goto(BASE+'index.html'+hash); await page.waitForFunction(()=>/records plotted/.test(document.getElementById('status-line').textContent)); await page.waitForTimeout(400); };
  await load();
  ok(label+' no atlasDebug global', await page.evaluate(()=>typeof window.atlasDebug==='undefined'));
  ok(label+' initial 155 plotted', await count()===155, String(await count()));
  ok(label+' initial point markers = 45', await page.locator('.leaflet-marker-icon').count()===45, String(await page.locator('.leaflet-marker-icon').count()));
  const checked = await page.evaluate(()=>[...document.querySelectorAll('[data-layer]')].filter(c=>c.checked).map(c=>c.dataset.layer));
  ok(label+' only default layers checked', checked.sort().join()===['interconnection_sabah_sarawak','lines_132kv','lines_275kv','plants_se_ramp_listed','substations_hv'].sort().join(), checked.join());
  ok(label+' projects off', !(await page.locator('#chk-projects_ssml').isChecked()));
  ok(label+' disclaimer+footer+snapshot', await page.locator('#disclaimer').isVisible() && (await page.locator('#footer').innerText()).includes('19 December 2026') && (await page.locator('#footer').innerText()).includes('OpenStreetMap contributors'));
  ok(label+' leaflet attribution', (await page.locator('.leaflet-control-attribution').innerText()).includes('OpenStreetMap'));
  await page.screenshot({path:`${SHOTS}/${label}-map-stubbed.png`});
  // layer rows: map-symbol swatch, details on demand
  await side();
  ok(label+' every layer row has a symbol swatch', await page.evaluate(()=>[...document.querySelectorAll('[data-layer]')].every(c=>c.closest('.layer-row').querySelector('.swatch svg'))));
  const info = page.locator('button[aria-controls="desc-lines_275kv"]');
  const hidden0 = await page.locator('#desc-lines_275kv').isHidden(); await info.click();
  ok(label+' layer details open on demand', hidden0 && await page.locator('#desc-lines_275kv').isVisible() && await info.getAttribute('aria-expanded')==='true');
  ok(label+' caution visible with legend closed', await page.locator('.caution').isVisible() && !(await page.locator('#legend-details').getAttribute('open')!==null));
  // layer toggles: counts
  await side();
  const ids = await page.evaluate(()=>[...document.querySelectorAll('[data-layer]')].map(c=>c.dataset.layer));
  let base=155, good=true;
  for (const id of ids){ const wasOn=await page.locator('#chk-'+id).isChecked(); if(wasOn) continue; await chk(id,true); const n=await count(); if(n!==base+plottedPer[id]){good=false; out.push('FAIL toggle '+id+' '+n);} await chk(id,false); if((await count())!==base){good=false; out.push('FAIL untoggle '+id);} }
  ok(label+' every conditional layer toggles on/off with expected counts', good);
  // Keyboard, visibility and historical evidence are separate from DOM presence.
  const focused = () => page.evaluate(() => document.activeElement.id);
  const visiblePin = () => page.evaluate(() => {
    const r = document.querySelector('.hl-ring').getBoundingClientRect();
    const drawer = document.querySelector('#drawer').getBoundingClientRect();
    const map = document.querySelector('#map').getBoundingClientRect();
    return r.left >= map.left && r.right <= map.right && r.top >= map.top && r.bottom <= map.bottom &&
      (r.bottom <= drawer.top || r.right <= drawer.left);
  });
  if(label==='mobile'){
    await page.click('#panel-close');
    ok(label+' close returns focus', await focused()==='panel-toggle');
    await page.keyboard.press('Tab');
    ok(label+' closed panel skipped', await page.evaluate(()=>!document.activeElement.closest('#sidebar')));
    await side();
    await page.keyboard.press('Escape');
    ok(label+' Escape closes panel',await focused()==='panel-toggle');
    await side();
  }
  await page.fill('#search-input','Kubota');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  await page.waitForSelector('#drawer h2');
  ok(label+' keyboard opens details with visible pin', await focused()==='drawer-close' && await visiblePin());
  const capacity = await page.locator('#drawer-body').innerText();
  ok(label+' dated Kubota ratings', /2022, S44/.test(capacity) && capacity.includes('64 MW') &&
      capacity.includes('45 MW') && !capacity.includes('plant:output:electricity'));
  await page.keyboard.press('Escape');
  ok(label+' Escape restores focus',await page.isHidden('#drawer') &&
    await focused()===(label==='mobile'?'panel-toggle':'search-input'));
  await load('#feature=osm-way-399307612');
  ok(label+' Powertron deep link',await visiblePin() && (await page.innerText('#drawer-body')).includes('Powertron II at Rugading'));
  await page.setViewportSize(label==='mobile'?{width:1280,height:800}:{width:375,height:740});
  await page.waitForTimeout(350);
  ok(label+' pin visible after breakpoint change',await visiblePin());
  await page.setViewportSize(vp);
  await load();
  // search + hidden layer
  await side(); await page.fill('#search-input','PPU Beluran'); await page.locator('#search-results li button').first().click(); await page.waitForTimeout(300);
  ok(label+' search selects hidden-layer feature + enables layer', await page.locator('#chk-substations_ppu_named').isChecked() && (await page.locator('#drawer-body').innerText()).includes('PPU Beluran'));
  ok(label+' hash set on select', (await page.evaluate(()=>location.hash))==='#feature=osm-way-1285846737', await page.evaluate(()=>location.hash));
  // back/forward
  await page.goBack(); await page.waitForTimeout(300);
  ok(label+' Back closes details', await page.locator('#drawer').isHidden());
  await page.goForward(); await page.waitForTimeout(300);
  ok(label+' Forward reopens', await page.locator('#drawer').isVisible());
  // close drawer clears hash; back reopens
  await page.click('#drawer-close'); 
  ok(label+' close clears feature hash', !(await page.evaluate(()=>location.hash)).includes('feature='));
  await page.goBack(); await page.waitForTimeout(300);
  ok(label+' Back after close reopens', await page.locator('#drawer').isVisible());
  // links in drawer
  const links = await page.locator('#drawer-body a').evaluateAll(as=>as.map(a=>({h:a.getAttribute('href'),t:a.target,r:a.rel,x:a.textContent})));
  ok(label+' external links https/_blank/noopener', links.filter(l=>/^https:/.test(l.h)).every(l=>l.t==='_blank'&&/noopener/.test(l.r))&&links.some(l=>/openstreetmap\.org\/way\//.test(l.h)), JSON.stringify(links.map(l=>l.h)));
  ok(label+' permalink link present', links.some(l=>/^#feature=/.test(l.h)));
  // deep links
  await load('#feature=osm-way-1573388797');
  let dt=await page.locator('#drawer-body').innerText();
  ok(label+' deep link mapped feature opens + operational chip', dt.includes('Lawas-Mengalong')&&dt.includes('Operational'));
  ok(label+' selected line clear of drawer',await page.evaluate(()=>{
    const path=document.querySelector('.leaflet-overlay-pane svg path').getBoundingClientRect();
    const drawer=document.querySelector('#drawer').getBoundingClientRect();
    return path.width>0 && (path.right<=drawer.left || path.bottom<=drawer.top);
  }));
  await load('#feature=osm-way-1285151074');
  ok(label+' deep link hidden-layer feature enables layer', await page.locator('#chk-substations_ppu_named').isChecked() && (await page.locator('#drawer-body').innerText()).includes('Pegalan'));
  await load('#feature=supp-ssml-phase-1a');
  ok(label+' dated progress', (await page.innerText('#drawer-body')).includes('over 30% construction progress on 29 Nov 2026'));
  await load('#feature=supp-ssml-phase-1b');
  dt=await page.locator('#drawer-body').innerText();
  ok(label+' deep link info-only record', dt.includes('Information only')&&dt.includes('Kalumpang')&&await page.locator('#chk-projects_ssml').isChecked()&&await count()===156, String(await count()));
  await load('#feature=supp-ssml-tawau-locality');
  ok(label+' deep link Tawau locality marker', (await page.locator('#drawer-body').innerText()).includes('town-centre locality marker'));
  // valid -> invalid on the same page (hashchange), for a line (svg highlight) and a point (ring highlight)
  for (const [vid,kind] of [['osm-way-1573388797','line'],['osm-way-1285151074','point']]) {
    await load('#feature='+vid);
    const layersBefore = await page.evaluate(()=>[...document.querySelectorAll('input[id^="chk-"]')].map(c=>c.id+':'+c.checked).join('|'));
    const before = await page.evaluate(()=>({drawer:!document.getElementById('drawer').hidden, rings:document.querySelectorAll('.hl-ring').length, paths:document.querySelectorAll('.leaflet-overlay-pane svg path').length}));
    ok(label+' valid '+kind+' link shows details + highlight', before.drawer && (kind==='point'?before.rings===1:before.paths>=1), JSON.stringify(before));
    await page.evaluate(()=>{location.hash='#feature=does-not-exist'}); await page.waitForTimeout(400);
    const after = await page.evaluate(()=>({drawer:!document.getElementById('drawer').hidden, body:document.getElementById('drawer-body').innerText.length, rings:document.querySelectorAll('.hl-ring').length, paths:document.querySelectorAll('.leaflet-overlay-pane svg path').length, notice:!document.getElementById('link-notice').hidden}));
    ok(label+' valid->invalid ('+kind+'): drawer closed, highlight removed, notice shown', !after.drawer && after.rings===0 && after.paths===0 && after.notice, JSON.stringify(after));
    const noticeText = await page.locator('#link-notice').innerText();
    ok(label+' invalid-link notice says not recognised and selection cleared', /not recognised/.test(noticeText) && /previous selection was cleared/.test(noticeText) && !/default map/.test(noticeText), noticeText);
    const layersAfter = await page.evaluate(()=>[...document.querySelectorAll('input[id^="chk-"]')].map(c=>c.id+':'+c.checked).join('|'));
    ok(label+' valid->invalid ('+kind+'): layer toggles unchanged', layersBefore===layersAfter && layersBefore.length>0, layersBefore===layersAfter?'':layersBefore+' => '+layersAfter);
    await page.evaluate(()=>{location.hash=''}); await page.waitForTimeout(300);
    ok(label+' notice clears when hash cleared', await page.locator('#link-notice').isHidden());
  }
  for (const bad_ of ['nope','__proto__','constructor','%E0%A4%A']) {
    await load('#feature='+bad_);
    ok(label+' invalid id "'+bad_+'" graceful', await page.locator('#link-notice').isVisible() && await page.locator('#drawer').isHidden() && await count()===155);
  }
  await page.screenshot({path:`${SHOTS}/${label}-invalid-link.png`});
  // tabs keyboard
  await load();
  await page.focus('#tab-map'); await page.keyboard.press('ArrowRight');
  let st = await page.evaluate(()=>({sel:document.getElementById('tab-explainer').getAttribute('aria-selected'),foc:document.activeElement.id,vis:!document.getElementById('view-explainer').hidden,ti:[document.getElementById('tab-map').tabIndex,document.getElementById('tab-explainer').tabIndex]}));
  ok(label+' ArrowRight -> explainer', st.sel==='true'&&st.foc==='tab-explainer'&&st.vis&&st.ti.join()==='-1,0', JSON.stringify(st));
  await page.keyboard.press('ArrowRight'); st=await page.evaluate(()=>document.activeElement.id); ok(label+' ArrowRight wraps to map', st==='tab-map');
  await page.keyboard.press('ArrowLeft'); st=await page.evaluate(()=>document.activeElement.id); ok(label+' ArrowLeft wraps to explainer', st==='tab-explainer');
  await page.keyboard.press('Home'); st=await page.evaluate(()=>[document.activeElement.id,document.getElementById('tab-map').getAttribute('aria-selected')]); ok(label+' Home -> map', st[0]==='tab-map'&&st[1]==='true');
  await page.keyboard.press('End'); st=await page.evaluate(()=>[document.activeElement.id,document.getElementById('tab-explainer').getAttribute('aria-selected'),document.getElementById('tab-map').getAttribute('aria-selected')]); ok(label+' End -> explainer', st[0]==='tab-explainer'&&st[1]==='true'&&st[2]==='false');
  await page.screenshot({path:`${SHOTS}/${label}-explainer.png`});
  ok(label+' explainer stage expands', await (async()=>{await page.locator('.stage').nth(2).click(); return (await page.locator('.stage').nth(2).innerText()).toLowerCase().includes('not verified');})());
  ok(label+' stage detail is outside its button', await page.evaluate(()=>document.querySelectorAll('.stage button h4').length===0 && document.querySelectorAll('.stage button[aria-expanded="true"]').length===1));
  ok(label+' disclaimer+footer on explainer', await page.locator('#disclaimer').isVisible()&&await page.locator('#footer').isVisible());
  ok(label+' no horizontal overflow (explainer)', await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1));
  await page.click('[aria-controls="stage-8"]');
  const supply = await page.innerText('#stage-8');
  ok(label+' documented transition',supply.includes('1 Jan 2008') && supply.includes('S49'));
  ok(label+' distribution classification',(await page.innerText('[aria-controls="stage-5"]')).includes('33 kV distribution'));
  const lesson = await page.innerText('#explainer');
  ok(label+' storage and construction evidence', lesson.includes('S47') && lesson.includes('S48') && lesson.includes('four hours'));
  // deep link while on explainer switches to map
  await page.evaluate(()=>{location.hash='#feature=osm-way-1573388797'}); await page.waitForTimeout(400);
  ok(label+' feature hash switches to map tab', await page.locator('#view-map').isVisible());
  await page.screenshot({path:`${SHOTS}/${label}-tie-detail.png`});
  ok(label+' no horizontal overflow (map)', await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1));
  // docs links reachable
  for (const d of ['data/curated_overlays.json','data/osm_sabah_grid.geojson','vendor/leaflet/leaflet.js','vendor/leaflet/leaflet.css','.nojekyll']) { const r=await page.request.get(BASE+d); ok(label+' GET '+d, r.status()===200, String(r.status())); }
  const fl = await page.locator('#footer a').evaluateAll(as=>as.map(a=>a.href));
  ok(label+' footer doc links point to GitHub main blob', fl.includes('https://github.com/QuickStickk/sabah-grid-atlas/blob/main/docs/SOURCES.md')&&fl.includes('https://github.com/QuickStickk/sabah-grid-atlas/blob/main/docs/06-overlay-inclusion-policy.md'), JSON.stringify(fl));
  await page.evaluate(()=>{location.hash='#feature=osm-way-1573388797'}); await page.waitForTimeout(300);
  const dl = await page.locator('#drawer-body a').evaluateAll(as=>as.map(a=>a.href));
  ok(label+' drawer source-register link is GitHub main blob', dl.includes('https://github.com/QuickStickk/sabah-grid-atlas/blob/main/docs/SOURCES.md'), JSON.stringify(dl));
  const h=tileHdrs[0]||{};
  ok(label+' tiles requested only on map view ('+tiles+') with referer, no cache-bypass', tiles>0 && !!h.referer && !/no-cache|no-store/i.test((h['cache-control']||'')+(h['pragma']||'')), JSON.stringify({referer:h.referer,cc:h['cache-control'],pragma:h['pragma']}));
  ok(label+' no console errors/warnings', errs.length===0, JSON.stringify(errs.slice(0,4)));
  ok(label+' no failed or 4xx requests', bad.length===0, JSON.stringify(bad.slice(0,4)));
  await ctx.close();
 }
 console.log(out.join('\n'));
 const failed=out.filter(l=>l.startsWith('FAIL ')).length, passed=out.filter(l=>l.startsWith('PASS ')).length;
 console.log('\nSUMMARY: '+passed+' passed, '+failed+' failed');
 if(failed>0) process.exitCode=1;
 } catch(e) {
  console.error('Test run crashed:',e); process.exitCode=1;
  const f=out.filter(l=>l.startsWith('FAIL ')).length, p=out.filter(l=>l.startsWith('PASS ')).length;
  console.log('\nSUMMARY (incomplete run): '+p+' passed, '+f+' failed');
 } finally {
  if (b) { try { await b.close(); } catch(e) { console.error('Browser cleanup failed:',e); process.exitCode=1; } }
 }
})().catch(e=>{ console.error('Fatal:',e); process.exitCode=1; });
