(function(){
  var A=window.ADM,$=A.$,esc=A.esc;
  if(!A.requireLogin())return;
  A.mountShell('user.html','用户管理');
  var page=1,size=10,catFilter='',kw='',statusFilter='';
  var CATS=A.ENUM.userCategories;

  function render(){
    var all=A.getUsers();
    var list=all.filter(function(u){
      if(catFilter&&u.category!==catFilter)return false;
      if(kw&&(u.username+u.nickname+(u.description||'')).toLowerCase().indexOf(kw.toLowerCase())<0)return false;
      if(statusFilter&&u.status!==statusFilter)return false;
      return true;
    });
    var pages=Math.max(1,Math.ceil(list.length/size));if(page>pages)page=pages;
    var pageList=list.slice((page-1)*size,page*size);

    var h='<div class="grid" style="grid-template-columns:220px 1fr;align-items:start">';
    // 左侧分类
    h+='<div class="card"><div class="card-hd"><h2>用户分类</h2></div><div class="card-bd"><div class="tree">';
    h+='<div class="tree-node"><div class="row'+(!catFilter?' active':'')+'" onclick="pickCat(\'\')"><span class="caret">▾</span>全部用户 <span class="tag" style="margin-left:auto">'+all.length+'</span></div></div>';
    CATS.forEach(function(c){
      var n=all.filter(function(u){return u.category===c;}).length;
      h+='<div class="tree-node"><div class="row'+(catFilter===c?' active':'')+'" onclick="pickCat(\''+c+'\')"><span class="caret">·</span>'+c+' <span class="tag" style="margin-left:auto">'+n+'</span></div></div>';
    });
    h+='</div></div></div>';
    // 主区
    h+='<div class="card"><div class="toolbar"><div class="toolbar-left">'+
      '<input class="input search-input" id="kw" placeholder="用户名/昵称/描述" value="'+esc(kw)+'">'+
      '<select class="input" id="statusFilter" style="width:120px"><option value="">请选择状态</option><option value="1"'+(statusFilter==='1'?' selected':'')+'>启用</option><option value="2"'+(statusFilter==='2'?' selected':'')+'>禁用</option></select>'+
      '<input class="input" id="dateRange" placeholder="开始时间 ~ 结束时间" style="width:200px" readonly>'+
      '<button class="btn" id="btnReset">重置</button></div>'+
      '<div class="toolbar-right"><button class="btn btn-primary" id="btnAdd">＋ 新增</button><button class="btn" id="btnImport">导入</button><button class="btn" id="btnExport">导出</button></div></div>';
    h+='<div class="table-wrap"><div class="table-tools"><button class="icon-btn" title="刷新" onclick="render()">↻</button></div>';
    h+='<table><thead><tr><th style="width:60px">序号</th><th>昵称</th><th>用户名</th><th>用户分类</th><th>状态</th><th>性别</th><th>手机号</th><th>邮箱</th><th>描述</th><th style="width:170px">创建时间</th><th style="width:150px">操作</th></tr></thead><tbody>';
    if(!pageList.length)h+='<tr><td colspan="11"><div class="empty">暂无数据</div></td></tr>';
    pageList.forEach(function(u,i){
      var gender=A.ENUM.gender[u.gender]||'未知';
      var c=u.category||'访客';var cc=A.ENUM.category[c]||'gray';
      h+='<tr><td>'+((page-1)*size+i+1)+'</td>'+
        '<td><span class="avatar-sm" style="background:'+A.colorOf(u.nickname)+'">'+esc(u.nickname.slice(0,1))+'</span><span class="name">'+esc(u.nickname)+'</span></td>'+
        '<td>'+esc(u.username)+'</td><td><span class="tag '+cc+'">'+esc(c)+'</span></td><td>'+A.statusTag(u.status)+'</td><td>'+gender+'</td>'+
        '<td>'+esc(u.phone||'—')+'</td><td>'+esc(u.email||'—')+'</td><td>'+esc(u.description||'—')+'</td>'+
        '<td>'+A.fmtTime(u.createTime)+'</td>'+
        '<td><div class="op"><a onclick="detail(\''+u.id+'\')">详情</a><span class="sep">|</span><a onclick="editUser(\''+u.id+'\')">修改</a><span class="sep">|</span>'+
        '<a onclick="more(\''+u.id+'\')">更多 ▾</a></div></td></tr>';
    });
    h+='</tbody></table>';
    h+='<div class="pager"><span>共 '+list.length+' 条</span><button '+(page<=1?'disabled':'')+' onclick="goPage('+(page-1)+')">上一页</button><button class="active">'+page+'</button><button '+(page>=pages?'disabled':'')+' onclick="goPage('+(page+1)+')">下一页</button></div></div></div>';
    h+='</div>';
    $('content').innerHTML=h;
    $('kw').oninput=function(e){kw=e.target.value;page=1;render();$('kw').focus();};
    $('statusFilter').onchange=function(e){statusFilter=e.target.value;page=1;render();};
    $('btnReset').onclick=function(){kw='';statusFilter='';catFilter='';page=1;render();};
    $('btnAdd').onclick=function(){formUser(null);};
    $('btnImport').onclick=function(){A.modal('导入用户','<div class="alert info">请按照模板要求填写数据，填写完毕后，请先上传并进行解析。</div><div style="font-size:13px;line-height:2">1.解析数据：仅支持 xls、xlsx 格式<br>2.导入策略：用户已存在 / 邮箱已存在 / 手机已存在</div>',null,{okText:'确认导入'});};
    $('btnExport').onclick=function(){A.log('用户管理','导出','导出用户列表');A.toast('导出成功');};
  }
  window.pickCat=function(c){catFilter=c;page=1;render();};
  window.goPage=function(p){page=p;render();};
  function find(id){return A.getUsers().filter(function(u){return u.id===id;})[0];}
  function formUser(id){
    var u=id?find(id):null,isEdit=!!u;
    var body='<div class="form-grid">'+
      '<div class="form-row"><label>昵称 <span class="req">*</span></label><div class="ctl"><input class="input" id="f_nickname" value="'+esc(u?u.nickname:'')+'" placeholder="请输入昵称"></div></div>'+
      '<div class="form-row"><label>用户名 <span class="req">*</span></label><div class="ctl"><input class="input" id="f_username" value="'+esc(u?u.username:'')+'" placeholder="请输入用户名"'+(!isEdit?'':' disabled')+'></div></div></div>'+
      '<div class="form-grid">'+
      '<div class="form-row"><label>密码 <span class="req">*</span></label><div class="ctl"><input class="input" type="password" id="f_password" placeholder="请输入密码"'+(!isEdit?'':' disabled')+'></div></div>'+
      '<div class="form-row"><label>手机号码</label><div class="ctl"><input class="input" id="f_phone" value="'+esc(u?u.phone:'')+'" placeholder="请输入手机号码" maxlength="11"></div></div></div>'+
      '<div class="form-grid">'+
      '<div class="form-row"><label>邮箱</label><div class="ctl"><input class="input" id="f_email" value="'+esc(u?u.email:'')+'" placeholder="请输入邮箱"></div></div>'+
      '<div class="form-row"><label>用户分类 <span class="req">*</span></label><div class="ctl"><select class="input" id="f_cat">'+CATS.map(function(c){return '<option'+((u&&u.category===c)||(!u&&c==='学生')?' selected':'')+'>'+c+'</option>';}).join('')+'</select></div></div></div>'+
      '<div class="form-row"><label>性别</label><div class="ctl"><label class="check-line"><input type="radio" name="gender" value="1"'+((!u||u.gender==='1')?' checked':'')+'>男</label><label class="check-line"><input type="radio" name="gender" value="2"'+((u&&u.gender==='2')?' checked':'')+'>女</label><label class="check-line"><input type="radio" name="gender" value="0"'+((u&&u.gender==='0')?' checked':'')+'>未知</label></div></div>'+
      '<div class="form-row"><label>描述</label><div class="ctl"><textarea class="input" id="f_desc">'+esc(u?u.description:'')+'</textarea></div></div>'+
      '<div class="form-row"><label>状态</label><div class="ctl"><div class="switch '+((!u||u.status==='1')?'on':'')+'" id="f_status"></div></div></div>';
    A.drawer(isEdit?'修改用户':'新增用户',body,function(m){
      var nickname=m.querySelector('#f_nickname').value.trim(),username=m.querySelector('#f_username').value.trim();
      if(!nickname||!username){A.toast('请输入昵称和用户名','err');return false;}
      var cat=m.querySelector('#f_cat').value;
      var data={nickname:nickname,username:username,phone:m.querySelector('#f_phone').value.trim(),email:m.querySelector('#f_email').value.trim(),
        gender:m.querySelector('input[name=gender]:checked').value,category:cat,roles:[cat],description:m.querySelector('#f_desc').value.trim(),
        status:m.querySelector('#f_status').classList.contains('on')?'1':'2'};
      var arr=A.getUsers();
      if(isEdit){arr=arr.map(function(x){return x.id===id?Object.assign({},x,data):x;});A.log('用户管理','修改','修改用户「'+nickname+'」');A.toast('修改成功');}
      else{data.id=A.uid('u');data.createTime=Date.now();arr.unshift(data);A.log('用户管理','新增','新增用户「'+nickname+'」');A.toast('新增成功');}
      A.saveUsers(arr);render();
    });
  }
  window.editUser=function(id){formUser(id);};
  window.detail=function(id){
    var u=find(id);if(!u)return;
    var c=u.category||'访客';
    var items=[['ID',u.id],['用户名',u.username],['昵称',u.nickname],['用户分类',c],['性别',A.ENUM.gender[u.gender]],['状态',A.statusTag(u.status)],
      ['手机号',u.phone||'暂无'],['邮箱',u.email||'暂无'],['角色',(u.roles||[]).join(', ')],['描述',u.description||'—']];
    A.drawer('用户详情','<div class="desc-list">'+items.map(function(x){return '<div class="desc-item"><div class="l">'+x[0]+'</div><div class="v">'+x[1]+'</div></div>';}).join('')+'</div>',null);
  };
  window.more=function(id){
    var u=find(id);
    var html='<div style="font-size:13px;line-height:2.4"><div class="link" id="m_pwd">重置密码</div><div class="link" id="m_cat">修改分类</div><div class="link" style="color:var(--danger)" id="m_del">删除</div></div>';
    var mm=A.modal('更多操作',html,null,{okText:'关闭'});
    mm.el.querySelector('[data-cancel]').onclick=mm.close;
    mm.el.querySelector('#m_pwd').onclick=function(){mm.close();A.modal('重置密码','<div class="form-row"><label>密码</label><div class="ctl"><input class="input" type="password" id="rp" placeholder="请输入密码"></div></div>',function(){A.log('用户管理','重置密码','重置「'+u.nickname+'」密码');A.toast('重置成功');});};
    mm.el.querySelector('#m_cat').onclick=function(){mm.close();A.modal('修改分类','<div class="form-row"><label>用户分类</label><div class="ctl"><select class="input" id="selCat">'+CATS.map(function(c){return '<option'+((u.category===c)?' selected':'')+'>'+c+'</option>';}).join('')+'</select></div></div>',function(md){var c=md.querySelector('#selCat').value;A.saveUsers(A.getUsers().map(function(x){return x.id===id?Object.assign({},x,{category:c,roles:[c]}):x;}));A.toast('修改成功');render();});};
    mm.el.querySelector('#m_del').onclick=function(){mm.close();A.confirmBox('是否确定删除用户「'+esc(u.nickname)+'('+esc(u.username)+')」？',function(){A.saveUsers(A.getUsers().filter(function(x){return x.id!==id;}));A.log('用户管理','删除','删除用户「'+u.nickname+'」');A.toast('删除成功');render();},'删除');};
  };
  render();
})();