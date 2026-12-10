(function(){
  var A=window.ADM,$=A.$,esc=A.esc;
  if(!A.requireLogin())return;
  A.mountShell('index.html','工作台');
  var user=A.currentUser();
  var hour=new Date().getHours();
  var greet=hour<9?'早上好':hour<=11?'上午好':hour<=13?'中午好':hour<=18?'下午好':'晚上好';

  var h='<div class="grid" style="grid-template-columns:1fr 280px;align-items:start;gap:14px">';
  h+='<div class="gap-sm">';
  // Welcome
  h+='<div class="card"><div class="card-bd welcome"><div class="av">'+(user.nickname||'管').slice(0,1)+'</div><div><h2>'+greet+'！'+esc(user.nickname)+'</h2><p>欢迎回来，一起让教学更高效、让学习更精准。</p></div></div></div>';
  // 我的项目
  var projects=[
    {n:'教学辅助系统',c:'#165dff',s:'迭代',d:'从课程资源到知识图谱，从智能题库到自动阅卷，一站式串联教学全流程，用数据驱动每一个教学决策。'}
  ];
  h+='<div class="card"><div class="card-hd"><h2>我的项目</h2></div><div class="card-bd">'+
    projects.map(function(p){return '<div class="proj"><div class="lg" style="background:'+p.c+'">'+p.n.slice(0,1)+'</div>'+
      '<div class="info"><b>'+p.n+'</b><p>'+p.d+'</p></div><span class="badge tag '+(p.s==='迭代'?'green':p.s==='归档'?'gray':'blue')+'">'+p.s+'</span></div>';}).join('')+'</div></div>';
  // 最近修改（教学辅助系统项目各模块）
  var projMods=['用户管理','角色管理','文件管理','通知公告','系统配置','接口文档','操作日志','个人中心'];
  var mods=A.getLogs().filter(function(l){return l.type==='修改'||l.type==='新增';}).slice(0,5).map(function(l,i){
    var colors=['#165dff','#00b42a','#722ed1','#ff7d00','#14c9c9'];
    var m=projMods[i%projMods.length];
    return {n:l.user||'管理员',a:l.type==='修改'?'修改了':'新增了',r:'教学辅助系统 · '+m+'模块',c:colors[i%colors.length],ts:l.ts};
  });
  h+='<div class="card"><div class="card-hd"><h2>最近修改</h2><span class="link" onclick="location.href=\'log.html\'">查看全部 ▾</span></div><div class="card-bd">'+
    (mods.length?mods.map(function(x){return '<div class="act-line"><div class="av" style="background:'+x.c+'">'+x.n.slice(0,1).toUpperCase()+'</div>'+
      '<div class="t"><b>'+esc(x.n)+'</b> '+x.a+' '+esc(x.r)+'</div><span style="color:var(--muted);font-size:11px;white-space:nowrap">'+A.fmtDate(x.ts)+'</span></div>';}).join(''):'<div style="color:var(--muted);font-size:12px">暂无修改记录</div>')+'</div></div>';
  h+='</div>';

  // 右栏
  h+='<div class="gap-sm">';
  h+='<div class="carousel"><b>教学辅助系统</b><span>让教学更高效，让学习更精准</span></div>';
  h+='<div class="card"><div class="card-hd"><h2>公告</h2><span class="link">更多</span></div><div class="card-bd">'+
    A.getNotices().slice(0,5).map(function(n){return '<div class="doc-link"><span>·</span><span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">'+
      esc(n.title)+'</span></div>';}).join('')+'</div></div>';
  h+='</div></div>';
  $('content').innerHTML=h;
})();