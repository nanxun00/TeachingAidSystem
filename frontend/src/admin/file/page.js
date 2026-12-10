(function(){
  var A=window.ADM,$=A.$,esc=A.esc;
  if(!A.requireLogin())return;
  A.mountShell('file.html','文件管理');
  var CATS=['管理员','教师','学生','访客'];
  var cat='教师',kw='',page=1,size=8,selectedUser=null,tab='kb';

  function sizeFmt(b){if(b==null)return '—';if(b<1024)return b+' B';if(b<1048576)return (b/1024).toFixed(1)+' KB';if(b<1073741824)return (b/1048576).toFixed(1)+' MB';return (b/1073741824).toFixed(2)+' GB';}
  function results(){
    var all=A.getUsers().filter(function(u){return u.category===cat;});
    var k=kw.trim().toLowerCase();
    // 账号搜索：命中账号/昵称，无关键词时只展示少量示例，绝不铺开上万人
    var list=k?all.filter(function(u){return (u.username+' '+u.nickname).toLowerCase().indexOf(k)>=0;}):all.slice(0,3);
    return list;
  }
  function contentOf(user){
    if(!user)return [];
    // 演示数据：按账号稳定生成该用户的知识库/试题库内容
    var kb=[
      {name:'数据结构教学大纲.pdf',type:3,size:1.2*1048576,date:Date.now()-6*86400000},
      {name:'第03章-栈与队列.pptx',type:3,size:3.8*1048576,date:Date.now()-12*86400000},
      {name:'算法导论视频.mp4',type:4,size:248*1048576,date:Date.now()-20*86400000},
      {name:'知识点思维导图.png',type:2,size:860*1024,date:Date.now()-30*86400000}
    ];
    var qb=[
      {name:'数据结构章节试题库(120题)',count:120,date:Date.now()-5*86400000},
      {name:'期末模拟试卷 A',count:35,date:Date.now()-11*86400000},
      {name:'图论专项练习',count:48,date:Date.now()-18*86400000}
    ];
    return {kb:kb,qb:qb};
  }
  function render(){
    var list=results();
    var pages=Math.max(1,Math.ceil(list.length/size));if(page>pages)page=pages;
    var pageList=list.slice((page-1)*size,page*size);

    var h='<div class="page-head"><div><h1>文件管理</h1><div class="sub">按分类检索账号，查看该账号名下的知识库与试题库内容</div></div></div>';
    h+='<div class="card"><div class="card-bd">';
    // 分类
    h+='<div style="display:flex;gap:8px;margin-bottom:16px">'+CATS.map(function(c){
      return '<span class="cat-chip'+(cat===c?' active':'')+'" onclick="pickCat(\''+c+'\')">'+c+'</span>';}).join('')+'</div>';
    // 账号搜索
    h+='<div class="searchbar"><input class="input" id="kw" placeholder="输入账号或姓名搜索，例如 zhangsan / 张老师" value="'+esc(kw)+'" style="max-width:420px">'+
      '<button class="btn btn-primary" id="btnSearch">搜索</button><button class="btn" id="btnClear">清空</button></div>';
    h+='<div class="search-hint">'+(!kw.trim()?'未输入关键词时仅展示少量示例账号，输入账号/姓名可精确检索（支持上万用户）。':'')+'</div>';

    h+='<div class="grid" style="grid-template-columns:340px 1fr;align-items:start;margin-top:14px">';
    // 左：账号结果
    h+='<div style="border:1px solid var(--line2);border-radius:8px;overflow:hidden"><div style="background:#f7f8fa;padding:9px 12px;font-size:12px;color:var(--muted)">账号列表（'+list.length+'）</div>';
    if(!pageList.length)h+='<div class="empty" style="padding:30px">未找到匹配的账号</div>';
    pageList.forEach(function(u){
      var active=selectedUser&&selectedUser.id===u.id;
      h+='<div class="list-row" style="padding:10px 12px;cursor:pointer;'+(active?'background:var(--primary-soft)':'')+'" onclick="pickUser(\''+u.id+'\')">'+
        '<span class="avatar-sm" style="background:'+A.colorOf(u.nickname)+'">'+esc(u.nickname.slice(0,1))+'</span>'+
        '<div class="tx"><b>'+esc(u.nickname)+'</b><span>'+esc(u.username)+' · '+esc(u.category)+'</span></div></div>';
    });
    if(pages>1){
      h+='<div class="pager" style="margin:0;padding:10px;border-top:1px solid var(--line2)"><button '+(page<=1?'disabled':'')+' onclick="go('+(page-1)+')">上一页</button><span>'+page+' / '+pages+'</span><button '+(page>=pages?'disabled':'')+' onclick="go('+(page+1)+')">下一页</button></div>';
    }
    h+='</div>';
    // 右：该账号内容
    h+='<div>';
    if(!selectedUser||selectedUser.category!==cat){
      h+='<div class="empty">从左侧选择一个账号，查看其知识库与试题库内容</div>';
    }else{
      h+='<div style="display:flex;align-items:center;gap:10px;margin-bottom:12px"><b style="font-size:15px">'+esc(selectedUser.nickname)+' ('+esc(selectedUser.username)+')</b><span class="tag '+(A.ENUM.category[selectedUser.category]||'gray')+'">'+esc(selectedUser.category)+'</span></div>';
      h+='<div class="tabs card"><button class="'+(tab==='kb'?'active':'')+'" onclick="setTab(\'kb\')">知识库</button><button class="'+(tab==='qb'?'active':'')+'" onclick="setTab(\'qb\')">试题库</button></div>';
      var data=contentOf(selectedUser);
      if(tab==='kb'){
        h+='<div class="kb-card"><h4>📚 知识库资料（'+data.kb.length+'）</h4>'+data.kb.map(function(f){
          var ic={2:'IMG',3:'DOC',4:'VID'}[f.type]||'DOC';var cs={2:'#165dff',3:'#00b42a',4:'#722ed1'}[f.type]||'#86909c';
          return '<div class="row"><span class="file-ic" style="background:'+cs+'">'+ic+'</span><span style="flex:1">'+esc(f.name)+'</span><span class="size-fmt">'+sizeFmt(f.size)+'</span><span class="size-fmt">'+A.fmtDate(f.date)+'</span></div>';
        }).join('')+'</div>';
      }else{
        h+='<div class="kb-card"><h4>📝 试题库 / 试卷（'+data.qb.length+'）</h4>'+data.qb.map(function(f){
          return '<div class="row"><span class="file-ic" style="background:#00b42a">题</span><span style="flex:1">'+esc(f.name)+'</span><span class="size-fmt">'+f.count+' 题</span><span class="size-fmt">'+A.fmtDate(f.date)+'</span></div>';
        }).join('')+'</div>';
      }
    }
    h+='</div></div></div></div>';
    $('content').innerHTML=h;
    $('kw').oninput=function(e){kw=e.target.value;page=1;};
    $('kw').onkeydown=function(e){if(e.key==='Enter')doSearch();};
    $('btnSearch').onclick=doSearch;
    $('btnClear').onclick=function(){kw='';page=1;selectedUser=null;render();};
  }
  function doSearch(){page=1;selectedUser=null;render();if($('kw'))$('kw').focus();}
  window.pickCat=function(c){cat=c;kw='';page=1;selectedUser=null;tab='kb';render();};
  window.pickUser=function(id){selectedUser=A.getUsers().filter(function(u){return u.id===id;})[0];tab='kb';render();};
  window.go=function(p){page=p;render();};
  window.setTab=function(t){tab=t;render();};
  render();
})();