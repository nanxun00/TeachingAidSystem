(function(){
  var A=window.ADM,$=A.$,esc=A.esc;
  if(!A.requireLogin())return;
  A.mountShell('log.html','系统日志');
  var tab='1';
  function render(){
    var h='<div class="card"><div class="card-bd" style="padding-bottom:0"><div class="tabs card"><button class="'+(tab==='1'?'active':'')+'" onclick="switchTab(\'1\')">◧ 登录日志</button><button class="'+(tab==='2'?'active':'')+'" onclick="switchTab(\'2\')">⌕ 操作日志</button></div></div></div>';
    h+=tab==='1'?loginLog():opLog();
    $('content').innerHTML=h;
    bind();
  }
  function statusTag(s){return s==='1'||s===1?'<span class="tag green"><span class="dot" style="background:currentColor"></span>成功</span>':'<span class="tag red"><span class="dot" style="background:currentColor"></span>失败</span>';}
  function loginLog(){
    var rows=[];var names=['系统管理员','张三','李四'];
    for(var i=0;i<15;i++)rows.push({time:Date.now()-i*2*3600000,user:names[i%3],action:i%4===0?'退出登录':'登录系统',status:i%7===0?2:1,ip:'192.168.1.'+(i+10),loc:i%2?'广东省深圳市':'内网IP',browser:i%2?'Chrome 120':'Edge 120',os:i%2?'Windows 11':'macOS 14'});
    var h='<div class="card" style="margin-top:14px"><div class="toolbar"><div class="toolbar-left"><input class="input" placeholder="搜索登录用户" style="width:160px"><input class="input" placeholder="搜索登录 IP 或地点" style="width:190px"><input class="input" placeholder="开始时间 ~ 结束时间" style="width:220px" readonly><button class="btn">重置</button></div><div class="toolbar-right"><button class="btn" id="btnExport">导出</button></div></div><div class="table-wrap">';
    h+='<table><thead><tr><th>序号</th><th style="width:170px">登录时间</th><th>用户昵称</th><th>登录行为</th><th>状态</th><th>登录 IP</th><th>登录地点</th><th>浏览器</th><th>终端系统</th></tr></thead><tbody>';
    rows.forEach(function(r,i){h+='<tr><td>'+(i+1)+'</td><td>'+A.fmtTime(r.time)+'</td><td class="name">'+r.user+'</td><td>'+r.action+'</td><td>'+statusTag(r.status)+'</td><td>'+r.ip+'</td><td>'+r.loc+'</td><td>'+r.browser+'</td><td>'+r.os+'</td></tr>';});
    h+='</tbody></table></div></div>';return h;
  }
  function opLog(){
    var logs=A.getLogs();
    var h='<div class="card" style="margin-top:14px"><div class="toolbar"><div class="toolbar-left"><input class="input" placeholder="搜索操作人" style="width:150px"><input class="input" placeholder="搜索操作 IP 或地点" style="width:190px"><input class="input" placeholder="开始时间 ~ 结束时间" style="width:220px" readonly><button class="btn">重置</button></div><div class="toolbar-right"><button class="btn" id="btnExport">导出</button></div></div><div class="table-wrap">';
    h+='<table><thead><tr><th>序号</th><th style="width:170px">操作时间</th><th>操作人</th><th>操作内容</th><th>所属模块</th><th>状态</th><th>操作 IP</th><th>耗时</th><th>浏览器</th><th>终端系统</th></tr></thead><tbody>';
    logs.slice(0,20).forEach(function(l,i){var ms=(i*137+120);var costTag=ms>500?'red':ms>200?'orange':'green';
      h+='<tr><td>'+(i+1)+'</td><td><a class="link" onclick="logDetail(\''+l.id+'\')">'+A.fmtTime(l.ts)+'</a></td><td class="name">'+esc(l.user)+'</td>'+
        '<td>'+esc(l.detail)+'</td><td>'+esc(l.module)+'</td><td>'+statusTag(l.status)+'</td><td>'+l.ip+'</td>'+
        '<td><span class="tag '+costTag+'">'+ms+' ms</span></td><td>Chrome 120</td><td>Windows 11</td></tr>';});
    h+='</tbody></table></div></div>';return h;
  }
  function bind(){var b=$('btnExport');if(b)b.onclick=function(){A.toast('导出成功');};}
  window.switchTab=function(t){tab=t;render();};
  window.logDetail=function(id){
    var l=A.getLogs().filter(function(x){return x.id===id;})[0];if(!l)return;
    var items=[['日志 ID',l.id],['操作人',l.user],['操作时间',A.fmtTime(l.ts)],['操作内容',l.detail],['所属模块',l.module],['操作 IP',l.ip],['状态',l.status===1?'成功':'失败'],['请求 URI','/api/system/user/list']];
    A.drawer('日志详情','<div style="font-weight:600;margin-bottom:10px">基本信息</div><div class="desc-list">'+items.map(function(x){return '<div class="desc-item"><div class="l">'+x[0]+'</div><div class="v">'+esc(x[1])+'</div></div>';}).join('')+'</div>'+
      '<div style="font-weight:600;margin:18px 0 10px">响应信息</div><div class="tabs card"><button class="active">响应头</button><button>响应体</button></div><pre style="background:#f7f8fa;padding:12px;border-radius:4px;font-size:11px;overflow:auto">{\n  "code": 0,\n  "message": "success"\n}</pre>',null,{xwide:true});
  };
  render();
})();