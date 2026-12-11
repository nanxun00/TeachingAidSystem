(function(){
  var T=window.T,$=T.$,esc=T.esc;
  if(!T.requireLogin())return;
  T.mountTopbar('index.html');

  function readNotices(){
    try{return JSON.parse(localStorage.getItem('ca_notices_v2')||'[]');}catch(e){return [];}
  }
  var NTYPE={'1':{n:'教学通知',c:'blue'},'2':{n:'系统公告',c:'purple'},'3':{n:'资源更新',c:'green'}};
  function typeInfo(t){return NTYPE[t]||{n:'公告',c:'gray'};}
  function showNotice(id){
    var n=readNotices().filter(function(x){return x.id===id;})[0];if(!n)return;
    var mask=document.createElement('div');mask.className='nd-mask';
    mask.innerHTML='<div class="nd-box"><h3>'+esc(n.title)+'</h3>'+
      '<div class="meta">'+typeInfo(n.type).n+' · '+esc(n.createUserString||'—')+' · '+(n.publishTime?new Date(n.publishTime).toLocaleString('zh-CN'):'—')+'</div>'+
      '<p>'+esc(n.content||'这是公告的正文内容（演示）。公告由管理后台统一发布，教师端与学生端首页同步展示。').replace(/\n/g,'<br>')+'</p>'+
      '<div class="nd-close"><button class="btn btn-primary">知道了</button></div></div>';
    document.body.appendChild(mask);
    mask.querySelector('button').onclick=function(){mask.remove();};
    mask.onclick=function(e){if(e.target===mask)mask.remove();};
  }
  function renderNotices(){
    var arr=readNotices().filter(function(n){
      if(String(n.status)!=='3')return false;
      var sc=String(n.noticeScope||'1');
      return sc==='1'||sc==='2';
    });
    arr.sort(function(a,b){
      return (b.publishTime||0)-(a.publishTime||0);
    });
    arr=arr.slice(0,5);
    var h='<div class="section-title"><span class="bar"></span>通知公告<span class="note">来自管理后台发布的最新公告</span></div>';
    if(!arr.length){
      h+='<div class="card notice-card"><div class="empty" style="padding:20px">暂无已发布的公告</div></div>';
    }else{
      h+='<div class="card notice-card">'+arr.map(function(n){
        var ti=typeInfo(n.type),cat=ti.n,catCls=ti.c;
        var dt=n.publishTime?new Date(n.publishTime).toLocaleDateString('zh-CN'):'—';
        return '<div class="notice-line" data-id="'+esc(n.id)+'"><span class="nt">'+
          '<span class="tag '+catCls+' cat">'+cat+'</span>'+
          '<b>'+esc(n.title)+'</b></span><span class="meta">'+esc(n.createUserString||'—')+' · '+dt+'</span></div>';
      }).join('')+'</div>';
    }
    $('noticeArea').innerHTML=h;
    $('noticeArea').querySelectorAll('.notice-line').forEach(function(el){
      el.onclick=function(){showNotice(el.getAttribute('data-id'));};
    });
  }
  function render(){
    renderNotices();
    var cs=T.getClasses(),recs=T.getRecords(),students=T.getStudents();

    if(!cs.length){
      $('classesArea').innerHTML='<div class="section-title"><span class="bar"></span>班级概览</div>'+
        '<div class="empty">还没有班级数据<br>到「班级学生」新建班级后即可开始使用<br><br><a class="btn btn-primary" href="classes.html">去创建班级</a></div>';
      $('recentArea').innerHTML='';return;
    }

    $('classesArea').innerHTML='<div class="section-title"><span class="bar"></span>班级概览<span class="note">基于本班测试记录汇总</span></div>'+
      '<div class="card">'+cs.map(function(c){
        var rs=recs.filter(function(r){return r.classId===c.id;});
        var s=T.computeStats(rs);
        var weak=s.pts.filter(function(o){return o.rate<70;}).length;
        return '<div class="cls-line"><div class="nm"><b>'+esc(c.name)+'</b><span>'+esc(c.desc||'')+'</span></div>'+
          '<div class="metric"><b>'+(c.students||[]).length+'</b><span>学生</span></div>'+
          '<div class="metric"><b>'+rs.length+'</b><span>测试</span></div>'+
          '<div class="metric"><b>'+s.avg+'%</b><span>均分</span></div>'+
          '<div class="metric"><b style="color:'+(weak?'#d0524a':'#0e9f8a')+'">'+weak+'</b><span>薄弱点</span></div>'+
          '</div>';
      }).join('')+'</div>';

    var recent=recs.slice().sort(function(a,b){return b.ts-a.ts;}).slice(0,8);
    var nameOf={};students.forEach(function(s){nameOf[s.id]=s.name;});
    var classOf={};cs.forEach(function(c){classOf[c.id]=c.name;});
    $('recentArea').innerHTML='<div class="section-title"><span class="bar"></span>最近测试记录</div>'+
      '<div class="card">'+(recent.length?'<table><thead><tr><th>学生</th><th>班级</th><th>试卷</th><th>正确率</th><th>用时</th><th>时间</th></tr></thead><tbody>'+
      recent.map(function(r){
        return '<tr><td class="name">'+esc(nameOf[r.studentId]||'未分配')+'</td><td>'+esc(classOf[r.classId]||'—')+'</td>'+
          '<td>'+esc(r.paperName||'—')+'</td><td><span class="chip '+(r.accuracy>=80?'green':r.accuracy>=60?'amber':'red')+'">'+r.accuracy+'%</span></td>'+
          '<td>'+T.fmtTime(r.duration)+'</td><td style="color:var(--muted)">'+T.fmtDate(r.ts)+'</td></tr>';
      }).join('')+'</tbody></table>':'<div class="empty">暂无测试记录</div>')+'</div>';
  }

  render();
})();