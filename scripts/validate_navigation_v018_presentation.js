/* Actual Chromium execution of the local recording viewer; no network use.
 * This checks a standalone wrapper, not the ChatGPT host's proprietary CSS.
 */
const fs=require('fs');
const path=require('path');
const {chromium}=require('playwright');
const input=path.resolve(process.argv[2]||'/workspace/food-beliefs-from-data.html');
const output=path.resolve(process.argv[3]||'validation/v018-inline-presentation.json');
const screenshots=path.resolve(process.argv[4]||'validation/presentation-v018');
const fragment=fs.readFileSync(input,'utf8');
const styles=`
:root{color-scheme:light;--font-size-base:14px;--foreground:#202b35;--background:#fff;--muted:#e3e7ea;--muted-foreground:#566775;--border:#bcc6ce;--destructive:#af3528;--viz-series-1:#24658c;--viz-series-2:#b36a20;--viz-series-3:#6853ad;--viz-series-4:#bb403c}
@media(prefers-color-scheme:dark){:root{color-scheme:dark;--foreground:#e5ebf1;--background:#17212a;--muted:#46535e;--muted-foreground:#b4c3cd;--border:#748592;--destructive:#f18d81;--viz-series-1:#7dbce3;--viz-series-2:#e3b568;--viz-series-3:#b0a0e3;--viz-series-4:#e68f8a}}
*{box-sizing:border-box}body{margin:0;background:var(--background);color:var(--foreground);font:14px/1.45 system-ui,sans-serif}h3{font-size:17px;font-weight:500;margin:0}#preview{padding:12px}.text-small{font-size:12px}.tabular-nums{font-variant-numeric:tabular-nums}.viz-row,.viz-controls{display:flex;gap:8px 14px;align-items:center;flex-wrap:wrap}.viz-controls>.form-label{flex:1 1 240px;min-width:0;display:flex;flex-direction:column;gap:4px}.form-select{width:100%;min-width:0;font:inherit;padding:5px}.form-label{font:inherit}.form-check{display:flex;gap:8px;align-items:center}.btn{font:inherit;padding:7px 10px;min-height:34px}.form-range{width:100%}.cursor-interaction{cursor:pointer}.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)}
`;
(async()=>{
  fs.mkdirSync(path.dirname(output),{recursive:true});fs.mkdirSync(screenshots,{recursive:true});
  const browser=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
  const page=await browser.newPage({viewport:{width:736,height:1000}});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',route=>route.abort());
  await page.setContent('<!doctype html><html><head><meta charset="utf-8"><style>'+styles+'</style></head><body><div id="preview">'+fragment+'</div></body></html>');
  const count=await page.locator('#nav18-episode option').count();
  if(!count)throw Error('No episode options rendered');
  const terminals=[],checks=[];
  for(let i=0;i<count;i++){
    await page.selectOption('#nav18-episode',String(i));
    const max=await page.locator('#nav18-frame').getAttribute('max');
    await page.locator('#nav18-frame').evaluate((n,m)=>{n.value=m;n.dispatchEvent(new Event('input',{bubbles:true}));},max);
    const observed=await page.locator('#nav18-replay').getAttribute('data-rendered-frame');
    if(observed!==max)throw Error('Terminal frame did not render: '+i);
    terminals.push({episode:i,last_frame:Number(max),label:await page.locator('#nav18-episode option:checked').textContent(),status:await page.locator('#nav18-status').innerText()});
    if(Number(max)>0){await page.click('#nav18-back');await page.click('#nav18-next');}
  }
  const cueIndex=terminals.find(r=>r.label.startsWith('Stochastic cue'))?.episode||0;
  for(const width of [320,736,1024])for(const theme of ['light','dark']){
    await page.setViewportSize({width,height:1100});await page.emulateMedia({colorScheme:theme});
    await page.selectOption('#nav18-episode',String(cueIndex));
    await page.check('#nav18-truth');
    if(!await page.locator('#nav18-key').isDisabled())await page.click('#nav18-key');
    await page.locator('#nav18-cell').selectOption('0');
    await page.waitForTimeout(70);
    const layout=await page.evaluate(()=>{
      const root=document.getElementById('nav18-replay'),svg=root.querySelector('svg'),box=svg.viewBox.baseVal;
      const outside=[...svg.querySelectorAll('text')].filter(n=>{const b=n.getBBox();return b.x<-.5||b.y<-.5||b.x+b.width>box.width+.5||b.y+b.height>box.height+.5;}).map(n=>n.textContent);
      return {width:window.innerWidth,scrollWidth:document.documentElement.scrollWidth,svgWidth:box.width,svgHeight:box.height,outsideLabels:outside,cellDetail:root.querySelector('#nav18-detail').textContent};
    });
    if(layout.scrollWidth>width||layout.outsideLabels.length)throw Error('Layout failed: '+JSON.stringify(layout));
    const screenshot=path.join(screenshots,`viewer-${width}-${theme}.png`);
    await page.screenshot({path:screenshot,fullPage:true});checks.push({...layout,theme,screenshot});
  }
  if(errors.length)throw Error('Browser errors: '+errors.join('; '));
  await browser.close();
  const result={status:'passed',engine:'Chromium',input,bytes:Buffer.byteLength(fragment),terminals,layout_checks:checks,browser_errors:errors,external_requests:0,scope:'Actual local Chromium with an explicit standalone CSS wrapper; does not certify exact ChatGPT host fonts or utility geometry.'};
  fs.writeFileSync(output,JSON.stringify(result,null,2)+'\n');
  process.stdout.write(JSON.stringify({status:result.status,episodes:count,layouts:checks.length,output})+'\n');
})().catch(e=>{process.stderr.write(e.stack+'\n');process.exit(1);});
