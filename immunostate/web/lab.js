(()=>{
const $=id=>document.getElementById(id),bank=JSON.parse($('bank').textContent),offline=!!bank.S01.target
const labels={S:{RI:"ImmunoSTATE",RO:"官方 ST",F:"固定等权融合",ridge:"强岭回归",copyR:"沿用收缩 D0"},W:{rna:"仅 RNA",mask:"RNA + 恢复标记",table:"RNA + 标记 + 受体内容"}}
const sample=$('demo').dataset.sample==='1'
let id=0,result=null,answer=null,working=false,timer,timeout,ready=offline
const key=()=>$('case').value,study=()=>$('study').value,model=()=>$('model').value
const mode=()=>offline?'play':$('mode').value
function notice(message){$('notice').textContent=message}
function lock(y){
 working=y
 for(let f of ['study','case','mode','execute','model'])$(f).disabled=y||(!ready&&f==='execute')
 $('show').disabled=y||!result||!!answer
 $('notice').classList.toggle('busy',y)
 if(!y){clearInterval(timer);clearTimeout(timeout)}
}
function options(node,items){node.replaceChildren(...Object.keys(items).map(k=>new Option(items[k],k)))}
function setup(){
 let sl=study()==='S'
 $('lab').classList.toggle('violet',!sl)
 options($('case'),Object.fromEntries(Object.keys(bank).filter(k=>k[0]===study()).map(k=>[k,'供体 '+k])))
 options($('model'),labels[study()])
 if(!sl)$('model').value='table'
 $('taskinfo').textContent=sl?'SOUND LIFE　 /　 种子 42　 /　 D0 → D90　 /　 RNA':'WANG　 /　 种子 42　 /　 D0 → D7　 /　 RNA + BCR'
 $('brief').innerHTML=sl?'<b>同队列演示</b>此处为种子 42 的单模型演示。模型由 53 名开发供体训练。12 名演示供体已经完成一次性评测。D0 图展示收缩前的起点，模型输入按训练参考收缩。':'<b>逐人留出</b>此处使用种子 42。每名供体使用另外 5 人训练的模型。未恢复配对受体的细胞保留 RNA。不同供体使用不同的投影，不能直接比较位置。'
 if(sample)$('brief').innerHTML='<b>合成示例</b>点云和分数由程序分别生成，仅用于演示操作，不代表研究结果。'
 reset()
}
function reset(){
 id++;result=null;answer=null;lock(false)
 $('flag').textContent=sample?'合成示例':offline?'离线回放':mode()==='play'?'结果回放':'实时推理'
 $('flag').dataset.replay=mode()==='play'?'yes':'no'
 $('execute').textContent=mode()==='live'?'运行预测':'回放预测'
 $('show').textContent='显示真实随访'
 notice(mode()==='live'?'仅使用 D0。运行后可直接切换模型，再揭示同一供体的真实随访。':'读取原评测保存的分布，无需运行模型。请先回放预测，再查看真实随访。')
 draw()
}
const palette=[[241,246,248],[157,221,218],[54,158,159],[20,98,133],[9,46,77]]
function heat(n){
 let t=Math.min(4,Math.sqrt(n/.01)*4),i=Math.min(3,Math.floor(t)),r=t-i
 return 'rgb('+palette[i].map((v,j)=>Math.round(v*(1-r)+palette[i+1][j]*r)).join(',')+')'
}
function chart(el,value){
 let w=el._detail||el.clientWidth,h=el._detail||el.clientHeight
 if(!w||!h)return
 let px=Math.max(2,devicePixelRatio)
 el.width=Math.round(w*px);el.height=Math.round(h*px)
 let c=el.getContext('2d');c.scale(px,px)
 let mini=w<175, s=Math.floor(Math.min(h-(mini?4:50),w-(mini?4:65))),l=Math.floor((w-s)/2)+(mini?0:13),top=mini?Math.floor((h-s)/2):13
 c.fillStyle=heat(0);c.fillRect(l,top,s,s)
 value.bins.forEach((n,j)=>{
  if(!n)return
  let a=j%48,b=47-Math.floor(j/48)
  c.fillStyle=heat(n/value.n)
  c.fillRect(l+a*s/48,top+b*s/48,s/48+.3,s/48+.3)
 })
 c.strokeStyle='#bad0d7';c.strokeRect(l,top,s,s)
 if(mini)return
 c.font="13px Arial";c.fillStyle='#486574';c.textAlign='center'
 for(const i of [-5,0,5]){
  c.fillText(i,l+(i+5)*s/10,top+s+17)
  c.fillText(i,l-13,top+s-(i+5)*s/10+4)
 }
 c.fillText('PC1  /  SD',l+s/2,top+s+33)
 c.translate(l-28,top+s/2);c.rotate(-Math.PI/2);c.fillText('PC2  /  SD',0,0)
}
function pane(name,d,desc,step,predicted){
 let tile=document.createElement('div')
 tile.className='tile'
 tile.innerHTML='<div class="tiletop"><b>'+name+'</b><small>'+(d?d.n.toLocaleString()+(predicted?' 个状态点':' 个细胞'):'')+'</small></div><div class="tilebox">'+(d?'<canvas></canvas>':'<div class="pending"><i>'+step+'</i>'+desc+'</div>')+'</div>'
 $('panes').append(tile)
 if(d){let can=tile.querySelector('canvas');can.setAttribute('aria-label',name+' · 分布密度');can.title='边缘合并 '+d.edge+' 个点';can._value=d;chart(can,d)
  {
   can.tabIndex=0;can.style.cursor="zoom-in";can.role='button'
   can.onclick=()=>{let big=document.createElement('canvas');big._detail=440;chart(big,d);$('full').src=big.toDataURL();$('full').alt=name;$('large').classList.add('single');$('large').onclose=()=>$('large').classList.remove('single');$('large').showModal()}
   can.onkeydown=e=>{if(e.key==='Enter'||e.key===' ')can.click()}
  }}
}
function draw(){
 let k=key(),v=bank[k],m=model()
 $('sampling').textContent=m==='F'?'两组预测点等权合并，点数翻倍不代表细胞扩增。':'每个输入细胞对应一个预测状态点，点数不代表未来细胞总数。'
 if(!v)return
 $('panes').replaceChildren()
 pane('D0 · 实测',v.base)
 pane('D'+v.day+' · 预测',result?.grids[m],working?'正在生成预测':mode()==='live'?'点击运行预测':'点击回放预测','1',true)
 pane('D'+v.day+' · 实测',answer?.target,result?'点击显示真实随访':'预测完成后可查看','2')
 $('scoreboard').hidden=!answer
 $('scores').replaceChildren()
 if(answer)for(let [code,name]of Object.entries(labels[study()])){
  let cell=document.createElement('div');if(code===m)cell.className='chosen'
  cell.innerHTML=name+'<b>'+answer.scores[code].toFixed(6)+'</b>';$('scores').append(cell)
 }
}
window.demoReadOnly={
 labels,
 get:()=>({offline,page:document.querySelector('.view:not([hidden])').id,k:key(),m:model(),keys:Object.keys(bank),labels:labels[study()],working,ready,result,answer,day:bank[key()].day,base:bank[key()].base}),
 ask:(action,k)=>new Promise((resolve,reject)=>{
  if(!['play','reveal'].includes(action)||working||!ready||key()!==k)return reject()
  send(action)
  let n=0
  function done(){
   if(key()!==k||++n>180)return reject()
   if(working){setTimeout(done,80);return}
   if(action==='play'?!!result:!!answer)resolve()
   else reject()
  }
  done()
 })
}

function receive(r){
 if(r.id!==id||r.key!==key())return
 if(r.error){lock(false);draw();notice('实时推理未完成或一致性检查未通过。可重试，或手动选择结果回放。');return}
 if(r.action==='reveal'){
  answer=r;$('show').textContent='随访已显示'
  notice((mode()==='live'?'本次推理已与冻结预测核对。':'已回放原预测。')+'随访仅作事后对照，误差来自原评测，不参与本次推理。')
 }else{
  result=r
  notice(r.action==='live'?'实时推理完成，用时 '+r.seconds+' 秒。50 维输出与原预测逐字节一致。可切换方法或显示真实随访。':'已载入原评测预测。可切换方法或显示真实随访。')
 }
 lock(false);draw()
}
function send(action){
 if(working||!ready)return
 if(action!=='reveal'){id++;result=null;answer=null;$('show').textContent='显示真实随访'}
 let k=key(),req={key:k,id,action}
 lock(true);draw()
 if(offline){
  let v=bank[k];receive({...req,...(action==='reveal'?{target:v.target,scores:v.scores,seedScores:v.seedScores}:{grids:v.grids})});return
 }
 let start=Date.now()
 function refresh(){notice(action==='live'?'正在使用 '+k+' 的 D0 运行冻结模型，已等待 '+Math.floor((Date.now()-start)/1000)+' 秒。随访数据未提供给模型。':'正在读取已保存的结果…')}
 refresh();timer=setInterval(refresh,1000)
 timeout=setTimeout(()=>{id++;lock(false);draw();notice('连接超时。请重新加载，或使用离线回放。')},187000)
 Shiny.setInputValue('command',req,{priority:'event'})
}
$('study').onchange=setup;$('case').onchange=reset;$('mode').onchange=reset;$('model').onchange=draw
$('execute').onclick=()=>send(mode());$('show').onclick=()=>send('reveal')
const resize=()=>document.querySelectorAll('#panes canvas').forEach(el=>chart(el,el._value))
new ResizeObserver(resize).observe($('panes'))
setup()
if(!offline){
 function connect(){
 if(!window.Shiny?.addCustomMessageHandler){setTimeout(connect,80);return}
 Shiny.addCustomMessageHandler('forecast',receive)
 function init(){if(!Shiny.shinyapp?.isConnected()){setTimeout(init,100);return}document.querySelectorAll('.switch [data-key][aria-pressed="true"]').forEach(b=>Shiny.setInputValue(b.dataset.task+'_pair',b.dataset.key,{priority:'event'}));ready=true;lock(false)}
 init()
 }
 connect()
}
})()