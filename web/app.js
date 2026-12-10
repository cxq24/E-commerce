'use strict';
const $ = (selector, root = document) => root.querySelector(selector);
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const metricNames = {price:'价格',review:'评价表现',dispatch:'发货速度'};
const metricDescriptions = {price:'含运费总价更低',review:'平台评价证据更好',dispatch:'预计发货更快'};
const stateNames = {eligible:'已核实',pending:'待补充',excluded:'已排除'};
const state = {view:'new',task:null,tasks:[],filter:'all',primary:null,secondary:null,method:'image',imageData:'',busy:false};
let toastTimer;

function icon(name, size=18) {
  const paths = {
    box:'<path d="m3 7 9-4 9 4-9 4-9-4Z"/><path d="M3 7v10l9 4 9-4V7M12 11v10M7.5 5l9 4"/>',
    plus:'<path d="M12 5v14M5 12h14"/>',
    grid:'<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    check:'<path d="m5 12 4 4L19 6"/>',
    chevron:'<path d="m9 5 7 7-7 7"/>',
    arrow:'<path d="M4 12h16m-6-6 6 6-6 6"/>',
    info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v.1"/>',
    image:'<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="8" cy="8" r="1.5"/><path d="m21 15-5-5L5 21"/>',
    upload:'<path d="M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5"/>',
    price:'<path d="m4 4 7 0 10 10-7 7L4 11V4Z"/><circle cx="8" cy="8" r="1"/>',
    review:'<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9L12 3Z"/>',
    dispatch:'<path d="M3 6h11v11H3V6Zm11 4h4l3 4v3h-7"/><circle cx="7" cy="18" r="2"/><circle cx="18" cy="18" r="2"/>',
    clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    shield:'<path d="M12 3 4 6v6c0 5 8 9 8 9s8-4 8-9V6l-8-3Z"/><path d="m8 12 3 3 5-5"/>',
    file:'<path d="M14 3H5v18h14V8l-5-5Z"/><path d="M14 3v6h5M8 13h8M8 17h5"/>',
    copy:'<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V3H3v13h5"/>',
    close:'<path d="m6 6 12 12M6 18 18 6"/>',
    help:'<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 1 1 5 2c-2 1-2 2-2 3m0 3v.1"/>',
    chat:'<path d="M21 11a8 8 0 0 1-8 8H8l-5 3V6a3 3 0 0 1 3-3h7a8 8 0 0 1 8 8Z"/><path d="M7 8h10M7 12h7"/>',
    download:'<path d="M12 3v13m-5-5 5 5 5-5M4 16v5h16v-5"/>',
    refresh:'<path d="M20 8a8 8 0 1 0 1 7M20 3v5h-5"/>',
    sliders:'<path d="M3 6h7m4 0h7M3 18h7m4 0h7M3 12h12m4 0h2"/><circle cx="12" cy="6" r="2"/><circle cx="17" cy="12" r="2"/><circle cx="12" cy="18" r="2"/>',
    external:'<path d="M14 3h7v7m0-7L10 14M10 3H3v18h18v-7"/>',
  };
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths[name] || paths.box}</svg>`;
}
function productDrawing(size=80, variant=0) {
  const colors = ['#b1c4b7','#c0c8b5','#b5c7c8','#c9beaa'];
  const color = colors[variant % colors.length];
  return `<svg width="${size}" height="${size}" viewBox="0 0 100 100" fill="none" aria-hidden="true"><ellipse cx="51" cy="80" rx="35" ry="6" fill="#dbe3dc" opacity=".65"/><path d="m20 37 44-9 19 13-43 10-20-14Z" fill="#e3eae3" stroke="${color}"/><path d="m23 43 17 12 40-9-3 28-39 10-13-12-2-29Z" fill="#e1e8df" fill-opacity=".8" stroke="${color}" stroke-width="1.3"/><path d="m40 55-2 29m-9-37 36-8m-35 21 8 5m9-4 26-6" stroke="${color}"/><path d="m18 34 46-10 21 14v7L39 57 18 41v-7Z" fill="#f0f3eb" stroke="${color}" stroke-width="1.5"/><path d="m18 34 22 15 45-11M40 49v8" stroke="${color}"/><path d="m36 34 18-4 7 4-17 4-8-4Z" fill="${color}" opacity=".55"/></svg>`;
}
function formatMoney(value) {return value == null ? '待核实' : Number(value).toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2});}
function dateLabel(value) {return value ? new Date(value).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}) : '—';}
function notice(text, type='') {return `<div class="notice ${type}">${icon('info',15)}<div>${text}</div></div>`;}
function notify(message, error=false) {const el=$('#toast');el.textContent=message;el.className='show'+(error?' error':'');clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.className='',4500);}
async function api(path, data) {
  const response=await fetch(path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const result=await response.json();
  if (!response.ok) throw new Error(result.error || '操作失败，请稍后重试');
  return result;
}
async function copy(text) {
  try {await navigator.clipboard.writeText(text);notify('已复制');}
  catch {showModal('复制内容',`<p>当前浏览器不支持自动复制，请选中以下内容复制。</p><textarea class="code" readonly>${esc(text)}</textarea>`, `<button class="btn" data-action="close">关闭</button>`);}
}
function showModal(title, body, footer='') {
  $('#modal-content').innerHTML=`<div class="modal-head"><h2 id="modal-title">${esc(title)}</h2><button class="icon-button" data-action="close" aria-label="关闭弹窗">${icon('close')}</button></div><div class="modal-body">${body}</div>${footer?`<div class="modal-footer">${footer}</div>`:''}`;
  if (!$('#modal').open) $('#modal').showModal();
}
async function refreshTasks(){state.tasks=await api('/api/tasks');}
async function openTask(id, view='compare') {
  state.task=await api(`/api/tasks/${id}`);state.view=view;state.filter='all';localStorage.setItem('sourcing:last',id);await refreshTasks();render();
}
function modeTag(task){return `<span class="source-badge ${task.mode}">${task.mode==='demo'?'示例数据 · 非真实报价':(task.candidates?.length?'真实采购 · 已导入候选':'真实采购 · 待浏览器采集')}</span>`;}

function shell(body) {
  const plans=state.tasks.filter(t=>t.status==='confirmed').length;
  return `<div class="layout"><aside class="sidebar"><div class="brand"><div class="logo">${icon('box',23)}</div><div><strong>选物</strong><small>SOURCING STUDIO</small></div></div><div class="nav-label">采购工作空间</div><button class="nav ${state.view==='new'?'active':''}" data-action="new" aria-label="新建采购">${icon('plus',17)}<span>新建采购</span></button><button class="nav ${state.view==='compare'?'active':''}" data-action="compare-nav" aria-label="候选比较">${icon('grid',17)}<span>候选比较</span></button><button class="nav ${state.view==='plans'?'active':''}" data-action="plans-nav" aria-label="采购方案">${icon('file',17)}<span>采购方案</span><span class="count">${plans}</span></button><div class="history"><div class="nav-label">最近采购单</div>${state.tasks.slice(0,12).map(t=>`<button class="task-link ${state.task?.id===t.id?'selected':''}" data-action="open-task" data-id="${t.id}" title="${esc(t.title)}"><span class="task-dot"></span>${esc(t.title)}${t.mode==='demo'?' · 示例':''}</button>`).join('') || '<p class="small muted" style="padding:0 13px">第一份好方案，从这里开始。</p>'}</div><div class="sidebar-bottom"><div class="local-pill"><span class="status-dot"></span>采购单已保存在此工作台</div><p>v0.1.1 · 图搜优先</p></div></aside><div class="workspace"><header class="topbar"><div class="breadcrumbs">采购工作空间 ${icon('chevron',11)} <strong>${state.view==='new'?'新建采购':state.view==='plans'?'采购方案':'候选比较'}</strong></div><div class="top-actions"><span class="platform">1688</span><span class="version">选品原型</span><button class="icon-button" data-action="help" aria-label="使用说明">${icon('help',19)}</button></div></header><main id="main" class="content">${body}<footer class="page-footer"><span>把选择留给你，把比较交给选物。</span><span>当前支持选品与方案保存 · 不自动发消息、加购或下单</span></footer></main></div></div>`;
}
function heading(title, subtitle, actions='') {return `<div class="page-heading"><div><div class="eyebrow">MAKE ROOM FOR BETTER CHOICES</div><h1>${title}</h1><p>${subtitle}</p></div><div class="heading-actions">${actions}</div></div>`;}
function steps(current) {return `<nav class="steps" aria-label="采购步骤">${[['new','采购需求'],['compare','候选比较'],['plans','确认方案']].map(([id,label],i)=>`<button class="step ${current===id?'active':''}" data-action="step" data-view="${id}" ${id!=='new'&&!state.task?'disabled':''}><span>${i+1}</span>${label}</button>`).join('')}</nav>`;}
function preferenceChoices(primary, secondary, target='form') {
  const choice=(metric, priority, selected)=>`<button type="button" class="choice" data-action="priority" data-target="${target}" data-priority="${priority}" data-metric="${metric}" aria-pressed="${selected===metric}"><span class="choice-icon">${icon(metric,20)}</span><span><strong>${metricNames[metric]}</strong><small>${metricDescriptions[metric]}</small></span></button>`;
  return `<div class="preference-label"><span class="priority-index">1</span>你最看重什么？</div><div class="choice-grid" role="group" aria-label="最看重">${Object.keys(metricNames).map(m=>choice(m,'primary',primary)).join('')}</div><div class="preference-label"><span class="priority-index">2</span>其次看重什么？</div>${primary?`<div class="choice-grid" role="group" aria-label="其次看重">${Object.keys(metricNames).filter(m=>m!==primary).map(m=>choice(m,'secondary',secondary)).join('')}</div>`:'<div class="secondary-hint">先选一个最重要的，再选择其次重要的。</div>'}`;
}
function newView() {
  return heading('找到合适的，买得更有把握。','提供商品信息，点选两个侧重点，开始一次有依据的选择。',`<button class="btn" data-action="demo">${icon('grid',14)}体验示例</button>`)+steps('new')+`<div class="new-grid"><form id="request-form" class="panel form-panel"><div class="form-title"><span class="section-number">01</span><h2>你想采购什么？</h2><span class="muted">平台：1688</span></div><div class="method-tabs"><button type="button" class="method-tab ${state.method==='image'?'active':''}" data-action="method" data-method="image">图片 / 商品选品</button><button type="button" class="method-tab ${state.method==='repurchase'?'active':''}" data-action="method" data-method="repurchase">历史商品复购</button></div>${state.method==='image'?`<label class="upload-zone" id="upload-zone"><input type="file" id="image-upload" accept="image/png,image/jpeg,image/webp" aria-label="上传商品图片"><span id="image-preview">${state.imageData?`<img src="${esc(state.imageData)}" alt="待采购商品原图">`:`<span class="upload-icon">${icon('image',25)}</span>`}</span><strong id="upload-title">${state.imageData?'已选择原图，点击可更换':'拖入商品图片，或点击上传'}</strong><small>JPG / PNG / WebP · 最大 5 MB</small></label><p class="upload-help">有原图时优先使用1688以图搜图；图片搜索和页面操作由 WorkBuddy 技能执行。</p>`:notice('输入一个原购商品。WorkBuddy 将在你的1688历史订单中匹配规格；原报价和活动必须重新核实。')}<div class="form-row"><label class="field"><span>${state.method==='repurchase'?'原购商品名称':'商品名称'}<small>供搜索与核对</small></span><input name="title" type="text" maxlength="200" placeholder="例如：透明带盖收纳盒" required></label><label class="field"><span>采购数量</span><input name="quantity" type="number" min="1" max="100000" value="1" required></label></div><label class="field"><span>关键规格<small>先确认是否同款，再比较价格</small></span><textarea name="spec" maxlength="3000" required placeholder="例如：PP材质、28×18×15cm、透明带盖，不接受无盖款。每张采购单先比较一个规格目标。"></textarea></label><hr class="rule"><div class="form-title" style="margin-bottom:2px"><span class="section-number">02</span><h2>按你的侧重点来选</h2><span class="muted">只需点选两项</span></div><div id="form-preferences">${preferenceChoices(state.primary,state.secondary)}</div><div class="form-footer"><p>${icon('shield',12)} 原图和需求保存在工作台，不会自动上传给商家。</p><button class="btn primary" type="submit" id="start-button" ${!state.primary||!state.secondary?'disabled':''}>建立采购单 ${icon('arrow',15)}</button></div></form><aside class="panel side-guide"><div class="guide-hero"><div class="eyebrow">A LITTLE MORE CONSIDERED</div><h2>少一点纠结，<br>多一点确定。</h2><div class="illustration">${productDrawing(122)}</div></div><div class="guide-body"><div class="guide-point"><span>01</span><div><strong>先找到同款</strong><p>核对规格、起订量和采购数量，<br>最多保留10个候选，不为数量凑数。</p></div></div><div class="guide-point"><span>02</span><div><strong>再把信息问清楚</strong><p>页面先查，缺失再询价。<br>发货、规格、近期活动都有据可查。</p></div></div><div class="guide-point"><span>03</span><div><strong>最后按你的偏好推荐</strong><p>先比较最重要的一项，<br>相同时再比较其次重要的一项。</p></div></div></div><div class="guide-footer">想先看看比较结果？<br><button class="btn text small" data-action="demo" style="padding-left:0">体验8个示例商品 ${icon('arrow',12)}</button></div></aside></div>`;
}
function summary(task) {return `<section class="panel request-summary"><div class="product-visual">${task.imageData?`<img src="${esc(task.imageData)}" alt="采购商品原图">`:productDrawing(73)}</div><div class="request-info"><h3>${esc(task.title)} ${modeTag(task)}</h3><p>${esc(task.spec)}</p><p>采购 ${task.quantity} 件 · ${task.method==='repurchase'?'历史复购，需重新核实':'1688 站内选品'} · ${dateLabel(task.createdAt)}</p></div><div class="preference-pills"><span class="pref-pill">最看重 · ${metricNames[task.primary]}</span><span class="pref-pill secondary">其次 · ${metricNames[task.secondary]}</span></div><button class="btn small" data-action="preferences" ${task.plans.length?'disabled':''}>${icon('sliders',13)}调整偏好</button></section>`;}
function workflowNotice(task) {
  const flow=task.workflow;
  if(!flow||!['waiting_user','recheck_required','blocked'].includes(flow.state))return '';
  const kinds={slider:'滑块验证',image_captcha:'图片验证码',login:'账号登录',sms:'短信验证',scan:'扫码验证',risk_control:'平台风控拒绝'};
  const stages={image_search:'以图搜图',candidate_collection:'采集候选',detail_verification:'核实商品',supplier_inquiry:'商家询价',comparison:'比较推荐'};
  const title=flow.state==='blocked'?'当前平台操作已停止':flow.state==='recheck_required'?'已请求复核，等待原页面确认':'需要你在原浏览器完成'+(kinds[flow.challenge?.kind]||'验证');
  const detail=flow.state==='blocked'?'平台明确拒绝访问；请通过平台正常渠道处理，本任务不会反复尝试。':flow.state==='recheck_required'?'请回到原WorkBuddy对话说「继续复核」。执行器需在原标签确认验证消失、目标页面可用后继续；按钮本身不代表成功。':'请切到执行器提示的1688原标签完成验证。工作台不接收验证码或密码，也不会代替你滑动验证。';
  return `<section class="notice orange verification-notice" role="status">${icon('shield',17)}<div style="flex:1"><strong>${esc(title)}</strong><p>${esc(detail)}</p><p>中断阶段：${esc(stages[flow.stage]||flow.stage)} · 已保存${flow.completedUrls?.length||0}个商品进度</p>${flow.note?`<p>${esc(flow.note)}</p>`:''}${flow.state==='waiting_user'?'<button class="btn small" data-action="request-resume">我已处理，请复核</button>':''}</div></section>`;
}

function taskNotice(task) {return workflowNotice(task)+(task.mode==='demo'?notice('<strong>你正在体验示例。</strong> 商品、店铺、价格与客服信息均为虚构，仅展示选品流程；不会联系商家或操作平台购物车。','orange'):notice('<strong>平台尚未连接。</strong> 复制采集任务到本机 WorkBuddy，登录1688后读取真实商品，再导入候选。本页不直接访问你的平台账号。','blue'));}
function stats(task) {
  const ready=task.candidates.filter(c=>c.state==='eligible'),pending=task.candidates.filter(c=>c.state==='pending'),excluded=task.candidates.filter(c=>c.state==='excluded');
  return `<div class="stats-row">${[['候选商品',task.candidates.length,'最多10个','box'],['可参与推荐',ready.length,'关键条件已核实','check'],['待补充信息',pending.length,'核实后自动重排','chat'],['已排除',excluded.length,'不符合采购要求','shield']].map(([label,count,note,ic])=>`<div class="panel stat"><span>${label}</span><strong class="mono ${count===0?'blank-stats':''}">${count.toString().padStart(2,'0')}</strong><small>${note}</small>${icon(ic,18)}</div>`).join('')}</div>`;
}
function candidateRow(c, index, task) {
  const isBest=c.rank===1, label=c.state==='eligible'?(isBest?'优先推荐':`候选 ${c.rank}`):stateNames[c.state];
  const activity=['verified','announced'].includes(c.activity.status);
  return `<tr class="${isBest?'best ':''}${c.state==='pending'?'pending-row':''}" data-candidate="${c.id}"><td><div class="item-name"><div class="mini-product">${productDrawing(42,index)}</div><div><span class="shop-name">${esc(c.shop)}</span><div class="item-subtitle" title="${esc(c.title)}">${esc(c.title)}</div></div></div></td><td><div class="price">${c.total==null?'—':`<small style="font-size:10px">¥</small>${formatMoney(c.total)}`}</div><div class="cell-sub">${c.unitPrice==null?'单价待核实':`单价 ¥${formatMoney(c.unitPrice)}`} · ${c.shipping==null?'运费待核实':`运费 ¥${formatMoney(c.shipping)}`}</div></td><td><div class="cell-main">${c.reviewRate==null?'待核实':esc(c.reviewRate)+'%'}</div><div class="cell-sub">${c.reviewCount==null?'无样本量':c.reviewCount+'条评价'}${c.sales==null?'':` · 销量${c.sales}`}</div></td><td><div class="cell-main">${c.dispatchDays==null?'待核实':esc(c.dispatchDays)+'天内'}</div><div class="cell-sub">${activity?'有近期活动':'起订 '+(c.moq??'待核实')+' 件'}</div></td><td><span class="badge ${c.state==='eligible'?'green':c.state==='pending'?'orange':'gray'}">${isBest?icon('check',10):''}${label}</span><div class="cell-sub" title="${esc(c.reasons.join('；'))}">${c.reasons.length?esc(c.reasons[0]):'规格与报价有来源'}</div></td><td><button class="row-action" data-action="detail" data-id="${c.id}">查看核验</button></td></tr>`;
}
function recommendation(task) {
  const best=task.candidates.find(c=>c.rank===1);
  if(!best) return `<aside><section class="panel recommendation"><div class="rec-label">${icon('review',15)} 本次推荐</div><h3 class="rec-title">先把关键信息核实</h3><p class="rec-sub">${task.candidates.length?'当前没有满足所有条件的商品':'候选采集完成后，这里会生成推荐'}</p><div class="rec-rule"></div><p class="reason">${icon('shield',14)}规格、报价与所选偏好没有证据时，不会勉强推荐。</p><button class="btn wide soft" data-action="inquiries">${icon('chat',14)}准备客服询价</button></section>${supportCard()}</aside>`;
  let reason=task.primary==='price'?`按本次 ${task.quantity} 件采购计算，含运费总价最低。`:task.primary==='review'?`平台评价比例为 ${best.reviewRate}%，在已核实候选中优先。`:`预计 ${best.dispatchDays} 天内发货，在已核实候选中优先。`;
  const activity=['verified','announced'].includes(best.activity.status);
  return `<aside><section class="panel recommendation"><div class="rec-label">${icon('review',15)} 按你的侧重点推荐</div><h3 class="rec-title">${esc(best.shop)}</h3><p class="rec-sub">${task.candidates.filter(c=>c.state==='eligible').length} 个符合条件的候选中排名第一</p><div class="rec-price"><small>¥</small>${formatMoney(best.total)}</div><div class="rec-price-label">${task.quantity} 件含运费 · 当前核验报价</div><div class="rec-rule"></div><p class="reason">${icon('check',14)}${reason}</p><p class="reason">${icon('check',14)}先比较${metricNames[task.primary]}，相同时再比较${metricNames[task.secondary]}。</p><p class="reason">${icon('check',14)}关键规格一致，起订量符合本次需求。</p>${activity?`<div class="activity"><strong>${icon('clock',13)}有近期活动，值得留意</strong><p>${esc(best.activity.benefit || '商家提到近期有活动，优惠尚未明确。')}<br>${best.activity.startsAt?'开始日期：'+esc(best.activity.startsAt)+'<br>':''}当前总价未扣除此优惠，是否等待由你决定。</p></div>`:''}<button class="btn primary wide" data-action="confirm-dialog" data-id="${best.id}" ${task.plans.length?'disabled':''}>${task.plans.length?'方案已确认':'选择这个方案'}${icon('arrow',14)}</button><p class="rec-note">确认后保存方案，不会自动下单</p></section>${supportCard()}</aside>`;
}
function supportCard(){return `<section class="panel support-card"><h3>每个判断，都有依据。</h3><p>报价、评价与客服答复保留来源。<br>缺失信息会标为待核实；<br>近期活动不会直接改变你的采购安排。</p></section>`;}
function comparisonView() {
  const task=state.task;
  if(!task) return heading('让比较，有据可依。','新建采购单，或先体验一份完整的示例。')+`<section class="panel empty-state"><div class="empty-icon">${icon('grid',26)}</div><h3>还没有待比较的商品</h3><p>先提供商品信息和两个侧重点。真实候选由 WorkBuddy 采集，示例可以直接体验。</p><div class="empty-actions"><button class="btn primary" data-action="new">新建采购</button><button class="btn" data-action="demo">体验示例</button></div></section>`;
  const shown=task.candidates.filter(c=>state.filter==='all'||c.state===state.filter);
  return heading('把候选摆在一起，好选择。','同款先核实，主次再排序。每一项推荐，都能回到原始依据。',`<button class="btn text" data-action="brief">${icon('copy',14)}采集任务</button><button class="btn" data-action="import">${icon('upload',14)}导入候选</button>`)+steps('compare')+taskNotice(task)+summary(task)+stats(task)+`<div class="comparison-layout"><section class="panel comparison-panel"><div class="panel-header"><div><h2>候选商品池</h2><p>最多10个 · 规格不符和起订量不符的商品不会进入推荐</p></div><button class="icon-button" data-action="reload" aria-label="刷新采集结果">${icon('refresh',16)}</button></div><div class="table-toolbar"><div class="filters" role="group" aria-label="筛选候选状态">${[['all','全部'],['eligible','已核实'],['pending','待补充'],['excluded','已排除']].map(([value,label])=>`<button class="filter ${state.filter===value?'active':''}" data-action="filter" data-filter="${value}" aria-pressed="${state.filter===value}">${label}</button>`).join('')}</div><button class="btn text small" data-action="inquiries">${icon('chat',13)}客服询价</button></div>${task.candidates.length?`<div class="table-wrap"><table><thead><tr><th>商品 / 店铺</th><th>采购总价</th><th>评价表现</th><th>预计发货</th><th>筛选结果</th><th>核验记录</th></tr></thead><tbody>${shown.map((c,i)=>candidateRow(c,i,task)).join('')||'<tr><td colspan="6" style="text-align:center;padding:40px">此状态下暂无商品</td></tr>'}</tbody></table></div><div class="table-footer">排序规则：先比较${metricNames[task.primary]}，相同时比较${metricNames[task.secondary]}；未知值不参与最终推荐。<br>评价比例须有样本量与来源；不同店铺统计口径可能不同，详见核验记录。</div>`:`<div class="empty-state"><div class="empty-icon">${icon('image',25)}</div><h3>采购单已建立，下一步去找货</h3><p>复制采集任务到 WorkBuddy，附上原图并在需要时登录1688。导入最多10个真实候选后，这里将自动比较。</p><div class="empty-actions"><button class="btn primary" data-action="brief">${icon('copy',14)}获取 WorkBuddy 采集任务</button><button class="btn" data-action="import">导入候选</button></div></div>`}</section>${recommendation(task)}</div>`;
}
function planView() {
  const task=state.task, plan=task?.plans[0];
  if(!plan) return heading('把好选择，留作下一次。','确认后，商品规格、偏好和核验信息会保存为采购方案。')+steps('plans')+`<section class="panel empty-state"><div class="empty-icon">${icon('file',25)}</div><h3>当前采购单还没有确认方案</h3><p>先完成候选比较，再选择一个信息已核实的商品。保存后可导出、加入本地待购清单，或复用为下一次采购。</p><div class="empty-actions"><button class="btn primary" data-action="compare-nav">返回候选比较</button></div></section>`;
  const c=plan.candidate;
  return heading('这次的选择，已经记下。','保留当时的商品、价格与判断依据，下次复用时重新核实。',`<a class="btn" href="/api/tasks/${task.id}/export.json" download>${icon('download',14)}导出方案</a>`)+steps('plans')+taskNotice(task)+`<section class="panel plan-card"><div class="plan-header"><div class="plan-success"><span class="success-icon">${icon('check',22)}</span><div><h2>采购方案已确认</h2><p class="small muted">${esc(plan.id)} · ${dateLabel(plan.confirmedAt)}</p></div></div>${modeTag(task)}</div><div class="plan-details"><div><span class="detail-label">商品 / 店铺</span><div class="detail-value">${esc(task.title)}<br><span class="small muted">${esc(c.shop)}</span></div></div><div><span class="detail-label">本次采购总价</span><div class="detail-value price">¥${formatMoney(c.total)} <span class="small muted">/ ${task.quantity} 件，含运费</span></div></div><div><span class="detail-label">确认规格</span><div class="detail-value">${esc(task.spec)}</div></div><div><span class="detail-label">选择侧重点</span><div class="detail-value">${metricNames[plan.primary]}优先，其次${metricNames[plan.secondary]}</div></div><div><span class="detail-label">采购决定</span><div class="detail-value">${plan.decision==='wait'?'等待活动；由你决定何时继续':'按当前报价准备采购'}</div></div><div><span class="detail-label">平台执行状态</span><div class="detail-value">仅保存至本地待购清单<br><span class="small muted">尚未加入1688购物车，未创建订单</span></div></div></div>${['announced','verified'].includes(c.activity.status)?notice(`活动信息：${esc(c.activity.startsAt)} ${esc(c.activity.benefit)}。此报价未预扣未来优惠。`,'orange'):''}<div class="plan-actions"><button class="btn primary" data-action="repurchase">${icon('refresh',14)}复用方案，重新核价</button>${c.url?`<a class="btn" href="${esc(c.url)}" target="_blank" rel="noopener noreferrer">${icon('external',14)}查看1688原商品</a>`:''}<button class="btn" data-action="detail" data-id="${c.id}">${icon('file',14)}查看原始核验</button><a class="btn" href="/api/tasks/${task.id}/export.csv" download>${icon('download',14)}导出比较表</a></div></section>${notice('复用时会清空旧价格、运费、发货和活动的核实状态，避免把历史信息当成当前承诺。不会重复加购或下单。')}`;
}
function render(){ $('#app').innerHTML=shell(state.view==='new'?newView():state.view==='plans'?planView():comparisonView()); }

function detailDialog(id) {
  const task=state.task, c=task.candidates.find(x=>x.id===id)||task.plans[0]?.candidate;
  if(!c)return;
  const labels={spec:'同款与规格',price:'本次数量单价',shipping:'本次数量运费',moq:'起订量',review:'评价比例及样本量',sales:'销量与统计口径',dispatch:'发货时间'};
  showModal(c.shop,`${notice(c.state==='eligible'?'关键条件已核实，符合当前筛选规则。':esc(c.reasons.join('；')),c.state==='eligible'?'':'orange')}<p>${esc(c.title)}<br>采集时间：${esc(c.capturedAt)}${c.url?`<br><a href="${esc(c.url)}" target="_blank" rel="noopener noreferrer">查看原商品 ${icon('external',11)}</a>`:''}</p><h3 class="detail-section">发现方式</h3><p>${esc(({image:'1688以图搜图',keyword:'关键词搜索',history:'历史订单'})[c.sourceMethod]||'尚未记录')}<br>${esc(c.sourceEvidence||'未记录搜索来源')}</p><h3 class="detail-section">来源与核验记录</h3>${Object.entries(labels).map(([key,label])=>`<div class="evidence-item"><strong>${label}</strong><p>${esc(c.evidence[key]||'未记录来源，仍需核实')}</p></div>`).join('')}<h3 class="detail-section">客服原始答复</h3><div class="evidence-item"><p>${esc(c.reply||'尚未记录客服回复。页面可读信息与客服答复分别留档。')}</p></div><h3 class="detail-section">近期活动</h3><p>${esc(({unknown:'尚未询问或未收到回复',none:'当前记录为无已知活动',announced:'商家提到活动，条件尚未明确',verified:'活动条件已记录，实际优惠以结算为准'})[c.activity.status])}<br>${esc(c.activity.startsAt)} ${esc(c.activity.benefit)}<br>${esc(c.activity.conditions)}<br>${esc(c.activity.evidence)}</p>`,`<button class="btn" data-action="close">关闭</button>${task.plans.length?'':`<button class="btn primary" data-action="edit" data-id="${c.id}">补充核验信息</button>${c.state==='eligible'?`<button class="btn soft" data-action="confirm-dialog" data-id="${c.id}">选择此商品</button>`:''}`}`);
}
function editDialog(id) {
  const c=state.task.candidates.find(x=>x.id===id);if(!c)return;
  const numeric=(key,label,max=10000000)=>`<label class="field"><span>${label}</span><input name="${key}" type="number" min="0" max="${max}" step="any" value="${esc(c[key]??'')}" placeholder="未知请留空"></label>`;
  const source=(key,label)=>`<label class="field"><span>${label}来源</span><textarea name="evidence.${key}" placeholder="页面位置或客服原话，附统计口径">${esc(c.evidence[key])}</textarea></label>`;
  showModal('补充核验信息',`<form id="edit-form" data-id="${c.id}"><label class="field"><span>发现方式</span><select name="sourceMethod">${[['unknown','待记录'],['image','1688以图搜图'],['keyword','关键词搜索'],['history','历史订单']].map(([v,l])=>`<option value="${v}" ${c.sourceMethod===v?'selected':''}>${l}</option>`).join('')}</select></label><label class="field"><span>搜索来源依据</span><textarea name="sourceEvidence">${esc(c.sourceEvidence||'')}</textarea></label><p>只填写实际读取或客服明确答复的信息。数值和来源都补齐后，系统才会纳入推荐。</p><div class="edit-grid"><label class="field"><span>商品在售状态</span><select name="available"><option value="unknown" ${c.available==null?'selected':''}>待核实</option><option value="true" ${c.available===true?'selected':''}>确认在售</option><option value="false" ${c.available===false?'selected':''}>已下架 / 不在售</option></select></label><label class="field"><span>规格核实结果</span><select name="specStatus">${[['unknown','待核实'],['confirmed','确认一致'],['mismatch','规格不一致']].map(([v,l])=>`<option value="${v}" ${c.specStatus===v?'selected':''}>${l}</option>`).join('')}</select></label><label class="field"><span>起订量</span><input name="moq" type="number" min="1" max="1000000" step="1" value="${esc(c.moq??'')}"></label>${source('spec','规格')}${source('moq','起订量')}${numeric('unitPrice','本次数量适用的单价（元）')}${numeric('shipping','本次数量总运费（元）')}${source('price','单价')}${source('shipping','运费')}${numeric('reviewRate','平台可核验评价比例（%）',100)}${numeric('reviewCount','评价样本量',1000000000)}${source('review','评价与统计口径')}${numeric('dispatchDays','预计发货天数',365)}${source('dispatch','发货时间')}${numeric('sales','销量（保留原统计口径）',1000000000)}${source('sales','销量')}<label class="field"><span>活动状态</span><select name="activity.status">${[['unknown','未知 / 待回复'],['none','无已知活动'],['announced','有活动，条件待明确'],['verified','活动条件已记录']].map(([v,l])=>`<option value="${v}" ${c.activity.status===v?'selected':''}>${l}</option>`).join('')}</select></label><label class="field"><span>活动开始日期</span><input name="activity.startsAt" type="date" value="${esc(c.activity.startsAt)}"></label><label class="field"><span>优惠内容</span><input name="activity.benefit" type="text" value="${esc(c.activity.benefit)}"></label><label class="field"><span>适用条件</span><textarea name="activity.conditions">${esc(c.activity.conditions)}</textarea></label><label class="field"><span>活动来源</span><textarea name="activity.evidence">${esc(c.activity.evidence)}</textarea></label><label class="field full-width"><span>客服原始回复（原文保留，不自动当成平台事实）</span><textarea name="reply" maxlength="6000">${esc(c.reply)}</textarea></label></div></form>`,`<button class="btn" data-action="close">取消</button><button class="btn primary" type="submit" form="edit-form">保存并重新筛选</button>`);
}
function importDialog() {
  showModal('导入 WorkBuddy 采集结果',`<p>导入技能采集的JSON文件，或粘贴JSON。最多10个候选；导入会替换当前候选池。${state.task.mode==='demo'?'此任务只接受 demo 数据。':'只接受 live 真实数据及1688官方商品链接。'}</p><label class="btn file-label">${icon('upload',14)}读取JSON文件<input type="file" id="candidate-file" accept="application/json,.json" aria-label="读取候选JSON文件"></label><textarea class="code" id="import-json" aria-label="候选JSON" placeholder='{"mode":"live","candidates":[...]}' style="margin-top:14px"></textarea><p style="margin-top:10px;margin-bottom:0">字段说明和模板包含在技能包中：skills/procurement-selection/references/candidate-schema.md</p>`,`<button class="btn" data-action="close">取消</button><button class="btn primary" data-action="submit-import">导入并比较</button>`);
}
function briefDialog() {
  const task=state.task;
  showModal('交给 WorkBuddy 采集',`<p>先下载并启用本技能包，在你自己的电脑运行工作台，再把下方任务复制到 WorkBuddy，并附上原图。当前云端工作台不会自动连接你的本机1688。</p>${notice('采集使用你在 WorkBuddy 浏览器中登录的1688账号。发送原图用于1688搜图、询问商家前，需要你在对应步骤确认。')}${task.imageData&&task.method==='image'?notice(task.workflow?.allowKeywordFallback?'有图先图搜；你已同意本次必要时关键词补搜。':'有图必须先图搜，不会静默改用关键词。'): ''}${task.imageData&&!task.workflow?.allowKeywordFallback?'<button class="btn small" data-action="fallback">图搜不可用时，允许关键词补搜</button>':''}<textarea class="code" readonly id="brief-text">${esc(task.brief)}</textarea><div class="help-block" style="margin-top:16px"><h3>本机启动</h3><code>python3 server.py --port 3000</code><p>无需第三方Python依赖。Windows也可使用 <code>py server.py --port 3000</code>。技能支持候选导入、补充核验、导出与方案保存。</p></div>`,`<a class="btn" href="/download/sourcing-studio.zip" download>${icon('download',14)}下载完整原型与技能包</a><button class="btn primary" data-action="copy-brief">${icon('copy',14)}复制任务</button>`);
}
function inquiryDialog() {
  const groups=state.task.inquiries;
  showModal('客服询价草稿',`${notice('按店铺合并询价，避免重复打扰。这里只生成草稿，不会自动联系商家；发送和回复读取需由 WorkBuddy 在平台内完成。')}<p>已排除的商品不会询价。已读到的页面信息可作为对照，优先核实缺失项及近期活动。</p>${groups.length?groups.map((g,i)=>`<section class="inquiry-card"><h3>${esc(g.shop)}</h3><pre>${esc(g.message)}</pre><div class="inquiry-actions"><span class="mini-label">${g.candidateIds.length} 个候选 · 未发送</span><button class="btn small" data-action="copy-inquiry" data-index="${i}">${icon('copy',12)}复制询价</button></div></section>`).join(''):'<p>还没有需要询价的候选商品。先导入商品，再生成询价草稿。</p>'}`,`<button class="btn" data-action="close">关闭</button>`);
}
function confirmationDialog(id) {
  const c=state.task.candidates.find(c=>c.id===id);if(!c||c.state!=='eligible')return;
  if(['waiting_user','recheck_required','blocked'].includes(state.task.workflow?.state))return notify('请先完成原页面验证及浏览器复核',true);
  const activity=['verified','announced'].includes(c.activity.status);
  showModal('确认这次采购方案',`<p>选择 ${esc(c.shop)}，按当前报价采购 ${state.task.quantity} 件，含运费 <strong>¥${formatMoney(c.total)}</strong>。</p><p>规格：${esc(state.task.spec)}</p>${activity?notice(`近期活动：${esc(c.activity.startsAt)} ${esc(c.activity.benefit||'具体优惠待确认')}。<br>${esc(c.activity.conditions)}<br>当前报价未预扣未来优惠；是否等待由你决定。`,'orange'):''}${notice('本次只保存方案和本地待购记录，不会加入平台购物车、创建订单或扣款。')}`,`<button class="btn" data-action="close">再看看</button>${activity?`<button class="btn" data-action="save-plan" data-id="${id}" data-decision="wait">保存，等待活动</button>`:''}<button class="btn primary" data-action="save-plan" data-id="${id}" data-decision="buy_now">确认方案，加入本地待购清单</button>`);
}
function preferencesDialog() {
  state.editPrimary=state.task.primary;state.editSecondary=state.task.secondary;
  showModal('点选你的侧重点',`<p>先比较第一项，仅在第一项相同时比较第二项。改变偏好后，已有候选会重新排序。</p><div id="modal-preferences">${preferenceChoices(state.editPrimary,state.editSecondary,'modal')}</div>`,`<button class="btn" data-action="close">取消</button><button class="btn primary" data-action="save-preferences">保存偏好并重排</button>`);
}
function helpDialog() {
  showModal('如何使用这一版',`<div class="help-block"><h3>1 · 先体验选品流程</h3><p>点击「体验示例」，可以比较8个虚构候选、改变主次偏好、查看核验、确认活动决定并保存方案。示例不代表真实1688商品。</p></div><div class="help-block"><h3>2 · 在 WorkBuddy 中找真实商品</h3><p>下载原型和技能包，在本机启动工作台并导入技能。新建采购单，上传图片、填写关键规格、点选两个侧重点，再复制采集任务到 WorkBuddy。</p></div><div class="help-block"><h3>3 · 真实能力边界</h3><p>图片识别、平台登录、搜图、客服消息和历史订单读取由 WorkBuddy 的浏览器能力执行，仍需实际账号验证。当前网页负责需求、数据接收、筛选、询价草稿及方案保存；不伪装平台接入，也不自动加购、下单或支付。</p></div><div class="help-block"><h3>4 · 主次优先如何判断</h3><p>先过滤规格不符、起订量不符或信息不足的商品，再按第一侧重点排序，相同时比较第二项。好评比例必须附样本量和来源，未知值不会被补成0或100%。</p></div><div class="help-block"><h3>5 · 数据保存在哪里</h3><p>真实需求、原图、候选和方案保存在运行本工作台的电脑 SQLite 数据库中。下载的程序包不包含数据库、原图或采购记录。不要把含个人信息的导出文件公开分享。</p></div>`,`<a class="btn primary" href="/download/sourcing-studio.zip" download>${icon('download',14)}下载原型与技能包</a><button class="btn" data-action="close">知道了</button>`);
}

document.addEventListener('click', async event => {
  const button=event.target.closest('[data-action]');if(!button||button.disabled)return;
  const action=button.dataset.action;
  try {
    if(action==='close') return $('#modal').close();
    if(action==='new'){state.view='new';render();return;}
    if(action==='compare-nav'){state.view='compare';render();return;}
    if(action==='plans-nav'){state.view='plans';render();return;}
    if(action==='step'){state.view=button.dataset.view;render();return;}
    if(action==='open-task')return await openTask(button.dataset.id);
    if(action==='demo') {button.disabled=true;const task=await api('/api/demo',{});return await openTask(task.id);}
    if(action==='method') {
      const form=$('#request-form'); const data=form?Object.fromEntries(new FormData(form)):{};
      state.method=button.dataset.method;render();
      for(const [key,value]of Object.entries(data)){const input=$(`[name="${key}"]`);if(input)input.value=value;}return;
    }
    if(action==='priority') {
      const modal=button.dataset.target==='modal';
      const firstKey=modal?'editPrimary':'primary',secondKey=modal?'editSecondary':'secondary';
      if(button.dataset.priority==='primary') {state[firstKey]=button.dataset.metric;if(state[secondKey]===state[firstKey])state[secondKey]=null;}
      else state[secondKey]=button.dataset.metric;
      $(modal?'#modal-preferences':'#form-preferences').innerHTML=preferenceChoices(state[firstKey],state[secondKey],modal?'modal':'form');
      if(!modal)$('#start-button').disabled=!state.primary||!state.secondary;
      else $('[data-action="save-preferences"]').disabled=!state.editPrimary||!state.editSecondary;
      return;
    }
    if(action==='filter'){state.filter=button.dataset.filter;render();return;}
    if(action==='detail')return detailDialog(button.dataset.id);
    if(action==='edit')return editDialog(button.dataset.id);
    if(action==='import'){if(state.task.plans.length)return notify('方案已确认，请新建采购单',true);return importDialog();}
    if(action==='submit-import'){
      let data;try{data=JSON.parse($('#import-json').value);}catch{throw new Error('JSON格式不正确，请检查或选择采集结果文件');}
      button.disabled=true;
      try {state.task=await api(`/api/tasks/${state.task.id}/import`,data);$('#modal').close();render();notify('候选已导入，已按你的偏好筛选');} finally {button.disabled=false;}return;
    }
    if(action==='brief')return briefDialog();
    if(action==='copy-brief')return await copy(state.task.brief);
    if(action==='inquiries')return inquiryDialog();
    if(action==='copy-inquiry')return await copy(state.task.inquiries[Number(button.dataset.index)].message);
    if(action==='confirm-dialog')return confirmationDialog(button.dataset.id);
    if(action==='save-plan'){
      button.disabled=true;
      try{await api(`/api/tasks/${state.task.id}/confirm`,{candidateId:button.dataset.id,decision:button.dataset.decision});$('#modal').close();await openTask(state.task.id,'plans');notify('方案已保存，平台购物车未操作');}finally{button.disabled=false;}return;
    }
    if(action==='preferences')return preferencesDialog();
    if(action==='save-preferences'){
      button.disabled=true;
      try{state.task=await api(`/api/tasks/${state.task.id}/preferences`,{primary:state.editPrimary,secondary:state.editSecondary});$('#modal').close();render();notify('偏好已更新，候选已重新排序');}finally{button.disabled=false;}return;
    }
    if(action==='repurchase'){
      button.disabled=true;
      const task=await api(`/api/tasks/${state.task.id}/repurchase`,{});await openTask(task.id);notify('已复用商品要求，旧报价与活动已清空，请重新核实');return;
    }
    if(action==='request-resume'){state.task=await api(`/api/tasks/${state.task.id}/workflow`,{action:'request_resume'});render();notify('已请求复核；请回到原WorkBuddy对话说「继续复核」');return;}
    if(action==='fallback'){showModal('允许关键词补搜',`<p>仅在本次1688图搜不可用或没有合适结果时，允许执行器改用关键词。补搜候选仍需记录来源并核对规格。</p><label class="field"><span>图搜遇到的问题</span><input type="text" id="fallback-reason" placeholder="例如：图搜入口当前不可用"></label>`,`<button class="btn" data-action="close">取消</button><button class="btn primary" data-action="approve-fallback">同意本次关键词补搜</button>`);return;}
    if(action==='approve-fallback'){state.task=await api(`/api/tasks/${state.task.id}/workflow`,{action:'allow_keyword_fallback',approved:true,reason:$('#fallback-reason').value});$('#modal').close();render();notify('本采购单已允许关键词补搜，原图搜要求及来源仍保留');return;}
    if(action==='reload'){await openTask(state.task.id);notify('已刷新采集结果');return;}
    if(action==='help')return helpDialog();
  } catch(error) {if(button.isConnected)button.disabled=false;notify(error.message,true);}
});

document.addEventListener('submit',async event=>{
  if(event.target.id==='request-form') {
    event.preventDefault();const submit=$('#start-button');if(state.busy)return;
    state.busy=true;submit.disabled=true;
    try {const data=Object.fromEntries(new FormData(event.target));const task=await api('/api/tasks',{...data,primary:state.primary,secondary:state.secondary,method:state.method,imageData:state.imageData});await openTask(task.id);notify('采购单已保存，下一步交给WorkBuddy采集候选');}
    catch(error){notify(error.message,true);submit.disabled=false;}finally{state.busy=false;}
  }
  if(event.target.id==='edit-form') {
    event.preventDefault();const data=Object.fromEntries(new FormData(event.target));const c=state.task.candidates.find(x=>x.id===event.target.dataset.id);const changes={...c,evidence:{...c.evidence},activity:{...c.activity}};
    for(const [key,value]of Object.entries(data)) {if(key.startsWith('evidence.'))changes.evidence[key.split('.')[1]]=value;else if(key.startsWith('activity.'))changes.activity[key.split('.')[1]]=value;else changes[key]=key==='available'?(value==='unknown'?null:value==='true'):value;}
    changes.capturedAt=new Date().toISOString();
    const button=$('[form="edit-form"]');button.disabled=true;
    try{state.task=await api(`/api/tasks/${state.task.id}/candidates/${c.id}`,changes);$('#modal').close();render();notify('核验记录已保存，推荐已更新');}catch(error){notify(error.message,true);button.disabled=false;}
  }
});
async function loadImage(file) {
  if(!file)return;
  if(!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>5*1024*1024)return notify('请选择5MB以内的JPG、PNG或WebP图片',true);
  try{state.imageData=await new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(r.result);r.onerror=reject;r.readAsDataURL(file);});$('#image-preview').innerHTML=`<img src="${esc(state.imageData)}" alt="待采购商品原图">`;$('#upload-title').textContent='已选择原图，点击可更换';notify('原图已选好，建立采购单后保存');}catch{notify('图片读取失败',true);}
}
document.addEventListener('change',async event=>{
  if(event.target.id==='image-upload')await loadImage(event.target.files[0]);
  if(event.target.id==='candidate-file') {
    const file=event.target.files[0];if(!file)return;
    if(file.size>2*1024*1024)return notify('候选文件请小于2MB',true);
    try{$('#import-json').value=await file.text();}catch{notify('文件读取失败',true);}
  }
});
for(const name of ['dragover','dragleave','drop'])document.addEventListener(name,event=>{
  const zone=event.target.closest('#upload-zone');if(!zone)return;event.preventDefault();zone.classList.toggle('dragging',name==='dragover');if(name==='drop')loadImage(event.dataTransfer.files[0]);
});
$('#modal').addEventListener('click',event=>{if(event.target===$('#modal')){const r=$('#modal').getBoundingClientRect();if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom)$('#modal').close();}});

(async()=>{
  $('#app').innerHTML='<div class="loading">正在打开采购工作台…</div>';
  try {await refreshTasks();const last=localStorage.getItem('sourcing:last');if(last&&state.tasks.some(t=>t.id===last)){state.task=await api(`/api/tasks/${last}`);state.view=state.task.plans.length?'plans':'compare';}render();}
  catch(error){$('#app').innerHTML='<div class="loading">工作台连接失败，请确认本机服务已启动。<br><button class="btn" onclick="location.reload()" style="margin-top:15px">重试</button></div>';notify(error.message,true);}
})();

let checkingWorkflow=false;
setInterval(async()=>{
  if(checkingWorkflow||state.view==='new'||!state.task||document.hidden||$('#modal').open)return;
  checkingWorkflow=true;
  try{const fresh=await api(`/api/tasks/${state.task.id}`);if(JSON.stringify(fresh.workflow)!==JSON.stringify(state.task.workflow)){state.task=fresh;render();}}catch{/* Preserve the current page when the local server temporarily disconnects. */}finally{checkingWorkflow=false;}
},5000);
