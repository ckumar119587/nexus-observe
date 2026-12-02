/* Optional offline harness. Point NEXUS_PLAYWRIGHT to an existing Playwright installation. */
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const {chromium} = require(process.env.NEXUS_PLAYWRIGHT || 'playwright');

async function main() {
  const browser = await chromium.launch({channel: process.env.NEXUS_BROWSER || 'chrome', headless:true});
  try {
    const page = await browser.newPage({viewport:{width:1440,height:1000},acceptDownloads:true});
    page.setDefaultTimeout(10000);
    const errors=[];
    page.on('pageerror', e=>errors.push(e.message));
    const go = id=>page.locator('nav a[href="#'+id+'"]').click();
    const state = value=>page.waitForFunction(s=>document.querySelector('#ops-body .state')?.textContent===s,value);
    await page.goto('http://127.0.0.1:8093');
    await page.waitForSelector('#scenario option[value="F"]',{state:'attached'});
    for (const id of ['value','architecture','command','simulation','operations','drio','proposal','challenge']) {
      await go(id);
      assert(await page.locator('#'+id).isVisible());
    }
    if (process.env.NEXUS_SCREENSHOT) await page.screenshot({path:process.env.NEXUS_SCREENSHOT});
    await go('architecture');
    for(const view of ['target','local','as-is']){
      await page.locator('[data-arch="'+view+'"]').click();
      assert(await page.locator('#arch-diagram svg').isVisible());
    }
    await go('value');
    assert((await page.locator('#customer-results').innerText()).includes('$3,255,935'));
    await page.locator('#f-retain').fill('300000');
    await page.locator('#models button').click();
    await page.waitForFunction(()=>document.querySelector('#growth-results').textContent.includes('$1,485,700'));
    const counts={A:[0,0], B:[2,1], C:[2,1], D:[2,1], E:[4,1], F:[2,2]};
    for(const [i,key] of [...'ABCDEF','B'].entries()) {
      await go('simulation');
      await page.locator('#scenario').selectOption(key);
      const completed=page.waitForResponse(r=>r.url().endsWith('/api/run') && r.request().method()==='POST');
      await page.locator('#run').click();
      const {run_id:rid}=await (await completed).json();
      await page.waitForFunction(id=>document.querySelector('#sim-result').textContent.includes(id),rid);
      assert.deepEqual(await page.locator('#sim-result .numbers strong').allTextContents(),['44',...counts[key].map(String)]);
      if(key==='F'){
        const rows=await page.locator('#sim-result tbody tr').all();
        assert.equal(await rows[0].locator('td').nth(3).textContent(),await rows[1].locator('td').nth(3).textContent());
        assert.notEqual(await rows[0].locator('td').nth(4).textContent(),await rows[1].locator('td').nth(4).textContent());
      }
      if(!counts[key][1]) continue;
      await go('operations');
      const cases=await page.locator('#incident option').evaluateAll(nodes=>nodes.map(n=>n.value));
      for(const id of cases){
        await page.locator('#incident').selectOption(id);
        await page.locator('#investigate').click();
        await state('BCD'.includes(key)?'APPROVAL_REQUIRED':'RECOMMENDED');
        await page.locator('#retrieve').click();
        await page.locator('#scoped tbody tr').first().waitFor();
        assert.equal(await page.locator('#ops-body details').filter({has:page.locator('summary')}).count()>=7,true);
        if('BCD'.includes(key)){
          await page.locator('#attempt').click();
          await page.waitForFunction(()=>document.querySelector('#notice').textContent.includes('approval is required'));
          await page.locator('#decline').click();
          await page.waitForFunction(()=>document.querySelector('#notice').textContent.includes('declined'));
          await page.locator('#approve').click();await state('APPROVED');
          await page.locator('#outcome').selectOption(i===6?'persist':'clear');
          await page.locator('#simulate').click();await state('SIMULATED_RECOVERY');
          await page.locator('#verify').click();await state(i===6?'UNRESOLVED':'VERIFIED');
          await page.locator('#replay').click();
          await page.waitForFunction(()=>document.querySelector('#notice').textContent.includes('Replayed'));
          const downloadEvent=page.waitForEvent('download');
          await page.locator('#ops-body a[download]').click();
          const download=await downloadEvent;
          assert.equal(download.suggestedFilename(),'nexus-'+rid+'.json');
          const data=JSON.parse(await fs.readFile(await download.path(),'utf8'));
          assert.equal(data.evidence.length,44);
          assert.equal(data.incidents[0].verification.evidence.length,4);
          assert.equal(data.incidents[0].verification.detections,i===6?2:0);
          assert(!('policy' in data) && !('csrf' in data));
        }
      }
      console.log('Browser scenario',key,rid,i===6?'persistent failure':'accepted');
    }
    await go('command');
    await page.locator('#signal').selectOption('log');
    assert.equal(await page.locator('#evidence-table tbody tr').count(),11);
    await page.locator('#find-evidence').fill('syn-db/log');
    assert.equal(await page.locator('#evidence-table tbody tr').count(),1);
    await page.locator('#case-state').selectOption('UNRESOLVED');
    await page.locator('#find-case').fill('absent-case');
    assert((await page.locator('#case-table').innerText()).includes('No matching'));
    await page.locator('#command summary').click();
    assert(await page.locator('#command .diagram svg').isVisible());
    await page.setViewportSize({width:390,height:844});
    await go('challenge');
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    assert.deepEqual(errors,[]);
    console.log('Eight navigation views, three architecture diagrams, models, A–F, scoped evidence, approvals, both verification outcomes, replay, JSON download and mobile width passed.');
  } finally { await browser.close(); }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
