(function(){
  var A=window.ADM,$=A.$,esc=A.esc;
  if(!A.requireLogin())return;
  A.mountShell('message.html','消息中心');
  var tab='msg';
  function render(){
    var msgs=A.getMessages(),nos=A.getMyNotices();
    var unread=msgs.filter(function(m){return m.status==='0';}).length;
    var h='<div class="card"><div class="card-bd" style="padding-bottom:0"><div class="tabs card">'+
      '<button class="'+(tab==='msg'?'active':'')+'" onclick="switchTab(\'msg\')">我的消息 '+(unread?'<span class="tag red" style="margin-left:4px">'+unread+'</span>':'')+'</button>'+
      '<button class="'+(tab==='notice'?'active':'')+'" onclick="switchTab(\'notice\')">我的公告</button></div></div></div>';
    if(tab==='msg'){
      h+='<div class="card" style="margin-top:14px"><div class="toolbar"><div class="toolbar-left"><input class="input" placeholder="搜索标题" style="width:180px">'+
        '<select class="input" style="width:140px"><option>请选择类型</option><option>系统消息</option><option>业务消息</option><option>安全消息</option></select>'+
        '<select class="input" style="width:120px"><option>请选择状态</option><option>未读</option><option>已读</option></select><button class="btn">重置</button></div>'+
        '<div class="toolbar-right"><button class="btn btn-danger">删除</button><button class="btn">标记已读</button><button class="btn">全部已读</button></div></div>';
      h+='<div class="table-wrap"><table><thead><tr><th style="width:60px">序号</th><th>标题</th><th>类型</th><th>状态</th><th style="width:170px">时间</th></tr></thead><tbody>';
      msgs.forEach(function(m,i){h+='<tr><td>'+(i+1)+'</td><td><a class="link" onclick="read(\''+m.id+'\')">'+esc(m.title)+'</a></td><td><span class="tag blue">'+esc(m.type)+'</span></td>'+
        '<td><span class="tag '+(m.status==='0'?'blue':'gray')+'">'+(m.status==='0'?'未读':'已读')+'</span></td><td>'+A.fmtTime(m.ts)+'</td></tr>';});
      h+='</tbody></table></div></div>';
    }else{
      h+='<div class="card" style="margin-top:14px"><div class="toolbar"><div class="toolbar-left"><input class="input" placeholder="搜索标题" style="width:180px"><select class="input" style="width:140px"><option>请选择类型</option><option>产品新闻</option><option>企业动态</option></select><button class="btn">重置</button></div></div>';
      h+='<div class="table-wrap"><table><thead><tr><th style="width:60px">序号</th><th>公告标题</th><th>分类</th><th>状态</th><th>发布人</th><th style="width:170px">发布时间</th></tr></thead><tbody>';
      nos.forEach(function(n,i){h+='<tr><td>'+(i+1)+'</td><td><a class="link">'+esc(n.title)+'</a></td><td><span class="tag blue">'+esc(n.category)+'</span></td>'+
        '<td><span class="tag '+(n.status==='0'?'blue':'gray')+'">'+(n.status==='0'?'未读':'已读')+'</span></td><td>'+esc(n.user)+'</td><td>'+A.fmtTime(n.ts)+'</td></tr>';});
      h+='</tbody></table></div></div>';
    }
    $('content').innerHTML=h;
  }
  window.switchTab=function(t){tab=t;render();};
  window.read=function(id){
    var m=A.getMessages().filter(function(x){return x.id===id;})[0];if(!m)return;
    if(m.status==='0'){m.status='1';A.saveMessages(A.getMessages());}
    A.modal(m.title,'<div style="font-size:13px;line-height:2;color:var(--ink2)">'+esc(m.content)+'</div><div style="margin-top:18px;font-size:12px;color:var(--muted)">发送时间：'+A.fmtTime(m.ts)+'</div>',null,{okText:'关闭'});
    render();
  };
  render();
})();