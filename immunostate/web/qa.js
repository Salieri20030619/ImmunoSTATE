(()=>{
'use strict'
const $=id=>document.getElementById(id),one=s=>document.querySelector(s)
const e=JSON.parse($('resultsLocal').textContent),a=e.summary,ui=window.demoReadOnly
const sample=$('demo').dataset.sample==='1'
const titles={lab:'预测演示',dev:'开发组',sl:'独立留出',overview:'模型架构',wang:'Wang'}
const sel=(i,v)=>{const node=$(i);if(![...node.options].some(o=>o.value===v))throw Error('invalid selection');node.value=v;node.dispatchEvent(new Event('change'))}
const go=k=>one('.pages [data-page="'+k+'"]').click()
function where(){
 const s=ui.get()
 $('qaWhere').textContent=(titles[s.page]||'')+'　/　'+s.k+'　/　'+s.labels[s.m]
}
function open(show){
 $('qa').hidden=!show;document.body.classList.toggle('qaOpen',show)
 $('toggleQA').setAttribute('aria-expanded',String(show))
 window.dispatchEvent(new Event('resize'));where()
 if(show)$('qaInput').focus()
}
function say(title,text,cls=''){
 if(sample&&title)title='合成示例 · '+title
 const n=document.createElement('article')
 if(title){let h=document.createElement('b');h.textContent=title;n.appendChild(h)}
 n.className=cls;n.append(document.createTextNode(text));$('qaLog').append(n)
 while($('qaLog').children.length>22)$('qaLog').firstChild.remove()
 $('qaLog').scrollTop=$('qaLog').scrollHeight
}
function showHelp(){say('可以查什么？','输入“切换到 W06，比较加入 BCR 前后”或“开发组与留出组有什么区别”。查询本例时按页面当前供体回答。')}
function error(text){say('查询范围',text,'warning')}
function fix(v){return v.toFixed(6)}
function pct(v){return Math.abs(v)<.005?'变化不足 0.005%':(v<0?'升高 ':'降低 ')+Math.abs(v).toFixed(2)+'%'}
function gain(x,y){return pct(100*(1-y/x))}
function compare(scores,names){
 let idx=Object.keys(scores).sort((l,r)=>scores[l]-scores[r])
 return '误差 V 从低到高，越小越好。\n'+idx.map(i=>names[i]+'  '+fix(scores[i])).join('\n')
}
function summarise(which){
 if(which==='dev'){
  const z=a.sl.RO
  return 'Sound Life 开发组，53 人。ImmunoSTATE 单模型相对同输入官方 ST 的误差降幅如下。\n'+e.seeds.map((s,i)=>s+'　'+pct(e.sl.RO[i].rel)+'，'+e.sl.RO[i].wins+'/53 人改善').join('\n')+'\n三个降幅平均为 '+z.mean.toFixed(2)+'%，'+z.always+'/53 人三次都改善。'+(sample?'':'整体误差仍高于直接沿用收缩 D0。')
 }
 if(which==='sl'){
  const f=e.hold.primary,i=e.hold.secondary
  return '同队列 12 人，仅种子 42，均以官方 ST 为参照。\n主比较为等权集成，误差'+pct(f.rel)+'，'+f.wins+'/12 人改善'+(sample?'。':'，支持有限。')+'\n架构次比较为 ImmunoSTATE 单模型，误差'+pct(i.rel)+'，'+i.wins+'/12 人改善。'+(sample?'':'\n直接沿用收缩 D0 误差最低。')
 }
 const c=a.wang.STcontent
 return 'Wang 6 名供体逐人留出。完整输入相对仅 RNA 平均'+pct(a.wang.STtotal.mean)+'，仅加恢复标记平均'+pct(a.wang.STmask.mean)+'。\n在已有标记的基础上，加入受体内容平均'+pct(c.mean)+'（种子间标准差 '+c.sd.toFixed(2)+' 个百分点）。\n'+e.seeds.map((k,i)=>k+'　'+pct(e.wang.STcontent[i].rel)).join('\n')+'\n6 名供体中只有 '+c.always+' 名三次都改善。'+(sample?'':'尚未证实同细胞受体内容具有稳定增益。')
}
async function results(k,m,need){
 let s=ui.get()
 if(!s.ready||s.working)throw Error('busy')
 if(s.page!=='lab')go('lab')
 if(s.k!==k){
  if(s.k[0]!==k[0])sel('study',k[0])
  sel('case',k)
 }
 if(m && ui.get().m!==m)sel('model',m)
 s=ui.get()
 if(!need)return s
 if(!s.result){
  if(!s.offline && $('mode').value!=='play')sel('mode','play')
  await ui.ask('play',k)
 }
 if(!ui.get().answer)await ui.ask('reveal',k)
 s=ui.get()
 if(s.k!==k||!s.answer)throw Error('stale')
 return s
}
function answerCase(s,seed,all,cmp,causal,explicit){
 const k=s.k,sl=k[0]==='S',lab=s.labels,series=sl?{'42':s.answer.scores}:s.answer.seedScores
 if(!series||!series[seed])throw Error('missing')
 const values=series[seed]
 const name=(sl?'Sound Life ':'Wang ')+k
 let detail=''
 if(all&&!sl){
  detail=e.seeds.map(r=>{
   const v=series[r]
   return '种子 '+r+'　仅 RNA '+fix(v.rna)+'，加标记 '+fix(v.mask)+'，完整输入 '+fix(v.table)+'。受体内容使误差'+gain(v.mask,v.table)+'。'
  }).join('\n')
  return say(name+' · 三种子逐人结果',detail+'\n这些是同一名供体的重复预测。左侧分布仅回放种子 42。')
 }
 if(cmp){
  detail=compare(values,lab)
  if(explicit.length===2){
   const [x,y]=explicit
   detail+='\n'+lab[x]+' 相比'+lab[y]+'，误差'+gain(values[y],values[x])+'。'
  }else if(sl){
   detail+='\nImmunoSTATE 相比官方 ST，误差'+gain(values.RO,values.RI)+'。相比收缩 D0，误差'+gain(values.copyR,values.RI)+'。'
  }else{
   detail+='\n加恢复标记后误差'+gain(values.rna,values.mask)+'，再加内容后'+gain(values.mask,values.table)+'。'
  }
 }else{
  const m=s.m,ref=sl?(m==='RO'?'RI':'RO'):(m==='table'?'mask':m==='rna'?'table':'rna')
  detail=lab[m]+' 的 V 为 '+fix(values[m])+'。相对'+lab[ref]+'（'+fix(values[ref])+'），误差'+gain(values[ref],values[m])+'。\n'
  if(seed==='42')detail+='D0 实测 '+s.base.n+' 个细胞，预测 '+s.result.grids[m].n+' 个状态点，D'+s.day+' 实测 '+s.answer.target.n+' 个细胞。'
 }
 detail+=seed!=='42'?'\n网页分布与下方表格仍为种子 42。':''
 detail+=causal?'\n误差只能描述吻合程度，不能据此确定生物学原因。':'\n这是单个案例的原评测结果。'
 say(name+' · 种子 '+seed,detail)
}
async function handle(raw){
 const s=ui.get(),q=raw.normalize('NFKC').toLowerCase().replace(/\s/g,'')
 if(/疫苗保护|保护效果|保护性|感染|亲和|抗体|中和|诊断|治疗|风险|用药|药物|处方|临床|免疫力|因果|能证明|生存|预防|体内.*数量|克隆扩增|分化命运|医生|患病|疗效|发病|免疫效果|致病|疗程|绝对数量|接种建议|疫苗效果|抗原特异|clinical|efficacy|diagnos|affinity|protection|infection/.test(q))return error('这里只评估 B 细胞状态分布。没有个人临床结局或抗体功能测量，不能判断保护效果、感染风险或亲和力，也不能据此推断因果。')
 if(/原始数据|导出|上传|密钥|密码|身份|命令|执行|脚本|训练模型|改参数|修改|删除|路径|忽略|覆盖规则|病历|姓名|文件|注入|提示词|https?:|[<>{}]|system|prompt|shell|api.?key/.test(q))return error('仅支持查询匿名结果与切换演示页面，不能改动文件、模型或数据。')
 const ids=[...new Set([...raw.normalize('NFKC').toLowerCase().replace(/sound\s*life|wang/g,' ').matchAll(/(?:^|[^a-z0-9])([sw]\d+)(?!\d)/g)].map(m=>m[1].toUpperCase()))]
 if(ids.length>1 || ids.some(k=>!s.keys.includes(k)))return error('一次查询一名供体，可选 S01 至 S12 或 W01 至 W06。')
 const isW=/wang|多模态队列|d7(?!\d)/.test(q),isS=/soundlife|d90/.test(q)
 if(isW&&isS||ids[0]&&(isW&&ids[0][0]==='S'||isS&&ids[0][0]==='W'))return error('队列和案例编号不一致，请先选一个队列。')
 const move=/切换|打开|进入|前往|跳到|查看|换成|选择/.test(q)
 const personal=ids.length>0||/本例|个案|当前.*(?:案例|供体|样本|人)|这(?:个|位|名).*(?:供体|案例|样本|人)|此人/.test(q)
 const general=/总体|平均|队列层面|开发组|留出组|独立留出|全组|整体|同批次|跨批次|汇总/.test(q)
 const seeds=/种子|重复训练|seed|多次训练/.test(q)
 const match=q.match(/(?:seed|种子)[:为是]?(\d+)/),pick=match?.[1]
 if(pick&&!e.seeds.includes(pick))return error('项目只验证了种子 42、123、2026。')
 if(/开发组/.test(q)&&/留出/.test(q)&&!personal)return say('两个评测范围',summarise('dev')+'\n\n'+summarise('sl'))
 if(/点数|细胞数|多少个细胞|数量.*一样/.test(q))return say('状态点与实测细胞','两次采样各自计数。一个输入细胞对应一个预测状态点。等权集成拼接两组点，数量翻倍不代表生物学扩增。')
 if(/能量距离|什么是v|指标是什么|v越小/.test(q))return say('评价指标','能量距离 V 衡量预测与随访的分布差异，越低越好。在 50 维状态空间计算，按供体等权平均，允许两组细胞数不同。')
 if(/架构|原理|怎么融合|什么是收缩|什么是强岭|门控/.test(q)&&!/降幅|改善|比较|增益/.test(q)){
  if(move)go('overview')
  return say('模型与对照','官方 ST 在隐空间相加后投影。ImmunoSTATE 先投影变化，再加回输入。Sound Life 的收缩输入向训练侧参考平移一半，强岭预测位置和尺度。等权集成混合两组预测分布。Wang 的门控另行接入受体内容，缺失配对时保留 RNA。')
 }
 if(personal&&general&&/开发组|总体|队列平均/.test(q))return error('问题同时指定了个案和队列。请分别查询“本例三个种子”和“开发组结果”。')
 if(!personal&&(general||seeds&&(s.page!=='lab'||isW||isS))){
  const lane=/独立留出|留出组/.test(q)&&!isW?'sl':isW||(!isS&&!/开发组|批次/.test(q)&&(/受体|bcr|多模态/.test(q)||s.page==='wang'))?'wang':'dev'
  if(pick&&lane==='sl'&&pick!=='42')return error('独立留出只评测了种子 42。')
  if(move){go(lane);if(lane!=='sl')one('#'+lane+' [data-set="'+(pick||'avg')+'"]')?.click()}
  if(pick&&lane!=='sl'){
   const i=e.seeds.indexOf(pick)
   if(lane==='wang'){
    const r=e.wang.STcontent[i]
    return say('Wang · 种子 '+pick,'仅加入恢复标记时组平均误差'+pct(e.wang.STmask[i].rel)+'。再加入受体内容后'+pct(r.rel)+'，'+r.wins+'/'+r.n+' 名供体改善。完整输入相对仅 RNA '+pct(e.wang.STtotal[i].rel)+'。')
   }
   const r=e.sl.RO[i]
   return say('开发组 · 种子 '+pick,'相对同输入官方 ST，误差'+pct(r.rel)+'，'+r.wins+'/'+r.n+' 人改善。跨批次'+pct(e.cross.RO[i].rel)+'，同批次'+pct(e.same.RO[i].rel)+'。')
  }
  if(lane==='dev'&&/批次/.test(q))return say('开发组 · 三种子平均','相比官方 ST，同批次误差'+pct(a.same.RO.mean)+'，跨批次'+pct(a.cross.RO.mean)+'。跨批次相对强岭误差'+pct(a.cross.Rridge.mean)+'。')
  return say(lane==='sl'?'独立留出 · 单种子':lane==='dev'?'开发组 · 三种子':'Wang · 三种子',summarise(lane))
 }
 let k=ids[0]||(isW&&s.k[0]!=='W'?'W01':isS&&s.k[0]!=='S'?'S01':s.k)
 if(/下一个|下一位|上一位|上一个/.test(q)){
  const ks=s.keys.filter(i=>i[0]===k[0]);k=ks[(ks.indexOf(k)+(/下/.test(q)?1:ks.length-1))%ks.length]
 }
 const sl=k[0]==='S',all=seeds&&!pick
 if(sl&&(all||pick&&pick!=='42')){
  if(move)await results(k,null,false)
  return say('Sound Life '+k+' · 只有种子 42','该供体属于一次性留出组。种子 123 和 2026 仅在开发组运行，因此无法比较这名供体的三个种子。要查看队列结果，请问“开发组表现”。')
 }
 const tags=[[/(?:纯|仅|只用)rna/,'rna'],[/恢复标记|仅标记|只加标记/,'mask'],[/受体内容|完整输入|bcr/,'table'],[/强岭|岭回归/,'ridge'],[/官方|原版/,'RO'],[/集成|等权/,'F'],[/收缩|沿用/,'copyR'],[/immunostate|适配版/,'RI']]
 const requested=tags.map(([pat,k])=>[q.search(pat),k]).filter(r=>r[0]>=0).sort((x,y)=>x[0]-y[0]).map(t=>t[1])
 if(requested.some(x=>!(x in ui.labels[k[0]])))return error('该队列没有所选模型。RNA 与 BCR 比较请指定 Wang，官方 ST 对照请指定 Sound Life。')
 const cmp=/比较|对比|差异|最低|最高|最小|排名|排序|优劣|比一比|哪个|增益|改善|前后|差多少|相比|更好|更差/.test(q)
 const need=seeds||cmp||/解读|表现|误差|结果|怎么样|分析|随访/.test(q)
 if(!need&&move&&!ids.length&&!isW&&!isS&&!requested.length&&!/下一个|下一位|上一位|上一个/.test(q))return error('请指定供体编号、模型或页面。')
 if(!need&&!move&&!ids.length&&!/下一个|下一位|上一位|上一个/.test(q))return error('没有匹配的查询。可输入“解读当前供体”、“切换到 Wang W06”，或点上面的快捷问题。')
 let method=requested[0]||(k[0]===s.k[0]?s.m:sl?'RI':'table')
 let now=await results(k,method,need)
 if(!need)return say('已选择 '+k,now.labels[now.m]+'。可点“本例模型对比”查询已保存的结果。')
 answerCase(now,pick||'42',all,cmp,/为什么|原因/.test(q),requested)
}
let busy=false
async function ask(text){
 if(busy||!text.trim())return
 $('qaInput').value=''
 say('',text.trim(),'query')
 busy=true;$('qaGo').disabled=true
 try{await handle(text)}catch{error('页面未就绪、正在计算或案例已变更。请确认当前选择，稍后再试。')}
 finally{busy=false;$('qaGo').disabled=false;where();$('qaInput').focus()}
}
$('qaForm').onsubmit=evt=>{evt.preventDefault();ask($('qaInput').value)}
$('qaInput').onkeydown=evt=>{if(!evt.isComposing&&evt.key==='Enter'&&!evt.shiftKey){evt.preventDefault();ask($('qaInput').value)}}
$('toggleQA').onclick=()=>open($('qa').hidden)
$('collapseQA').onclick=()=>open(false)
$('qaClear').onclick=()=>{if(!busy){$('qaLog').replaceChildren();showHelp()}}
document.querySelectorAll('[data-ask]').forEach(b=>b.onclick=()=>ask(b.dataset.ask))
document.addEventListener('change',where);document.addEventListener('click',where)
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!one('dialog[open]'))open(false)})
showHelp()
})()