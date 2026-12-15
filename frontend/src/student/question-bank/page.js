(function(){
  var KEY='edu_qb_v1', QKEY='edu_kb_v1';
  function $(id){return document.getElementById(id);}
  function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function uid(p){return p+Date.now().toString(36)+Math.random().toString(36).slice(2,5);}
  function today(){var d=new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');}
  function toast(m){var t=$('toast');t.textContent=m;t.classList.add('show');clearTimeout(t._t);t._t=setTimeout(function(){t.classList.remove('show');},2200);}
  var TYPES={single:'单选题',multi:'多选题',blank:'填空题',judge:'判断题'};

  function seed(){
    var p1={id:'p1',name:'数据结构·栈与队列单元测验',subject:'数据结构',date:'2026-09-12'};
    var p2={id:'p2',name:'数据结构期中考试试卷',subject:'数据结构',date:'2026-10-20'};
    var qs=[
      {id:'q1',paper:'p1',type:'single',point:'栈与队列',difficulty:'easy',score:5,stem:'下列关于栈的说法正确的是（  ）。',options:['A. 先进先出','B. 先进后出','C. 随机进出','D. 只能从队尾进入'],answer:'B',analysis:'栈是只能在表的一端进行插入和删除的线性表，遵循先进后出。'},
      {id:'q2',paper:'p1',type:'single',point:'栈与队列',difficulty:'medium',score:5,stem:'一个栈的入栈序列为 a、b、c，则不可能的出栈序列是（  ）。',options:['A. c、b、a','B. b、c、a','C. c、a、b','D. a、b、c'],answer:'C',analysis:'c 先出栈说明 a、b 已入栈，此时栈顶为 b，a 不可能先于 b 出栈。'},
      {id:'q3',paper:'p1',type:'blank',point:'栈与队列',difficulty:'easy',score:4,stem:'队列的操作原则是________。',options:[],answer:'先进先出',analysis:'队列在队尾插入、队头删除。'},
      {id:'q4',paper:'p1',type:'judge',point:'栈与队列',difficulty:'easy',score:3,stem:'循环队列中，队空和队满的判断条件可能与队头、队尾指针有关。（  ）',options:[],answer:'正确',analysis:'常用牺牲一个存储单元或使用计数变量来区分队空和队满。'},
      {id:'q6',paper:'p2',type:'single',point:'树与二叉树',difficulty:'medium',score:5,stem:'一棵完全二叉树有 7 个结点，其高度为（  ）。',options:['A. 2','B. 3','C. 4','D. 5'],answer:'B',analysis:'按层序编号 1~7，共 3 层，高度为 3。'},
      {id:'q7',paper:'p2',type:'single',point:'树与二叉树',difficulty:'hard',score:5,stem:'对二叉树进行中序遍历，访问顺序是（  ）。',options:['A. 根、左、右','B. 左、根、右','C. 左、右、根','D. 右、根、左'],answer:'B',analysis:'中序遍历先左子树，再根结点，最后右子树。'},
      {id:'q8',paper:'p2',type:'multi',point:'图',difficulty:'medium',score:5,stem:'以下属于图的最短路径算法的有（  ）。',options:['A. Dijkstra 算法','B. Floyd 算法','C. Prim 算法','D. Kruskal 算法'],answer:'A,B',analysis:'Prim 与 Kruskal 用于最小生成树。'},
      {id:'q9',paper:'p2',type:'blank',point:'查找',difficulty:'easy',score:4,stem:'折半查找要求线性表必须采用________存储结构且元素按关键字有序。',options:[],answer:'顺序',analysis:'折半查找需要随机访问中间元素。'},
      {id:'q10',paper:'p2',type:'single',point:'排序',difficulty:'medium',score:5,stem:'下列排序算法中，平均时间复杂度为 O(nlogn) 的是（  ）。',options:['A. 冒泡排序','B. 直接插入排序','C. 归并排序','D. 选择排序'],answer:'C',analysis:'归并排序与快速排序、堆排序的平均复杂度为 O(nlogn)。'},
      {id:'q11',paper:'p2',type:'judge',point:'排序',difficulty:'medium',score:3,stem:'稳定的排序算法在排序后不会改变相同关键字元素的相对次序。（  ）',options:[],answer:'正确',analysis:'这是稳定排序的定义。'},
      {id:'q12',paper:'p2',type:'multi',point:'线性表',difficulty:'hard',score:5,stem:'关于顺序表与链表的比较，下列说法正确的有（  ）。',options:['A. 顺序表随机访问为 O(1)','B. 链表随机访问为 O(n)','C. 顺序表插入删除需移动元素','D. 链表插入删除一定比顺序表快'],answer:'A,B,C',analysis:'链表在已知位置时插入删除为 O(1)，但查找位置本身需要 O(n)。'}
    ];
    return {papers:[p1,p2],questions:qs};
  }
  function load(){try{var r=localStorage.getItem(KEY);if(r){var d=JSON.parse(r);if(d&&d.papers&&d.questions)return d;}}catch(e){}return null;}
  var db=load(), active='all';
  function save(){try{localStorage.setItem(KEY,JSON.stringify(db));}catch(e){}}
  if(!db){db=seed();save();}
  var hadShort=db.questions.some(function(q){return q.type==='short';});
  if(hadShort){db.questions=db.questions.filter(function(q){return q.type!=='short';});save();}
  function points(){try{var k=JSON.parse(localStorage.getItem(QKEY)||'{}');return (k.cats||[]).map(function(c){return c.name;});}catch(e){return [];}}
  var PTS=points().concat(['栈与队列','树与二叉树','图','查找','排序','线性表']);

  function paperOf(id){return db.papers.filter(function(p){return p.id===id;})[0];}
  function qsOf(id){return db.questions.filter(function(q){return q.paper===id;});}
  function filtered(){
    var kw=$('kw').value.trim(), t=$('fType').value, d=$('fDiff').value;
    return db.questions.filter(function(q){
      if(active!=='all'&&q.paper!==active)return false;
      if(t&&q.type!==t)return false;
      if(d&&q.difficulty!==d)return false;
      if(kw&&(q.stem+' '+q.answer+' '+q.analysis).toLowerCase().indexOf(kw.toLowerCase())<0)return false;
      return true;
    });
  }
  function renderSide(){
    var html='<div class="cat-item'+(active==='all'?' active':'')+'" data-paper="all"><span class="t">全部题目</span><span class="count">'+db.questions.length+'</span></div>';
    html+=db.papers.map(function(p){return '<div class="cat-item'+(active===p.id?' active':'')+'" data-paper="'+p.id+'"><span class="t">'+esc(p.name)+'</span><span class="count">'+qsOf(p.id).length+'</span></div>';}).join('');
    $('paperNav').innerHTML=html;
    $('sideSummary').innerHTML='共 <b>'+db.papers.length+'</b> 套试卷<br><b>'+db.questions.length+'</b> 道题目<br>数据保存在本机浏览器';
    $('crumbPaper').textContent=active==='all'?'全部题目':(paperOf(active)?paperOf(active).name:'全部题目');
  }
  function renderStats(){
    var by={single:0,multi:0,blank:0,judge:0};
    db.questions.forEach(function(q){if(by[q.type]!=null)by[q.type]++;});
    var cards=[['试卷',db.papers.length],['题目总数',db.questions.length],['单选题',by.single],['多选题',by.multi],['填空题',by.blank],['判断题',by.judge]];
    $('statCards').innerHTML=cards.map(function(x){return '<div class="stat-card"><div class="num">'+x[1]+'</div><div class="lbl">'+x[0]+'</div></div>';}).join('');
  }
  function renderPapers(){
    $('paperBadge').textContent='共 '+db.papers.length+' 套';
    $('paperBody').innerHTML=db.papers.length?db.papers.map(function(p){
      var qs=qsOf(p.id),pts=[];qs.forEach(function(q){if(q.point&&pts.indexOf(q.point)<0)pts.push(q.point);});
      return '<tr><td class="name" data-open="'+p.id+'">'+esc(p.name)+'</td><td style="font-size:13px;color:var(--muted)">'+esc(p.subject)+(pts.length?' · '+esc(pts.join('、')):'')+'</td>'+
        '<td>'+qs.length+' 道</td><td>'+esc(p.date)+'</td><td class="op"><span data-open="'+p.id+'">查看题目</span><span class="danger" data-delpaper="'+p.id+'">删除</span></td></tr>';
    }).join(''):'<tr><td colspan="5" class="empty-note" style="border:none">暂无试卷，点击右上角「上传试卷」导入。</td></tr>';
  }
  function renderQuestions(){
    var list=filtered();$('qBadge').textContent='筛选出 '+list.length+' 道';
    $('qBody').innerHTML=list.length?list.map(function(q){
      var p=paperOf(q.paper);
      return '<tr><td><span class="name" data-view="'+q.id+'">'+esc(q.stem)+'</span><span class="sub">'+esc(q.options.join('  ')||q.answer)+'</span><span class="sub">来源：'+esc(p?p.name:'—')+'</span></td>'+
        '<td><span class="tag '+q.type+'">'+(TYPES[q.type]||q.type)+'</span></td><td>'+esc(q.point||'—')+'</td>'+
        '<td><span class="tag '+q.difficulty+'">'+({easy:'简单',medium:'中等',hard:'困难'}[q.difficulty]||'—')+'</span></td><td>'+esc(q.score||'—')+'</td>'+
        '<td class="op"><span data-view="'+q.id+'">查看</span><span data-edit="'+q.id+'">编辑</span><span class="danger" data-delq="'+q.id+'">删除</span></td></tr>';
    }).join(''):'<tr><td colspan="6" class="empty-note" style="border:none">没有符合条件的题目</td></tr>';
  }
  function renderAll(){renderSide();renderStats();renderPapers();renderQuestions();}
  function openPaper(id){active=id;$('kw').value='';renderAll();}

  /* 试卷来源解析 */
  function parsePaper(text){
    var lines=text.replace(/\r/g,'').split('\n'),qs=[],cur=null;
    var numRe=/^\s*(?:第\s*)?(\d{1,3})\s*[.．、)）:：]\s*(.*)$/;
    var optRe=/^\s*([A-Da-d])\s*[.．、:：]\s*(.*)$/;
    var ansRe=/^\s*(?:答案|参考答案|正确答案)\s*[:：]?\s*(.+)$/;
    var anaRe=/^\s*(?:解析|答案解析|说明|分析)\s*[:：]?\s*(.+)$/;
    function guessType(q){
      var s=q.stem+' '+q.answer;
      if(/多选题|多项选择题/.test(s))return 'multi';
      if(/单选题|单项选择题|选择题/.test(s))return 'single';
      if(/判断题|正确或错误|判断对错/.test(s)||/^(正确|错误|对|错|√|×)$/.test(q.answer.trim()))return 'judge';
      if(/填空题/.test(s)||/_{2,}|＿{2,}|（\s*）/.test(q.stem)&&!q.options.length)return 'blank';
      if(q.options.length>=2)return /[,，、]/.test(q.answer)?'multi':'single';
      return 'blank';
    }
    function flush(){if(!cur)return;var stem=cur.stem.trim();if(!stem)return;cur.stem=stem;cur.type=guessType(cur);
      cur.score={single:5,multi:5,blank:4,judge:3}[cur.type];
      cur.difficulty=/较难|困难|难/.test(stem)?'hard':/简单|容易/.test(stem)?'easy':'medium';
      var hit=PTS.filter(function(p){return p&&stem.indexOf(p)>=0;})[0];if(hit)cur.point=hit;
      qs.push(cur);cur=null;}
    lines.forEach(function(line){
      line=line.trim();if(!line)return;
      var m=numRe.exec(line);
      if(m&&cur===null&&/^[\d]{1,3}\s*[.．、)）:：]/.test(line)){
        if(/^\s*答案|^\s*解析/.test(line))return;
        cur={stem:m[2],options:[],answer:'',analysis:'',point:'',difficulty:'medium'};return;
      }
      if(!cur)return;
      var o=optRe.exec(line);if(o){cur.options.push(o[1].toUpperCase()+'. '+o[2].trim());return;}
      var a=ansRe.exec(line);if(a){cur.answer=a[1].trim();return;}
      var an=anaRe.exec(line);if(an){cur.analysis=an[1].trim();return;}
      cur.stem+=' '+line;
    });
    flush();return qs;
  }
  var parsed=[];
  function preview(){
    var text=$('upText').value.trim();if(!text){toast('请先粘贴试卷内容');return;}
    parsed=parsePaper(text);
    $('formatTip').hidden=false;
    $('formatTip').textContent='解析到 '+parsed.length+' 道题：\n'+parsed.slice(0,5).map(function(q,i){return (i+1)+'. ['+(TYPES[q.type]||q.type)+'] '+q.stem.slice(0,42)+(q.stem.length>42?'…':'')+'  答案：'+(q.answer||'—');}).join('\n')+(parsed.length>5?'\n…':'');
    toast('解析完成，共 '+parsed.length+' 道题');
  }
  var SAMPLE='1. 下列关于栈的说法正确的是（  ）\nA. 先进先出\nB. 先进后出\nC. 随机进出\nD. 只能从队尾进入\n答案：B\n解析：栈遵循先进后出。\n\n2. 队列的操作原则是____。\n答案：先进先出\n解析：队列在队尾入队、队头出队。\n\n3. 一棵完全二叉树有7个结点，其高度为（  ）\nA. 2\nB. 3\nC. 4\nD. 5\n答案：B\n解析：共3层。\n\n4. 折半查找要求线性表采用顺序存储且元素有序。（  ）\n答案：正确\n\n5. 稳定的排序算法是____。\n答案：归并排序\n解析：排序后相同关键字元素的相对次序不变。';

  /* 事件 */
  $('paperNav').addEventListener('click',function(e){
    var d=e.target.closest('[data-delpaper]');
    if(d){var p=paperOf(d.dataset.delpaper);if(!confirm('删除试卷「'+p.name+'」及其下所有题目？'))return;
      db.papers=db.papers.filter(function(x){return x.id!==p.id;});db.questions=db.questions.filter(function(q){return q.paper!==p.id;});
      if(active===p.id)active='all';save();renderAll();toast('已删除');return;}
    var it=e.target.closest('[data-paper]');if(it){openPaper(it.dataset.paper);}
  });
  $('paperBody').addEventListener('click',function(e){
    var d=e.target.closest('[data-delpaper]');
    if(d){var p=paperOf(d.dataset.delpaper);if(!confirm('删除试卷「'+p.name+'」及其下所有题目？'))return;
      db.papers=db.papers.filter(function(x){return x.id!==p.id;});db.questions=db.questions.filter(function(q){return q.paper!==p.id;});
      if(active===p.id)active='all';save();renderAll();toast('已删除');return;}
    var o=e.target.closest('[data-open]');if(o)openPaper(o.dataset.open);
  });
  ['kw','fType','fDiff'].forEach(function(id){$(id).addEventListener('input',renderQuestions);$(id).addEventListener('change',renderQuestions);});
  $('qBody').addEventListener('click',function(e){
    var v=e.target.closest('[data-view]');if(v){showQuestion(v.dataset.view);return;}
    var ed=e.target.closest('[data-edit]');if(ed){editQuestion(ed.dataset.edit);return;}
    var d=e.target.closest('[data-delq]');if(d){var q=db.questions.filter(function(x){return x.id===d.dataset.delq;})[0];
      if(confirm('删除这道题？')){db.questions=db.questions.filter(function(x){return x.id!==q.id;});save();renderAll();toast('已删除');}}
  });
  function showQuestion(id){
    var q=db.questions.filter(function(x){return x.id===id;})[0];if(!q)return;
    $('viewBody').innerHTML='<div class="stem">'+esc(q.stem)+'</div>'+
      q.options.map(function(o){return '<div class="opt">'+esc(o)+'</div>';}).join('')+
      '<div class="ans"><b>答案：</b>'+esc(q.answer||'—')+(q.analysis?'<br><b>解析：</b>'+esc(q.analysis):'')+'</div>'+
      '<div style="font-size:12px;color:var(--muted);margin-top:10px">'+(TYPES[q.type]||q.type)+' · '+esc(q.point||'未标注知识点')+' · '+esc(q.score||0)+' 分</div>';
    $('viewMask').classList.add('show');
  }
  $('viewCancel').addEventListener('click',function(){$('viewMask').classList.remove('show');});
  $('viewMask').addEventListener('click',function(e){if(e.target===$('viewMask'))$('viewMask').classList.remove('show');});
  function editQuestion(id){
    var q=db.questions.filter(function(x){return x.id===id;})[0];if(!q)return;
    $('qType').value=q.type;$('qDiff').value=q.difficulty;$('qPoint').value=q.point||'';$('qScore').value=q.score||5;
    $('qStem').value=q.stem;$('qOpts').value=q.options.join('\n');$('qAnswer').value=q.answer||'';$('qAnalysis').value=q.analysis||'';
    $('qPaper').value=q.paper;$('qMask').dataset.edit=id;$('qMask').classList.add('show');
  }
  function openQ(){
    $('qPaper').innerHTML=db.papers.map(function(p){return '<option value="'+p.id+'"'+(p.id===(active==='all'?db.papers[0]&&db.papers[0].id:active)?' selected':'')+'>'+esc(p.name)+'</option>';}).join('');
    if(!db.papers.length){toast('请先上传试卷');return;}
    delete $('qMask').dataset.edit;
    $('qType').value='single';$('qDiff').value='medium';$('qPoint').value='';$('qScore').value=5;
    $('qStem').value='';$('qOpts').value='';$('qAnswer').value='';$('qAnalysis').value='';
    $('qMask').classList.add('show');
  }
  $('btnAdd').addEventListener('click',openQ);
  $('qCancel').addEventListener('click',function(){$('qMask').classList.remove('show');});
  $('qMask').addEventListener('click',function(e){if(e.target===$('qMask'))$('qMask').classList.remove('show');});
  $('qConfirm').addEventListener('click',function(){
    var stem=$('qStem').value.trim();if(!stem){$('qStem').focus();return;}
    var opts=$('qOpts').value.split('\n').map(function(s){return s.trim();}).filter(Boolean);
    var obj={type:$('qType').value,difficulty:$('qDiff').value,point:$('qPoint').value.trim(),score:+$('qScore').value||5,
      stem:stem,options:opts,answer:$('qAnswer').value.trim(),analysis:$('qAnalysis').value.trim(),paper:$('qPaper').value};
    var edit=$('qMask').dataset.edit;
    if(edit){var q=db.questions.filter(function(x){return x.id===edit;})[0];Object.keys(obj).forEach(function(k){q[k]=obj[k];});}
    else{obj.id=uid('q');db.questions.push(obj);}
    save();renderAll();$('qMask').classList.remove('show');toast(edit?'已保存修改':'已添加题目');
  });

  function fmtBytes(n){return n>1048576?(n/1048576).toFixed(1)+' MB':Math.max(1,Math.round(n/1024))+' KB';}
  function resetAiPanel(){
    $('aiBody').innerHTML='<div class="ai-placeholder">尚未选择图片 / PDF 文件。选择文件后点击「AI 读取题目」。</div>';
    $('aiCheck').hidden=true;
  }
  function openUpload(){resetAiPanel();$('upMask').classList.add('show');}
  $('btnUpload').addEventListener('click',openUpload);
  $('sideUpload').addEventListener('click',openUpload);
  $('upCancel').addEventListener('click',function(){$('upMask').classList.remove('show');});
  $('upMask').addEventListener('click',function(e){if(e.target===$('upMask'))$('upMask').classList.remove('show');});
  $('btnSample').addEventListener('click',function(){$('upText').value=SAMPLE;$('upName').value=$('upName').value||'示例试卷·数据结构基础';preview();});
  $('btnParse').addEventListener('click',preview);
  $('upFile').addEventListener('change',function(e){
    var f=e.target.files[0];if(!f){resetAiPanel();return;}
    if(!$('upName').value)$('upName').value=f.name.replace(/\.[^.]+$/,'');
    var ext=(f.name.split('.').pop()||'').toLowerCase();
    var isText=['txt','md'].indexOf(ext)>=0;
    if(isText){
      var r=new FileReader();r.onload=function(){$('upText').value=r.result;preview();};r.readAsText(f,'UTF-8');
      resetAiPanel();
    }else{
      var ICON='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9.5" r="1.5"/><path d="m21 16-5-5L5 20"/></svg>';
      $('aiBody').innerHTML='<div class="ai-file"><span class="fic">'+ICON+'</span><div class="fin"><b>'+esc(f.name)+'</b><span>'+ext.toUpperCase()+' · '+fmtBytes(f.size)+' · 等待 AI 读取</span></div></div>';
      $('aiCheck').hidden=true;
    }
  });
  /* AI 读取题目：仅界面占位，识别逻辑后续接入 */
  $('btnAiRead').addEventListener('click',function(){
    var f=$('upFile').files[0];
    if(!f){toast('请先选择图片或 PDF 试卷文件');return;}
    $('aiBody').innerHTML='<div class="ai-placeholder">AI 读取功能待接入：此处将显示识别进度与逐题结果，识别后需人工确认再入库。</div>';
    $('aiCheck').hidden=false;
    $('ckNums').textContent='待识别';$('ckMissing').textContent='待识别';$('ckBad').textContent='待识别';
    toast('AI 读取功能待接入，界面已预留');
  });
  $('upConfirm').addEventListener('click',function(){
    var text=$('upText').value.trim();if(!text){toast('请粘贴试卷内容或选择文件');return;}
    var list=parsed.length?parsed:parsePaper(text);if(!list.length){toast('未解析到题目，请检查格式');return;}
    var name=$('upName').value.trim()||('试卷 '+today());
    var p={id:uid('p'),name:name,subject:$('upSubject').value.trim()||'未分类',date:today()};
    db.papers.push(p);
    list.forEach(function(q){q.id=uid('q');q.paper=p.id;db.questions.push(q);});
    save();active=p.id;renderAll();$('upMask').classList.remove('show');
    $('upText').value='';$('upName').value='';$('upFile').value='';parsed=[];$('formatTip').hidden=true;
    toast('已保存试卷与 '+list.length+' 道题目');
  });

  renderAll();
})();