/* Execute all viewer interactions in a deliberately minimal DOM.
 * This verifies JavaScript state and SVG geometry, not browser text layout.
 */
const fs=require('fs'),vm=require('vm'),path=require('path'),crypto=require('crypto');
const input=path.resolve(process.argv[2]||'/workspace/food-beliefs-from-data.html');
const output=path.resolve(process.argv[3]||'validation/v018-inline-presentation.json');
const source=fs.readFileSync(input,'utf8'),ids=new Map();
let width=736;
class Element{
  constructor(tag,id){this.tagName=tag;this.id=id;this.children=[];this.attrs={};this.dataset={};this.handlers={};this.style={};this.value='';this.max='';this.checked=false;this.disabled=false;this._text='';this.classList={add:()=>{}};if(id)ids.set(id,this);}
  setAttribute(k,v){this.attrs[k]=String(v);if(k==='id'){this.id=String(v);ids.set(this.id,this);}if(k==='max')this.max=String(v);}
  getAttribute(k){return this.attrs[k];}
  appendChild(n){this.children.push(n);if(this.tagName==='select'&&this.children.length===1)this.value=n.value;return n;}
  replaceChildren(...nodes){this.children=[];this._text='';nodes.forEach(n=>this.appendChild(n));}
  get textContent(){return this._text+this.children.map(n=>n.textContent).join('');}
  set textContent(v){this.children=[];this._text=String(v);}
  querySelector(q){if(q[0]==='#')return ids.get(q.slice(1));if(q==='svg')return ids.get('nav18-map');throw Error('Unsupported query '+q);}
  addEventListener(n,fn){this.handlers[n]=fn;}
  dispatch(n){if(this.handlers[n])this.handlers[n]({type:n,target:this});}
  getBoundingClientRect(){return {width};}
}
for(const match of source.matchAll(/<([a-z][a-z0-9]*)\b[^>]*\bid="([^"]+)"[^>]*>/g)){const n=new Element(match[1],match[2]);const value=match[0].match(/\bvalue="([^"]*)"/);if(value)n.value=value[1];}
const document={getElementById:id=>ids.get(id),createElement:tag=>new Element(tag),createElementNS:(ns,tag)=>new Element(tag)};
const script=source.match(/<script>([\s\S]*)<\/script>/)[1];
vm.runInNewContext(script,{document,ResizeObserver:class{constructor(fn){this.fn=fn;}observe(){}},console,Map,Set},{timeout:10000,filename:input});
const root=ids.get('nav18-replay'),pick=ids.get('nav18-episode'),slider=ids.get('nav18-frame');
const terminals=[],geometry=[];
let frameInteractions=0;
function descendants(node){return [node,...node.children.flatMap(descendants)];}
for(let i=0;i<pick.children.length;i++){
  pick.value=String(i);pick.dispatch('change');
  const finalFrame=Number(slider.max);
  for(let j=0;j<=finalFrame;j++){
    slider.value=String(j);slider.dispatch('input');
    if(root.dataset.renderedRun!==String(i)||root.dataset.renderedFrame!==String(j))throw Error('Wrong interaction boundary '+i+':'+j);
    const invalid=descendants(ids.get('nav18-map')).filter(n=>Object.values(n.attrs).some(v=>/NaN|undefined|Infinity/.test(v)));
    if(invalid.length)throw Error('Invalid geometry at boundary '+i+':'+j);
    frameInteractions++;
  }
  if(root.dataset.renderedRun!==String(i)||root.dataset.renderedFrame!==slider.max)throw Error('Wrong terminal '+i);
  terminals.push({episode:i,label:pick.children[i].textContent,last_frame:Number(slider.max),status:ids.get('nav18-status').textContent});
  if(Number(slider.max)>0){ids.get('nav18-back').dispatch('click');ids.get('nav18-next').dispatch('click');if(root.dataset.renderedFrame!==slider.max)throw Error('Navigation failed');}
  if(!ids.get('nav18-key').disabled){ids.get('nav18-key').dispatch('click');if(root.dataset.renderedFrame!==ids.get('nav18-key').dataset.target)throw Error('Milestone jump failed');}
  ids.get('nav18-truth').checked=true;ids.get('nav18-truth').dispatch('change');
  ids.get('nav18-cell').value='0';ids.get('nav18-cell').dispatch('change');
  if(!ids.get('nav18-detail').textContent.includes('actual '))throw Error('Truth/cell interaction failed');
  ids.get('nav18-truth').checked=false;
  for(const w of [320,736,1024]){
    width=w;slider.dispatch('input');
    const svg=ids.get('nav18-map'),bounds=svg.attrs.viewBox.split(' ').map(Number);
    const invalid=descendants(svg).filter(n=>Object.values(n.attrs).some(v=>/NaN|undefined|Infinity/.test(v)));
    if(invalid.length||bounds[2]!==width||bounds[3]<=0)throw Error('Invalid SVG geometry');
    const labels=descendants(svg).filter(n=>n.tagName==='text');
    if(labels.some(n=>Number(n.attrs.x)<0||Number(n.attrs.x)>width||Number(n.attrs.y)<0||Number(n.attrs.y)>bounds[3]))throw Error('Label anchor outside SVG');
    geometry.push({episode:i,width,height:bounds[3],labels:labels.length});
  }
}
const result={status:'passed',engine:'Node minimal DOM',input,sha256:crypto.createHash('sha256').update(source).digest('hex'),bytes:Buffer.byteLength(source),terminals,frame_interactions:frameInteractions,geometry_checks:geometry.length,geometry,browser_screenshot_verified:false,browser_attempt:'Playwright is present but both the system Chromium launcher target and the cached Chromium binary are absent.',scope:'Every retained interaction boundary and each episode terminal, previous/next, milestone, cell selection and hidden-truth control execute; SVG coordinates are finite at 320/736/1024 px. This is not a browser font-layout or screenshot check.'};
fs.mkdirSync(path.dirname(output),{recursive:true});fs.writeFileSync(output,JSON.stringify(result,null,2)+'\n');
process.stdout.write(JSON.stringify({status:result.status,episodes:terminals.length,frame_interactions:frameInteractions,geometry_checks:geometry.length,output})+'\n');
