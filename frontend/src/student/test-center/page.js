(function(){
  var PKEY='edu_papers_v1', QKEY='edu_qb_v1', RKEY='edu_exam_records_v1';
  function $(id){return document.getElementById(id);}
  function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function load(k,d){try{return JSON.parse(localStorage.getItem(k))||d;}catch(e){return d;}}
  function fmtTime(sec){sec=Math.round(sec||0);var m=Math.floor(sec/60),s=sec%60;return (m?m+' 分 ':'')+s+' 秒';}
  function fmtDate(ts){var d=new Date(ts);return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')+' '+String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0');}
  function papers(){return load(PKEY,[]);}
  function questions(){return load(QKEY,{}).questions||[];}
  function records(){return load(RKEY,[]);}
  /* 首次进入时准备一份可直接测试的示例试卷（题库为空则一并初始化） */
  if(!questions().length){
    var seedQs=[
      {id:'q1',paper:'pDemo',type:'single',point:'栈与队列',difficulty:'easy',score:5,stem:'下列关于栈的说法正确的是（  ）。',options:['A. 先进先出','B. 先进后出','C. 随机进出','D. 只能从队尾进入'],answer:'B',analysis:'栈遵循先进后出。'},
      {id:'q2',paper:'pDemo',type:'single',point:'栈与队列',difficulty:'medium',score:5,stem:'一个栈的入栈序列为 a、b、c，则不可能的出栈序列是（  ）。',options:['A. c、b、a','B. b、c、a','C. c、a、b','D. a、b、c'],answer:'C',analysis:'c 先出栈后栈顶为 b，a 不可能先于 b 出栈。'},
      {id:'q3',paper:'pDemo',type:'blank',point:'栈与队列',difficulty:'easy',score:4,stem:'队列的操作原则是________。',options:[],answer:'先进先出',analysis:'队尾插入、队头删除。'},
      {id:'q4',paper:'pDemo',type:'judge',point:'栈与队列',difficulty:'easy',score:3,stem:'循环队列一定无法区分队空和队满。（  ）',options:[],answer:'错误',analysis:'可通过牺牲一个单元或计数变量区分。'},
      {id:'q5',paper:'pDemo',type:'single',point:'树与二叉树',difficulty:'medium',score:5,stem:'一棵完全二叉树有 7 个结点，其高度为（  ）。',options:['A. 2','B. 3','C. 4','D. 5'],answer:'B',analysis:'按层序编号 1~7，共 3 层。'},
      {id:'q6',paper:'pDemo',type:'multi',point:'图',difficulty:'medium',score:5,stem:'以下属于图的最短路径算法的有（  ）。',options:['A. Dijkstra 算法','B. Floyd 算法','C. Prim 算法','D. Kruskal 算法'],answer:'A,B',analysis:'Prim 与 Kruskal 用于最小生成树。'},
      {id:'q7',paper:'pDemo',type:'blank',point:'查找',difficulty:'easy',score:4,stem:'折半查找要求线性表采用________存储结构且元素有序。',options:[],answer:'顺序',analysis:'需要随机访问中间元素。'},
      {id:'q8',paper:'pDemo',type:'single',point:'排序',difficulty:'medium',score:5,stem:'下列排序算法中平均时间复杂度为 O(nlogn) 的是（  ）。',options:['A. 冒泡排序','B. 直接插入排序','C. 归并排序','D. 选择排序'],answer:'C',analysis:'归并排序平均 O(nlogn)。'},
      {id:'q9',paper:'pDemo',type:'judge',point:'排序',difficulty:'medium',score:3,stem:'稳定的排序算法不会改变相同关键字元素的相对次序。（  ）',options:[],answer:'正确',analysis:'稳定排序的定义。'}
    ];
    try{localStorage.setItem(QKEY,JSON.stringify({papers:[],questions:seedQs}));}catch(e){}
  }
  if(!papers().length){
    var demo={id:'pDemo',name:'数据结构·综合测试卷（示例）',date:new Date().toISOString().slice(0,10),
      ids:['q1','q2','q3','q4','q5','q6','q7','q8','q9']};
    try{localStorage.setItem(PKEY,JSON.stringify([demo]));}catch(e){}
  }
  var DOC='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>';

  function render(){
    var ps=papers(), rs=records(), qs=questions();
    var avg=rs.length?Math.round(rs.reduce(function(s,r){return s+(r.accuracy||0);},0)/rs.length):0;
    var totalTime=rs.reduce(function(s,r){return s+(r.duration||0);},0);
    $('statCards').innerHTML=[['可用试卷',ps.length],['已完成测试',rs.length],['平均正确率',avg+'%'],['累计用时',fmtTime(totalTime)]]
      .map(function(x){return '<div class="stat-card"><div class="num">'+x[1]+'</div><div class="lbl">'+x[0]+'</div></div>';}).join('');

    $('paperGrid').innerHTML=ps.length?ps.map(function(p){
      var ids=(p.ids||[]).filter(function(id){return qs.some(function(q){return q.id===id;});});
      var score=ids.reduce(function(s,id){var q=qs.filter(function(x){return x.id===id;})[0];return s+(+(q&&q.score)||0);},0);
      var tries=rs.filter(function(r){return r.paperId===p.id;}).length;
      return '<div class="pcard"><div class="pt"><span class="pic">'+DOC+'</span><div><div class="pname">'+esc(p.name)+'</div><div class="pmeta">'+esc(p.date||'')+'</div></div></div>'+
        '<div class="pstats"><div><b>'+ids.length+'</b>道题</div><div><b>'+score+'</b>总分</div><div><b>'+tries+'</b>次测试</div></div>'+
        '<div class="pfoot"><span style="font-size:12px;color:var(--muted)">'+esc((ids[0]&&(qs.filter(function(q){return q.id===ids[0];})[0]||{}).point)||'综合知识点')+'</span>'+
        '<a class="btn btn-primary" href="test-take.html?paper='+encodeURIComponent(p.id)+'">开始测试</a></div></div>';
    }).join(''):'<div class="empty-note" style="grid-column:1/-1">还没有可用试卷。请先在「智能组卷」页组卷并保存。<br><a href="paper-gen.html">前往智能组卷 →</a></div>';

    $('recordBadge').textContent='共 '+rs.length+' 条';
    $('recordBody').innerHTML=rs.length?rs.slice().sort(function(a,b){return b.ts-a.ts;}).map(function(r){
      var cls=r.accuracy>=80?'high':r.accuracy>=60?'mid':'low';
      return '<tr><td class="name">'+esc(r.paperName)+'</td><td class="score '+cls+'">'+r.score+' / '+r.total+'</td>'+
        '<td class="score '+cls+'">'+(r.accuracy||0)+'%</td><td>'+fmtTime(r.duration)+'</td><td style="color:var(--muted);font-size:13px">'+fmtDate(r.ts)+'</td>'+
        '<td class="op"><a href="test-result.html?id='+encodeURIComponent(r.id)+'">查看结果</a><span class="danger" data-del="'+r.id+'">删除</span></td></tr>';
    }).join(''):'<tr><td colspan="6" style="text-align:center;color:var(--muted);padding:28px">暂无测试记录，选一套试卷开始吧</td></tr>';
  }
  $('recordBody').addEventListener('click',function(e){
    var d=e.target.closest('[data-del]');if(!d)return;
    if(!confirm('删除这条测试记录？'))return;
    try{localStorage.setItem(RKEY,JSON.stringify(records().filter(function(r){return r.id!==d.dataset.del;})));}catch(e){}
    render();
  });
  render();
})();