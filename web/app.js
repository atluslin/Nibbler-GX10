'use strict';
const $=id=>document.getElementById(id),el=(tag,text)=>{const n=document.createElement(tag);if(text!=null)n.textContent=text;return n};
const pages={dash:['运行概览','M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z'],models:['模型管理','M12 2 2 7l10 5 10-5z M2 12l10 5 10-5 M2 17l10 5 10-5'],chat:['在线对话','M3 4h18v14H9l-6 4z M7 9h10 M7 13h6'],bench:['性能诊断','M3 19h18M5 16v-5h3v5M11 16V5h3v11M17 16V8h3v8'],settings:['服务设置','M3 7h4m4 0h10M3 17h10m4 0h4M7 4h4v6H7zM13 14h4v6h-4z'],logs:['运行日志','M4 3h16v18H4zM8 8h8M8 12h8M8 16h5']};
document.querySelectorAll('.brand').forEach(n=>n.append($('brand').content.cloneNode(true)));
const names={nvidia:'NVIDIA 官方版',lelabs:'Le-Labs 破限制版'};let choice,previous;
let auth='',state,page='dash',busy=false,timer,samples=[],history=[],controller,init=true;
const form=$('prefs').elements;
function show(k){page=k;for(const id in pages){$(id).hidden=id!==k;$('nav'+id).classList.toggle('on',id===k)}$('title').textContent=pages[k][0];$('current').hidden=true;$('current').textContent='';$('reveal').textContent='显示当前 API Key';if(k==='dash')draw()}
for(const [id,[name,path]] of Object.entries(pages)){
 const b=el('button');b.id='nav'+id;b.innerHTML='<svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.7"><path d="'+path+'"/></svg>';b.append(name);b.onclick=()=>show(id);document.querySelector('nav').append(b)
}
function note(msg){$('notice').textContent=msg;clearTimeout(timer);timer=setTimeout(()=>$('notice').textContent='',6500)}
async function api(path,data){
 const r=await fetch('/'+path,{method:data?'POST':'GET',headers:{Authorization:'Bearer '+auth,'Content-Type':'application/json'},body:data?JSON.stringify(data):undefined,signal:path==='chat'?controller.signal:undefined});
 if(!r.ok){if(r.status===401&&path==='state'&&state)location.reload();throw Error((await r.json()).error||'请求失败')}
 return path==='chat'?r:r.json()
}
$('signin').onsubmit=async e=>{e.preventDefault();auth=$('secret').value.trim();$('loginerr').textContent='正在连接…';try{state=await api('state');$('secret').value='';$('login').hidden=true;$('shell').hidden=false;show('dash');render();setInterval(refresh,2500)}catch(err){$('loginerr').textContent=err.message}};
$('exit').onclick=()=>location.reload();$('jump').onclick=()=>show('chat');
async function refresh(){if(busy)return;busy=true;try{state=await api('state');render()}catch(e){$('status').textContent='连接中断';$('status').className='';note(e.message)}finally{busy=false}}
async function action(op,data={}){
 if(['stop','restart'].includes(op)&&!confirm('当前任务或推理请求将被中断，确定继续？'))return;
 try{await api(op,data);if(op==='config'){init=true;form.key.value='';form.reset.checked=false;show('settings');note('已保存，下一次启动时生效')}else note('操作已提交，请查看状态和运行日志');await refresh()}catch(e){note(e.message)}
}
$('power').onclick=()=>action(state.job?'stop':'start');$('restart').onclick=()=>action('restart');$('load').onclick=()=>{
 if(state.job==='start'&&state.target===choice)return action('stop');
 if(state.job==='start'&&!confirm('切换至'+names[choice]+'会停止当前推理，并清空当前对话。继续？'))return;
 action('switch',{checkpoint:choice});
};
for(const k of Object.keys(names))$(k).onclick=()=>{choice=k;render()};
$('cancel').onclick=()=>action('stop');
document.querySelectorAll('[data-act]').forEach(b=>b.onclick=()=>action(b.dataset.act,{checkpoint:choice}));
$('prefs').onsubmit=e=>{e.preventDefault();const data={};for(const k of ['preset','port','host','ctx','kv','slots','mirror','auto','vision','key','reset']){
 const f=form[k];data[k]=f.type==='checkbox'?f.checked:f.type==='number'?+f.value:f.value
}if(data.reset&&data.key)return note('请在生成密钥与手动输入之间选择一种');action('config',data)};
$('reveal').onclick=async()=>{const n=$('current');try{n.textContent=n.hidden?(await api('key',{})).key:'';n.hidden=!n.hidden;$('reveal').textContent=n.hidden?'显示当前 API Key':'隐藏 API Key'}catch(e){note(e.message)}};
const fmt=n=>n==null?'—':n.toLocaleString('zh-CN'),sz=n=>n<1000?n+' B':n<1e6?(n/1000).toFixed(1)+' KB':n>=1e9?(n/1e9).toFixed(2)+' GB':(n/1e6).toFixed(2)+' MB';
function rows(id,list){$(id).replaceChildren();for(const line of list){const tr=el('tr');line.forEach(t=>tr.append(el('td',t??'—')));$(id).append(tr)}if(!list.length){const tr=el('tr'),td=el('td','暂无请求记录');td.colSpan=7;tr.append(td);$(id).append(tr)}}
const pct=v=>v==null?'—':(100*v).toFixed(1)+'%';
const presets={standard:'标准',edit:'代码改写',fast:'快速预填充'};
$('quick').onclick=()=>action('diagnose',{mode:'quick'});
$('full').onclick=()=>action('diagnose',{mode:'full'});
$('abortTest').onclick=()=>action('cancel-test');
$('exportReport').onclick=()=>{
 const r=state.report;if(!r)return;
 const a=el('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:'application/json'}));
 a.download='GX10-'+r.health.checkpoint+'-'+Math.floor(r.timestamp)+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
};
function diagnostics(){
 const r=state.report;
 $('quick').disabled=$('full').disabled=state.health?.engine!=='cuda'||state.testing;
 $('abortTest').disabled=!state.testing;$('exportReport').disabled=!r;
 $('teststate').textContent=state.summary+' · 当前模式 '+presets[state.config.preset];
 $('testlog').textContent=state.logs.filter(x=>x.includes('Spark ·')).slice(-24).join('\n')||'暂无测试输出';
 $('testlog').scrollTop=$('testlog').scrollHeight;
 if(!r){$('tested').textContent='尚未生成报告';return}
 $('tested').textContent=[new Date(r.timestamp*1000).toLocaleString(),names[r.health.checkpoint],presets[r.preset]||r.preset,r.health.max_context+' 上下文',r.slots+' 槽位',r.failed+' 项未通过'].join(' · ');
 const list=[];for(const [id,label] of Object.entries({write:'C++ 新代码',prose_zh:'中文自由写作',think:'思考与回答',read_4k:'4K 提示读取',read_32k:'32K 提示读取',four_at_once:'四路合计吞吐'})){
  const a=r[id];if(a)list.push([label,a.tokens??a.prompt_tokens,a.tok_s?.toFixed(1),pct(a.draft_accept)])}
 rows('measure',list);
 $('skips').textContent=(r.skipped.length?'已跳过 '+r.skipped.join('、')+'。 ':'')+(r.failed?'未通过 '+r.checks.filter(a=>!a.ok).map(a=>a.check).join('、'):'已执行项目均通过');
}
function render(){
 diagnostics();
 const {config:c,health:h,job,metrics:m,slots=[],gpu,mem,logs}=state,ready=h?.loaded,online=job==='start';
 choice=choice||state.selected;
 const active=h?.checkpoint||(online?state.target:state.selected);
 if(previous&&previous!==active){history=[];$('thread').replaceChildren();samples=[];if(controller)controller.abort()}
 previous=active;
 $('activeName').textContent=(online?'当前引擎 · ':'默认启动 · ')+names[active];
 $('chatTitle').textContent='Qwen4-35B-A3B · '+names[active];
 for(const [k,v] of Object.entries(state.profiles)){
   $(k).setAttribute('aria-pressed',String(choice===k));
   const complete=v.files.every(f=>f.ok);
   $(k+'State').textContent=(online&&state.target===k?(ready?'运行中 · ':'正在启动 · '):state.selected===k?'默认 · ':'')+(v.verified?'已校验':complete?'文件齐全，待校验':v.files.filter(f=>f.ok).length+' / '+v.files.length+' 个文件');
 }
 const {files,verified}=state.profiles[choice];
 $('chosen').textContent=names[choice]+' · Qwen4-35B-A3B';
 if(init){for(const [k,v] of Object.entries(c)){if(!form[k])continue;if(k==='host'&&![...form.host.options].some(o=>o.value===v))form.host.add(new Option(v,v));if(typeof v==='boolean')form[k].checked=v;else form[k].value=v}init=false}
 $('status').textContent='● '+(ready?(h.engine==='fake'?'模拟推理就绪':'推理就绪'):({start:'启动中',fetch:'获取模型中',verify:'校验中',check:'自检中'}[job]||'已停止'));$('status').className=ready?'live':'';
 $('power').textContent=online?'停止引擎':job?'停止任务':'启动引擎';$('power').className=job?'danger':'primary';$('restart').disabled=!online;$('save').disabled=!!job;
 $('baseurl').textContent='http://'+(c.host==='0.0.0.0'?location.hostname:c.host)+':'+c.port+'/v1';
 $('uptime').textContent=job?'任务运行 '+Math.floor(state.uptime/60)+' 分 '+state.uptime%60+' 秒':state.last||'引擎尚未启动';
 $('visiontag').textContent=c.vision?'图文模式':'文本模式';
 $('gauges').replaceChildren();
 for(const [title,v,unit] of [['GPU 利用率',gpu[0],'%'],['统一内存 · 已用',((mem.MemTotal-mem.MemAvailable)/2**30).toFixed(1),'/ '+(mem.MemTotal/2**30).toFixed(1)+' GiB'],['GPU 温度',gpu[1],'°C'],['GPU 功耗',gpu[2],'W']]){
 const card=el('div');card.className='box';card.append(el('p',title),el('b',fmt(v)),el('small',v==null?'暂无读数':unit));$('gauges').append(card)}
 const rate=h?slots.reduce((s,x)=>s+x.tok_s,0):null;$('rate').textContent=rate==null?'—':rate.toFixed(1);samples.push(rate);if(samples.length>60)samples.shift();draw();
 $('stats').replaceChildren();for(const [k,v] of [['活跃槽位',h?slots.filter(x=>x.is_processing).length+' / '+slots.length:'—'],['排队请求',m?.engine?.queued],['累计请求',m?.totals?.requests],['输入 token',m?.totals?.prompt],['输出 token',m?.totals?.written]]){const r=el('div');r.className='row';r.append(k,el('b',fmt(v)));$('stats').append(r)}
 rows('requests',(m?.requests||[]).slice().sort((a,b)=>b.time-a.time).slice(0,8).map(x=>[new Date(x.time*1000).toLocaleTimeString(),x.path,x.prompt_tokens,x.output_tokens,x.decode_tok_s,pct(x.drafts_offered?x.drafts_accepted/x.drafts_offered:null),x.duration_s]));
 $('update').textContent='更新于 '+new Date().toLocaleTimeString();
 $('dir').textContent=state.directory+(choice==='nvidia'?'/qwen4-nvfp4':'/qwen4-lelabs');const total=files.reduce((a,f)=>a+f.size,0),have=files.reduce((a,f)=>a+f.have,0);
 $('bar').value=100*have/total;$('progress').textContent=sz(have)+' / '+sz(total)+' · '+files.filter(f=>f.ok).length+' / '+files.length+' 个文件大小匹配';
 rows('files',files.map(f=>[f.name,sz(f.size),f.ok?'大小匹配':f.have?sz(f.have)+' · 待检查':'未下载']));
 document.querySelectorAll('[data-act]').forEach(b=>b.disabled=!!job);$('cancel').disabled=!job||online;const same=online&&state.target===choice;
 const missing=files.some(f=>!f.ok),need=choice==='lelabs'&&!verified;
 $('load').disabled=!same&&((!!job&&!online)||missing||need);
 $('load').textContent=same?'卸载模型':choice===state.selected&&!online?'加载模型':'切换并加载';
 $('result').textContent=(job?'['+names[state.target]+'] ':'')+(state.last||logs.at(-1)||'')+(missing?' · 请先补齐文件':need?' · 请先执行 SHA-256 校验':'');
 $('console').textContent=logs.join('\n')||'等待任务输出…';if($('follow').checked)$('console').scrollTop=$('console').scrollHeight;
 $('photo').disabled=!h?.images;$('photo').parentNode.style.opacity=h?.images?1:.45;$('photo').parentNode.title=h?.images?'JPEG / PNG，最多 6 MiB':'请开启图片理解并启动引擎';
}
function draw(){
 if(page!=='dash')return;const a=$('chart'),w=a.clientWidth,h=a.clientHeight,d=window.devicePixelRatio||1;a.width=w*d;a.height=h*d;const g=a.getContext('2d');g.scale(d,d);const max=Math.max(10,Math.ceil(Math.max(...samples)/10)*10);g.font='11px system-ui';g.fillStyle='#758699';
 for(let i=0;i<=4;i++){const y=10+i*(h-26)/4;g.strokeStyle='#e9eff2';g.beginPath();g.moveTo(38,y);g.lineTo(w,y);g.stroke();g.fillText(String(max*(4-i)/4),1,y+3)}
 if(!samples.some(x=>x!=null)){g.textAlign='center';g.fillText('引擎就绪后开始采样',w/2,h/2-10);return}
 g.strokeStyle='#009f83';g.lineWidth=2.5;g.beginPath();let gap=true;samples.forEach((v,i)=>{if(v==null){gap=true;return}const x=38+(w-40)*(60-samples.length+i)/59,y=h-16-(h-26)*v/max;if(gap)g.moveTo(x,y);else g.lineTo(x,y);gap=false});g.stroke()
}
window.onresize=draw;
$('photo').onchange=()=>$('filename').textContent=$('photo').files[0]?.name||'';
$('clear').onclick=()=>{if(controller)return;history=[];$('thread').replaceChildren();$('ask').reset();$('filename').textContent=''};
$('prompt').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('ask').requestSubmit()}};
function bubble(cls){const n=el('div');n.className='bubble '+cls;$('thread').append(n);$('thread').scrollTop=$('thread').scrollHeight;return n}
$('ask').onsubmit=async e=>{
 e.preventDefault();if(controller){controller.abort();return}
 const text=$('prompt').value.trim(),file=$('photo').files[0];if(!text&&!file)return;
 if(!state.health?.loaded)return note('请先在控制台启动引擎并等待就绪');
 if(file&&(!state.health.images||file.size>6*1024*1024||!['image/jpeg','image/png'].includes(file.type)))return note('请开启图片理解，使用不超过 6 MiB 的 PNG 或 JPEG');
 controller=new AbortController();$('send').textContent='停止';let answer;
 try{
 let content=text;const user=bubble('user');user.textContent=text;
 if(file){const url=await new Promise((ok,fail)=>{const r=new FileReader();r.onload=()=>ok(r.result);r.onerror=fail;r.readAsDataURL(file)});const img=el('img');img.src=url;user.prepend(img);content=[{type:'image_url',image_url:{url}},{type:'text',text:text||'描述这张图片'}]}
 $('prompt').value='';$('photo').value='';$('filename').textContent='';
 const msg={role:'user',content};answer=bubble('');const thinking=el('small'),body=el('span','正在生成…');answer.append(thinking,body);
 const r=await api('chat',{messages:history.concat(msg),effort:$('effort').value});
 const reader=r.body.pipeThrough(new TextDecoderStream()).getReader();let pending='',result='',finished=false;
 while(true){const {done,value}=await reader.read();if(done)break;pending+=value;const lines=pending.split('\n');pending=lines.pop();
 for(let line of lines){if(!line.startsWith('data:'))continue;line=line.slice(5).trim();if(line==='[DONE]'){finished=true;continue}const part=JSON.parse(line);if(part.error)throw Error(part.error.message);const chunk=part.choices?.[0]?.delta||{};if(chunk.reasoning_content)thinking.textContent+=chunk.reasoning_content;result+=chunk.content||'';body.textContent=result;$('thread').scrollTop=$('thread').scrollHeight}}
 if(!finished)throw Error('响应中断');if(result)history.push(msg,{role:'assistant',content:result});else body.textContent='未生成正文，请尝试降低思考强度。'
 }catch(err){(answer||bubble('')).append(el('p',err.name==='AbortError'?'已停止':err.message))}
 finally{controller=null;$('send').textContent='发送 ↑'}
};
