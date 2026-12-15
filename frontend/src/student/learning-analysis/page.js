(function(){
  var RKEY='edu_exam_records_v1';
  function $(id){return document.getElementById(id);}
  function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function load(k,d){try{return JSON.parse(localStorage.getItem(k))||d;}catch(e){return d;}}
  var TYPES={single:'单选题',multi:'多选题',blank:'填空题',judge:'判断题'};

  var stored=load(RKEY,[]);
  var usingDemo=!stored.length;

  /* 演示记录只使用真实测试记录中存在的字段：试卷名、时间、逐题作答与用时；正确率由逐题结果计算 */
  function demoRecords(){
    var qb=null;
    try{qb=JSON.parse(localStorage.getItem('edu_qb_v1')||'null');}catch(e){}
    var papers=(qb&&qb.papers||[]).slice(0,8);
    if(!papers.length){
      papers=['数据结构·第1章测试','线性表专项练习','栈与队列单元测','树与二叉树测验','图结构基础测试','查找算法练习','排序算法综合测','数据结构期末模拟']
        .map(function(n,i){return {id:'demo-p'+(i+1),name:n};});
    }
    var points=[];
    (qb&&qb.questions||[]).forEach(function(q){if(q.point&&points.indexOf(q.point)<0)points.push(q.point);});
    if(!points.length)points=['线性表','栈与队列','树与二叉树','图','查找','排序'];
    points=points.slice(0,6);
    var types=['single','multi','blank','judge'],scoreOf={single:5,multi:5,blank:4,judge:3};
    var rates=[.58,.64,.7,.76,.82,.88];
    return papers.map(function(p,i){
      var items=[];
      points.forEach(function(pt,ki){
        for(var j=0;j<2;j++){
          var type=types[(i+ki+j)%types.length];
          var ok=((i*7+ki*13+j*5)%100)<Math.round(rates[Math.min(ki,rates.length-1)]*100);
          items.push({point:pt,type:type,correct:ok,time:18+((i*9+ki*5+j*3)%25),subjective:false});
        }
      });
      var full=items.reduce(function(s,x){return s+scoreOf[x.type];},0);
      var got=items.reduce(function(s,x){return s+(x.correct?scoreOf[x.type]:0);},0);
      return {id:'demo-'+(i+1),paperId:p.id||('demo-p'+(i+1)),paperName:p.name,
        ts:Date.parse('2026-10-'+String(i+2).padStart(2,'0')+'T09:00:00'),
        items:items,accuracy:full?Math.round(got/full*100):0,
        duration:items.reduce(function(s,x){return s+x.time;},0)};
    });
  }

  function loadRecords(){
    var rs=stored.slice().sort(function(a,b){return a.ts-b.ts;});
    return rs.length?rs:demoRecords();
  }

  function compute(rs){
    rs=(rs||loadRecords()).slice().sort(function(a,b){return a.ts-b.ts;});
    var all=[];rs.forEach(function(r){(r.items||[]).forEach(function(x){all.push(x);});});
    var obj=all.filter(function(x){return !x.subjective&&x.type!=='short';});
    var avg=rs.length?Math.round(rs.reduce(function(s,r){return s+(r.accuracy||0);},0)/rs.length):0;
    var avgTime=obj.length?Math.round(obj.reduce(function(s,x){return s+(x.time||0);},0)/obj.length):0;
    var byP={};
    obj.forEach(function(x){var p=x.point||'未分类';byP[p]=byP[p]||{t:0,r:0};byP[p].t++;if(x.correct)byP[p].r++;});
    var pts=Object.keys(byP).map(function(p){return {name:p,rate:Math.round(byP[p].r/byP[p].t*100)};}).sort(function(a,b){return a.rate-b.rate;});
    var byT={};
    obj.forEach(function(x){var t=x.type;byT[t]=byT[t]||{t:0,r:0};byT[t].t++;if(x.correct)byT[t].r++;});
    var types=Object.keys(byT).map(function(k){return {k:k,rate:Math.round(byT[k].r/byT[k].t*100)};}).sort(function(a,b){return a.rate-b.rate;});
    var trend=rs.slice(-8).map(function(r){return r.accuracy||0;});
    return {testCount:rs.length,objCount:obj.length,avg:avg,avgTime:avgTime,trend:trend,pts:pts,types:types};
  }

  function radarSvg(dims){
    var cx=109,cy=100,R=76,n=4;
    function pt(i,r){var a=-Math.PI/2+i*2*Math.PI/n;return [cx+Math.cos(a)*r,cy+Math.sin(a)*r];}
    var s='';
    [1,.68,.36].forEach(function(f){
      var ps=[0,1,2,3].map(function(i){var p=pt(i,R*f);return p[0].toFixed(1)+','+p[1].toFixed(1);}).join(' ');
      s+='<polygon points="'+ps+'" fill="none" stroke="#e8edf4"/>';
    });
    [0,1,2,3].forEach(function(i){var p=pt(i,R);s+='<line x1="'+cx+'" y1="'+cy+'" x2="'+p[0].toFixed(1)+'" y2="'+p[1].toFixed(1)+'" stroke="#e8edf4"/>';});
    var dp=[0,1,2,3].map(function(i){var p=pt(i,R*dims[i].v/100);return p[0].toFixed(1)+','+p[1].toFixed(1);}).join(' ');
    s+='<polygon points="'+dp+'" fill="rgba(37,99,235,.15)" stroke="#2563eb" stroke-width="2"/>';
    [0,1,2,3].forEach(function(i){var p=pt(i,R*dims[i].v/100);s+='<circle cx="'+p[0].toFixed(1)+'" cy="'+p[1].toFixed(1)+'" r="3.4" fill="#2563eb"/>';});
    var pos=[[0,-88,'middle'],[92,4,'end'],[0,98,'middle'],[-92,4,'start']];
    dims.forEach(function(d,i){s+='<text x="'+(cx+pos[i][0])+'" y="'+(cy+pos[i][1])+'" font-size="10" fill="#98a1af" text-anchor="'+pos[i][2]+'">'+d.name+' '+d.v+'</text>';});
    return s;
  }

  function trendSvg(vals){
    var W=470,H=196,L=38,R=14,T=18,B=26,max=100,min=40;
    function X(i){return L+i*(W-L-R)/Math.max(1,vals.length-1);}
    function Y(v){return T+(max-v)/(max-min)*(H-T-B);}
    var s='<defs><linearGradient id="tg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="rgba(37,99,235,.22)"/><stop offset="1" stop-color="rgba(37,99,235,0)"/></linearGradient></defs>';
    [90,75,60,45].forEach(function(v){var y=Y(v);s+='<line x1="'+L+'" y1="'+y.toFixed(1)+'" x2="'+(W-R)+'" y2="'+y.toFixed(1)+'" stroke="#f0f2f6"/><text x="'+(L-8)+'" y="'+(y+3).toFixed(1)+'" font-size="10" fill="#b1b9c6" text-anchor="end">'+v+'</text>';});
    var d=vals.map(function(v,i){return (i?'L':'M')+X(i).toFixed(1)+','+Y(v).toFixed(1);}).join(' ');
    s+='<path class="area" d="'+d+' L'+X(vals.length-1).toFixed(1)+','+(H-B)+' L'+X(0).toFixed(1)+','+(H-B)+' Z"/>';
    s+='<path class="line" d="'+d+'"/>';
    vals.forEach(function(v,i){s+='<circle cx="'+X(i).toFixed(1)+'" cy="'+Y(v).toFixed(1)+'" r="3.8" fill="#fff" stroke="#2563eb" stroke-width="2.2"/><text x="'+X(i).toFixed(1)+'" y="'+(H-4)+'" font-size="10" fill="#9aa3b1" text-anchor="middle">T'+(i+1)+'</text>';});
    return s;
  }

  function barRows(items){
    return items.map(function(o){
      var cls=o.rate>=80?'g':o.rate>=60?'y':'r';
      var color=cls==='g'?'#0e9f8a':cls==='y'?'#d08a2e':'#d0524a';
      var label=cls==='g'?'掌握':cls==='y'?'一般':'薄弱';
      var name=o.name||(TYPES[o.k]||o.k);
      return '<div class="mrow"><span class="n" title="'+esc(name)+'">'+esc(name)+'</span><span class="t"><i data-w="'+o.rate+'%" style="background:'+color+'"></i></span><span class="v">'+o.rate+'%</span><span class="lv '+cls+'">'+label+'</span></div>';
    }).join('');
  }

  function buildAi(d,rangeTxt){
    var strong=d.pts.filter(function(o){return o.rate>=80;});
    var weak=d.pts.filter(function(o){return o.rate<70;});
    var weakType=d.types[0];
    var rise=(d.trend.length>1)?d.trend[d.trend.length-1]-d.trend[0]:0;
    var trendDir=d.trend.length<2?'样本较少':rise>0?'逐步提高':rise<0?'有所波动':'基本平稳';
    var lift=(d.trend.length>1&&rise>0)?'，较初期提升 '+rise+' 个百分点':'';
    var lead='本次分析范围为 '+esc(rangeTxt)+'，涵盖 '+d.testCount+' 套试卷、'+d.objCount+' 道客观题，整体正确率 '+d.avg+'%，成绩'+trendDir+'趋势'+lift+'。';
    var strongText=strong.length?('正确率较高的知识点有 '+strong.slice(-4).map(function(o){return esc(o.name)+'（'+o.rate+'%）';}).join('、')+'。'):'目前暂无正确率达到 80% 的知识点。';
    var weakText=weak.length?('正确率偏低的是 '+weak.slice(0,4).map(function(o){return esc(o.name)+'（'+o.rate+'%）';}).join('、')+'，建议优先复习。'):'各知识点正确率均在 70% 以上。';
    var typeText=weakType?('从题型看，「'+(TYPES[weakType.k]||weakType.k)+'」正确率最低（'+weakType.rate+'%）。'):'暂无题型统计数据。';
    var timeText='平均单题用时 '+d.avgTime+' 秒，可作为限时练习的参考。';
    return '<div class="ai-result"><div class="ai-lead">'+lead+strongText+weakText+typeText+timeText+'</div></div>';
  }

  function render(){
    var records=loadRecords();
    var d=compute(records);
    var strong=d.pts.filter(function(o){return o.rate>=80;});
    var weak=d.pts.filter(function(o){return o.rate<70;});
    var weakType=d.types[0];
    var grade=d.avg>=85?'优秀':d.avg>=75?'良好':d.avg>=60?'及格':'需加强';
    var lastAcc=d.trend.length?d.trend[d.trend.length-1]:d.avg;
    var firstAcc=d.trend.length?d.trend[0]:d.avg;
    var covered=d.pts.length?Math.round(d.pts.filter(function(o){return o.rate>=70;}).length/d.pts.length*100):0;
    var dims=[
      {name:'正确率',v:d.avg},
      {name:'最近测试',v:lastAcc},
      {name:'初期测试',v:firstAcc},
      {name:'达标知识点',v:covered}
    ];
    var rise=(d.trend.length>1)?d.trend[d.trend.length-1]-d.trend[0]:0;
    var lastStep=d.trend.length>1?d.trend[d.trend.length-1]-d.trend[d.trend.length-2]:0;
    var lastCls=lastStep>=0?'up':'bad';
    var lastTxt=(lastStep>=0?'↑ 较上次 +':'↓ 较上次 ')+lastStep+'%';

    var now=new Date();
    function pad(n){return n<10?'0'+n:''+n;}
    var stamp=now.getFullYear()+'-'+pad(now.getMonth()+1)+'-'+pad(now.getDate())+' '+pad(now.getHours())+':'+pad(now.getMinutes());
    var rno=String(now.getFullYear())+pad(now.getMonth()+1)+pad(now.getDate());

    var h=[];
    h.push('<div class="sheet">');
    h.push('<div class="cover"><div class="in"><div class="eyebrow">LEARNING ANALYTICS · 教学辅助系统</div><h1>学情分析</h1><div class="who">'+
      '<span>分析对象 <b>'+(usingDemo?'演示记录 · 示例数据':'本机学习者')+'</b></span>'+
      '<span>数据范围 <b>近 '+d.testCount+' 次测试 / '+d.objCount+' 道客观题</b></span>'+
      '<span>生成时间 <b>'+stamp+'</b></span></div>'+
      '<div class="acts"><button class="btn btn-primary" id="btnAiTop">生成分析报告</button><button class="btn btn-ghost" id="btnPrint">打印报告</button></div></div>'+
      '<div class="no">REPORT NO.<b>AR-'+rno+'-01</b></div></div>');

    var C=(2*Math.PI*61).toFixed(2), dash=(d.avg/100*2*Math.PI*61).toFixed(2);
    h.push('<div class="hero"><div class="bigscore"><div class="ring"><svg viewBox="0 0 150 150">'+
      '<circle cx="75" cy="75" r="61" fill="none" stroke="#eef1f5" stroke-width="11"/>'+
      '<circle class="fg" cx="75" cy="75" r="61" fill="none" stroke="#2563eb" stroke-width="11" stroke-linecap="round" stroke-dasharray="0 '+C+'" data-dash="'+dash+' '+C+'"/>'+
      '</svg><div class="n"><b>'+d.avg+'</b><span>综合正确率</span></div></div><div class="grade">整体评级 <b>'+grade+'</b></div></div>');
    h.push('<div class="metrics">'+
      '<div class="metric"><div class="k">平均正确率</div><div class="v">'+d.avg+'<small>%</small></div><div class="d '+lastCls+'">'+lastTxt+'</div></div>'+
      '<div class="metric"><div class="k">累计测试</div><div class="v">'+d.testCount+'<small> 次</small></div><div class="d">共 '+d.objCount+' 道客观题</div></div>'+
      '<div class="metric"><div class="k">平均单题用时</div><div class="v">'+d.avgTime+'<small> 秒</small></div><div class="d">来自逐题记录</div></div>'+
      '<div class="metric"><div class="k">薄弱知识点</div><div class="v">'+weak.length+'<small> 个</small></div><div class="d">正确率低于 70%</div></div>'+
      '</div></div>');

    h.push('<div class="body">');

    var NTYPE={'1':{n:'教学通知',c:'blue'},'2':{n:'系统公告',c:'purple'},'3':{n:'资源更新',c:'green'}};
    var notices=load('ca_notices_v2',[]).filter(function(n){
      if(String(n.status)!=='3')return false;
      var sc=String(n.noticeScope||'1');
      return sc==='1'||sc==='3';
    });
    notices.sort(function(a,b){return (b.publishTime||0)-(a.publishTime||0);});
    notices=notices.slice(0,5);
    h.push('<div class="notice-block"><div class="notice-hd"><span class="dot-b"></span>通知公告<span class="note">来自管理后台发布的最新公告</span></div>'+
      (notices.length?notices.map(function(n){
        var dt=n.publishTime?new Date(n.publishTime).toLocaleDateString('zh-CN'):'—';
        var ti=NTYPE[n.type]||{n:'公告',c:'gray'};
        return '<div class="notice-row" data-nid="'+esc(n.id)+'"><span class="n-tag '+ti.c+'">'+ti.n+'</span>'+
          '<b>'+esc(n.title)+'</b><span class="meta">'+dt+'</span></div>';
      }).join(''):'<div class="notice-empty">暂无已发布的公告</div>')+'</div>');

    h.push('<div class="block"><div class="bh"><span class="idx">01</span><h2>学情报告</h2><span class="note">选择试卷范围后手动生成</span></div>'+
      '<div class="ai-card"><div class="ai-top">'+
      '<div class="ai-top-line"><span class="t">可分析全部试卷、指定一套，或勾选多套试卷；结论均由所选测试记录计算。</span><button class="btn btn-primary" id="btnAi">生成分析报告</button></div>'+
      '<div class="scope-row"><span class="scope-label">分析范围</span><div class="seg">'+
      '<button type="button" class="seg-btn active" data-mode="all">全部试卷</button>'+
      '<button type="button" class="seg-btn" data-mode="pick">指定试卷</button>'+
      '</div><span class="scope-label" id="scopeCount">（共 '+records.length+' 套）</span></div>'+
      '<div class="picker" id="picker" hidden>'+
      '<div class="picker-box" id="pickerBox"></div>'+
      '<div class="picker-panel" id="pickerPanel" hidden>'+
      '<div class="picker-search"><input type="text" id="paperSearch" placeholder="搜索试卷名称…"><button type="button" id="selAll">全选</button><button type="button" id="clearSel">清空</button></div>'+
      '<div class="picker-options" id="pickerOptions"></div>'+
      '</div></div><div class="scope-tip" id="scopeTip"></div>'+
      '</div>'+
      '<div class="ai-body" id="aiBody"><div class="ai-empty">'+
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v3m0 12v3M3 12h3m12 0h3"/><circle cx="12" cy="12" r="4"/><path d="m5.6 5.6 2.1 2.1m8.6 8.6 2.1 2.1m0-12.8-2.1 2.1m-8.6 8.6-2.1 2.1"/></svg>'+
      '<span>尚未生成分析。选择试卷范围后点击「生成分析报告」。</span></div></div></div></div>');

    h.push('<div class="block"><div class="bh"><span class="idx">02</span><h2>答题表现</h2><span class="note">指标来自测试记录</span></div><div class="charts">'+
      '<div class="chart"><h3>答题表现概览</h3><div class="note">正确率 / 最近与初期测试 / 达标知识点占比</div><div class="radar-row">'+
      '<svg viewBox="0 0 218 206">'+radarSvg(dims)+'</svg><div class="rl">'+
      dims.map(function(x){var c=x.v>=80?'#0e9f8a':x.v>=60?'#2563eb':'#d08a2e';return '<div class="i"><div class="a"><span>'+x.name+'</span><b>'+x.v+'</b></div><div class="bar"><i data-w="'+x.v+'%" style="background:'+c+'"></i></div></div>';}).join('')+
      '</div></div></div>'+
      '<div class="chart trend"><h3>正确率趋势</h3><div class="note">近 '+d.trend.length+' 次测试'+(d.trend.length?' · '+d.trend[0]+'% → '+d.trend[d.trend.length-1]+'%':'')+'</div>'+
      '<svg viewBox="0 0 470 196" preserveAspectRatio="none">'+trendSvg(d.trend)+'</svg></div>'+
      '</div></div>');

    h.push('<div class="block"><div class="bh"><span class="idx">03</span><h2>知识点与题型</h2><span class="note">按正确率排序，低正确率优先复习</span></div><div class="mastery">'+
      '<div><h4>知识点正确率</h4>'+barRows(d.pts)+'</div>'+
      '<div><h4>题型正确率</h4>'+barRows(d.types)+'</div></div></div>');

    h.push('</div></div>');

    $('wrap').innerHTML=h.join('');

    document.querySelectorAll('.notice-row').forEach(function(el){
      el.onclick=function(){
        var n=load('ca_notices_v2',[]).filter(function(x){return x.id===el.getAttribute('data-nid');})[0];
        if(!n)return;
        var mask=document.createElement('div');mask.className='nd-mask';
        mask.innerHTML='<div class="nd-box"><h3>'+esc(n.title)+'</h3>'+
          '<div class="meta">'+(({'1':'教学通知','2':'系统公告','3':'资源更新'})[n.type]||'公告')+' · '+esc(n.createUserString||'—')+' · '+(n.publishTime?new Date(n.publishTime).toLocaleString('zh-CN'):'—')+'</div>'+
          '<p>'+esc(n.content||'这是公告的正文内容。公告由管理后台统一发布。').replace(/\n/g,'<br>')+'</p>'+
          '<div class="nd-close"><button class="btn btn-primary">知道了</button></div></div>';
        document.body.appendChild(mask);
        mask.querySelector('button').onclick=function(){mask.remove();};
        mask.onclick=function(e){if(e.target===mask)mask.remove();};
      };
    });

    setTimeout(function(){
      document.querySelectorAll('[data-w]').forEach(function(el){el.style.width=el.getAttribute('data-w');});
      var fg=document.querySelector('.ring circle.fg');
      if(fg)fg.setAttribute('stroke-dasharray',fg.getAttribute('data-dash'));
      var line=document.querySelector('.trend .line');
      if(line){var len=line.getTotalLength();line.style.strokeDasharray=len;line.style.strokeDashoffset=len;requestAnimationFrame(function(){line.style.transition='stroke-dashoffset 1.2s ease';line.style.strokeDashoffset=0;});}
    },120);

    $('btnPrint').addEventListener('click',function(){window.print();});

    var scopeMode='all';
    var segBtns=document.querySelectorAll('.seg-btn');
    var picker=$('picker');
    var pickerBox=$('pickerBox');
    var pickerPanel=$('pickerPanel');
    var paperSearch=$('paperSearch');
    var pickerOptions=$('pickerOptions');
    var scopeTip=$('scopeTip');
    var scopeCount=$('scopeCount');
    var selectedIds={};

    function fmtDate(ts){var d=new Date(ts);return (d.getMonth()+1)+'/'+d.getDate();}
    function updateScopeCount(){
      var n=Object.keys(selectedIds).length;
      scopeCount.textContent=scopeMode==='all'?('（共 '+records.length+' 套）'):('（已选 '+n+' / '+records.length+' 套）');
    }
    function renderBox(){
      var picked=records.filter(function(r){return selectedIds[r.id];});
      if(!picked.length){pickerBox.innerHTML='<span class="picker-ph">点击选择试卷（可搜索、可多选）</span>';return;}
      var html=picked.slice(0,4).map(function(r){return '<span class="ptag"><span>'+esc(r.paperName||'试卷')+'</span><i data-rm="'+esc(r.id)+'" title="移除">×</i></span>';}).join('');
      if(picked.length>4)html+='<span class="ptag more">等 '+picked.length+' 套</span>';
      pickerBox.innerHTML=html;
    }
    function renderOptions(){
      var q=(paperSearch.value||'').trim().toLowerCase();
      var list=records.filter(function(r){return !q||String(r.paperName||'').toLowerCase().indexOf(q)>=0;});
      if(!list.length){pickerOptions.innerHTML='<div class="picker-empty">没有匹配的试卷</div>';return;}
      pickerOptions.innerHTML=list.map(function(r){
        return '<label class="popt"><input type="checkbox" value="'+esc(r.id)+'"'+(selectedIds[r.id]?' checked':'')+'><span>'+esc(r.paperName||'试卷')+'</span><span class="date">'+fmtDate(r.ts)+'</span></label>';
      }).join('');
    }
    function setMode(mode){
      scopeMode=mode;
      segBtns.forEach(function(b){b.classList.toggle('active',b.getAttribute('data-mode')===mode);});
      picker.hidden=(mode!=='pick');
      pickerPanel.hidden=true;
      scopeTip.textContent='';
      if(mode==='pick'&&!Object.keys(selectedIds).length){
        records.slice(-3).forEach(function(r){selectedIds[r.id]=1;});
        renderBox();
      }
      updateScopeCount();
    }
    segBtns.forEach(function(b){b.addEventListener('click',function(){setMode(b.getAttribute('data-mode'));});});

    pickerBox.addEventListener('click',function(e){
      if(e.target&&e.target.getAttribute('data-rm')){
        delete selectedIds[e.target.getAttribute('data-rm')];
        renderBox();renderOptions();updateScopeCount();scopeTip.textContent='';
        return;
      }
      pickerPanel.hidden=!pickerPanel.hidden;
      if(!pickerPanel.hidden){paperSearch.value='';renderOptions();paperSearch.focus();}
    });
    pickerOptions.addEventListener('change',function(e){
      if(!e.target||e.target.type!=='checkbox')return;
      if(e.target.checked)selectedIds[e.target.value]=1;else delete selectedIds[e.target.value];
      renderBox();updateScopeCount();scopeTip.textContent='';
    });
    $('selAll').addEventListener('click',function(){
      var q=(paperSearch.value||'').trim().toLowerCase();
      records.filter(function(r){return !q||String(r.paperName||'').toLowerCase().indexOf(q)>=0;}).forEach(function(r){selectedIds[r.id]=1;});
      renderOptions();renderBox();updateScopeCount();scopeTip.textContent='';
    });
    $('clearSel').addEventListener('click',function(){
      selectedIds={};renderOptions();renderBox();updateScopeCount();scopeTip.textContent='';
    });
    paperSearch.addEventListener('input',renderOptions);
    document.addEventListener('click',function(e){if(!picker.contains(e.target))pickerPanel.hidden=true;});

    function selectedRecords(){
      if(scopeMode==='all')return records;
      return records.filter(function(r){return selectedIds[r.id];});
    }

    function runAi(){
      var body=$('aiBody');
      if(!body||body.dataset.loading)return;
      var sel=selectedRecords();
      if(!sel.length){scopeTip.textContent='请至少勾选一套试卷后再生成分析。';return;}
      var d2=compute(sel);
      var rangeTxt=scopeMode==='all'?('全部 '+sel.length+' 套试卷'):
        (sel.length===1?('1 套试卷：'+(sel[0].paperName||'试卷')):
         sel.length+' 套试卷：'+sel.slice(0,2).map(function(r){return r.paperName||'试卷';}).join('、')+(sel.length>2?' 等':''));
      scopeTip.textContent='';
      body.dataset.loading='1';
      body.innerHTML='<div class="ai-think"><span class="orb"></span>正在分析「'+esc(rangeTxt)+'」…</div>';
      setTimeout(function(){
        body.removeAttribute('data-loading');
        body.innerHTML=buildAi(d2,rangeTxt);
      },720);
    }
    updateScopeCount();
    $('btnAi').addEventListener('click',runAi);
    $('btnAiTop').addEventListener('click',function(){
      var card=document.querySelector('.ai-card');
      if(card)card.scrollIntoView({behavior:'smooth',block:'center'});
      runAi();
    });
  }

  render();
})();