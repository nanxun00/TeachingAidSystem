(function(){
  var A=window.ADM,$=A.$,esc=A.esc;
  if(!A.requireLogin())return;
  A.mountShell('config.html','系统配置');
  var cfg=A.getConfig()||{};
  var tabs=[
    {k:'site',n:'网站配置',d:'站点名称与备案信息',ic:'◈',c:'#165dff'},
    {k:'security',n:'安全配置',d:'密码策略与账号锁定',ic:'◉',c:'#f53f3f'},
    {k:'login',n:'登录配置',d:'验证码与会话策略',ic:'▣',c:'#00b42a'},
    {k:'mail',n:'邮件配置',d:'SMTP 服务器设置',ic:'✉',c:'#722ed1'},
    {k:'sms',n:'短信配置',d:'短信厂商与签名',ic:'▤',c:'#ff7d00'},
    {k:'storage',n:'存储配置',d:'文件存储平台',ic:'▦',c:'#14c9c9'},
    {k:'client',n:'客户端配置',d:'Token 与刷新策略',ic:'⌘',c:'#86909c'}
  ];
  var tab='site',edit=false;
  function render(){
    var cur=tabs.filter(function(t){return t.k===tab;})[0];
    var h='<div class="cfg-hero"><h2>⚙ 系统配置中心</h2><p>集中管理站点信息、安全策略、登录与通知等系统参数。修改后点击保存立即生效（演示数据存本机）。</p></div>';
    h+='<div class="grid" style="grid-template-columns:300px 1fr;align-items:start">';
    h+='<div class="cfg-nav">'+tabs.map(function(t){return '<div class="cfg-tile'+(tab===t.k?' active':'')+'" onclick="pick(\''+t.k+'\')">'+
      '<div class="ic" style="background:'+t.c+'">'+t.ic+'</div><div class="tx"><b>'+t.n+'</b><span>'+t.d+'</span></div></div>';}).join('')+'</div>';
    h+='<div class="card cfg-panel"><div class="card-hd"><h2>'+cur.n+'</h2><div>'+
      (edit?'<button class="btn btn-primary btn-sm" id="btnSave">保存配置</button><button class="btn btn-sm" id="btnCancel">取消</button>':'<button class="btn btn-primary btn-sm" id="btnEdit">修改配置</button><button class="btn btn-sm" id="btnRestore">恢复默认</button>')+'</div></div>'+
      '<div class="card-bd" id="cfgBody"></div></div></div>';
    $('content').innerHTML=h;
    document.querySelectorAll('.cfg-tile').forEach(function(el,i){el.onclick=function(){tab=tabs[i].k;edit=false;render();};});
    var be=$('btnEdit');if(be)be.onclick=function(){edit=true;render();};
    var bc=$('btnCancel');if(bc)bc.onclick=function(){edit=false;cfg=A.getConfig();render();};
    var bs=$('btnSave');if(bs)bs.onclick=save;
    var br=$('btnRestore');if(br)br.onclick=function(){A.confirmBox('确认恢复配置为默认值吗？',function(){A.toast('恢复成功');});};
    renderBody();
  }
  function group(title,desc,body){return '<div class="cfg-group"><div class="gt"><span class="gi">▸</span>'+title+'<span class="gd">'+desc+'</span></div>'+body+'</div>';}
  function fld(label,key,type){
    var ro=edit?'':' disabled';var v=cfg[key];
    if(type==='switch')return '<div class="form-row"><label>'+label+'</label><div class="ctl"><div class="switch '+((v===true||v==='1'||v===1)?'on':'')+'" data-key="'+key+'" data-type="switch" style="'+(edit?'':'opacity:.6;pointer-events:none')+'"></div></div></div>';
    if(type==='select')return '<div class="form-row"><label>'+label+'</label><div class="ctl"><select class="input" data-key="'+key+'"'+ro+'>'+arguments[3].map(function(o){return '<option'+(String(v)===String(o)?' selected':'')+'>'+o+'</option>';}).join('')+'</select></div></div>';
    return '<div class="form-row"><label>'+label+'</label><div class="ctl"><input class="input" type="'+(type==='number'?'number':'text')+'" data-key="'+key+'" value="'+esc(v==null?'':v)+'"'+ro+'></div></div>';
  }
  function renderBody(){
    var el=$('cfgBody'),h='';
    if(tab==='site'){
      h=group('基础信息','展示在站点各处',fld('系统名称','title')+fld('系统描述','description')+fld('版权声明','copyright')+fld('备案号','icp'));
    }else if(tab==='security'){
      h=group('密码策略','控制密码强度与有效期','<div class="form-grid">'+fld('密码错误锁定阈值','passwordErrorLockThreshold','number')+fld('账号锁定时长（分钟）','accountLockDuration','number')+
        fld('密码有效期（天）','passwordExpirationDays','number')+fld('密码到期提醒（天）','passwordExpirationReminderDays','number')+
        fld('历史密码记住次数','passwordRepetitionTimes','number')+fld('密码最小长度','passwordMinLength','number')+'</div>'+
        fld('密码允许包含用户名','passwordAllowUsername','switch')+fld('密码要求特殊符号','passwordRequireSpecialChar','switch'));
    }else if(tab==='login'){
      h=group('登录安全','验证码与会话',fld('是否启用验证码','captchaEnabled','switch'));
    }else if(tab==='mail'){
      h=group('SMTP 服务器','用于系统邮件发送','<div class="form-grid">'+fld('邮件协议','mailProtocol','select',['smtp'])+fld('服务器地址','mailHost')+'</div>'+
        '<div class="form-grid">'+fld('服务器端口','mailPort','number')+fld('邮箱账号','mailUsername')+'</div>'+
        '<div class="form-grid">'+fld('邮箱密码','mailPassword','password')+fld('SSL 端口','mailSslPort','number')+'</div>'+fld('SSL 启用','mailSslEnabled','switch'));
    }else if(tab==='sms'){
      h=group('短信厂商','已配置的短信通道','<table><thead><tr><th>序号</th><th>名称</th><th>厂商</th><th>默认</th><th>短信签名</th><th>状态</th></tr></thead><tbody>'+
        A.getSmsConfigs().map(function(s,i){return '<tr><td>'+(i+1)+'</td><td class="name">'+esc(s.name)+'</td><td><span class="tag blue">'+(A.ENUM.smsSupplier[s.supplier]||'—')+'</span></td>'+
          '<td>'+(s.isDefault?'<span class="tag blue">是</span>':'<span class="tag red">否</span>')+'</td><td>'+esc(s.signName)+'</td><td>'+A.statusTag(s.status)+'</td></tr>';}).join('')+'</tbody></table>');
    }else if(tab==='storage'){
      h=group('存储平台','文件上传与访问','<div class="grid g2">'+
        '<div style="border:1px solid var(--line);border-radius:8px;padding:16px"><div style="font-weight:600;margin-bottom:10px">本地存储 <span class="tag blue" style="margin-left:6px">默认</span></div><div style="font-size:12px;color:var(--muted);line-height:2">存储路径：./data<br>访问路径：/file<br>启用回收站：启用</div></div>'+
        '<div style="border:1px dashed var(--line);border-radius:8px;padding:16px;text-align:center;color:var(--muted);display:grid;place-items:center">＋ 创建对象存储</div></div>');
    }else if(tab==='client'){
      h=group('客户端','Token 与刷新策略','<table><thead><tr><th>客户端 ID</th><th>类型</th><th>Token 有效期</th><th>Refresh 有效期</th><th>状态</th></tr></thead><tbody>'+
        A.getClients().map(function(c){return '<tr><td><code>'+esc(c.clientId)+'</code></td><td><span class="tag blue">'+(A.ENUM.clientType[c.clientType]||'')+'</span></td>'+
          '<td>'+c.tokenTtl+' 秒</td><td>'+c.refreshTokenTtl+' 秒</td><td>'+A.statusTag(c.status)+'</td></tr>';}).join('')+'</tbody></table>');
    }
    el.innerHTML=h;
    el.querySelectorAll('[data-type=switch]').forEach(function(sw){
      sw.onclick=function(){if(!edit)return;sw.classList.toggle('on');};
    });
  }
  function save(){
    document.querySelectorAll('#cfgBody [data-key]').forEach(function(i){
      var k=i.getAttribute('data-key');
      if(i.getAttribute('data-type')==='switch')cfg[k]=i.classList.contains('on')?1:0;
      else cfg[k]=(i.type==='number')?parseInt(i.value):i.value;
    });
    A.saveConfig(cfg);A.log('系统配置','修改','修改系统配置');A.toast('配置保存成功');edit=false;render();
  }
  render();
})();