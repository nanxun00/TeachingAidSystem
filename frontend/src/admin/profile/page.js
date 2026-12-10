(function(){
  var A=window.ADM,$=A.$,esc=A.esc;
  if(!A.requireLogin())return;
  A.mountShell('profile.html','个人中心');
  var user=A.currentUser();
  var h='<div class="grid" style="grid-template-columns:340px 1fr;align-items:start">';
  // 基本信息
  h+='<div class="card"><div class="card-hd"><h2>基本信息</h2></div><div class="card-bd" style="text-align:center">'+
    '<div style="width:100px;height:100px;border-radius:50%;background:linear-gradient(135deg,#4080ff,#165dff);margin:0 auto;display:grid;place-items:center;color:#fff;font-size:36px;font-weight:600;position:relative">'+(user.nickname||'管').slice(0,1)+
    '<span style="position:absolute;bottom:0;right:0;width:28px;height:28px;border-radius:50%;background:#fff;display:grid;place-items:center;color:var(--primary);font-size:14px;box-shadow:0 1px 4px rgba(0,0,0,.15)" onclick="A.toast(\'上传头像\')">📷</span></div>'+
    '<div style="font-size:17px;font-weight:600;margin-top:14px">'+esc(user.nickname)+' <span class="link" onclick="editBasic()">✎</span></div>'+
    '<div style="color:var(--muted);font-size:12px;margin-top:4px">🆔 ID: '+user.id+'</div></div>'+
    '<div class="card-bd" style="border-top:1px solid var(--line2)"><div class="desc-list" style="grid-template-columns:1fr">'+
    [['用户名',user.username],['邮箱','admin@continew.top'],['部门','总公司'],['角色',user.role]].map(function(x){return '<div class="desc-item"><div class="l">'+x[0]+'</div><div class="v">'+x[1]+'</div></div>';}).join('')+'</div>'+
    '<div style="text-align:center;color:var(--muted);font-size:12px;padding-top:14px;border-top:1px solid var(--line2);margin-top:8px">注册于 '+A.fmtDate(user.ts||Date.now())+'</div></div></div>';
  // 右栏
  h+='<div class="gap-sm">';
  h+='<div class="card"><div class="card-hd"><h2>安全设置</h2></div><div class="card-bd">';
  [['安全邮箱','admin@continew.top可用于登录、身份验证、密码找回、通知接收','已绑定','修改'],
   ['登录密码','为了您的账号安全，建议定期修改密码','已设置','修改']].forEach(function(s){
    h+='<div class="list-row" style="display:flex;align-items:center;gap:13px;padding:13px 0;border-bottom:1px solid var(--line2)"><div style="flex:1"><b style="font-size:13px">'+s[0]+'</b><div style="font-size:11px;color:var(--muted)">'+s[1]+'</div></div>'+
      '<span class="tag green">'+s[2]+'</span><a class="link" onclick="A.toast(\''+s[0]+'\')">'+s[3]+'</a></div>';});
  h+='</div></div></div></div>';
  $('content').innerHTML=h;
  window.editBasic=function(){A.modal('修改基本信息','<div class="form-row"><label>昵称</label><div class="ctl"><input class="input" id="en" value="'+esc(user.nickname)+'" placeholder="请输入昵称"></div></div><div class="form-row"><label>性别</label><div class="ctl"><label class="check-line"><input type="radio" name="g" checked>男</label><label class="check-line"><input type="radio" name="g">女</label><label class="check-line"><input type="radio" name="g" disabled>未知</label></div></div>',function(){A.toast('修改成功');});};
})();