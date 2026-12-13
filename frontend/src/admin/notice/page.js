(function(){
  var A=window.ADM,$=A.$,esc=A.esc;
  if(!A.requireLogin())return;
  A.mountShell('notice.html','通知公告');
  var kw='',typeFilter='';
  var typeColor={'1':'blue','2':'purple','3':'green'};
  function fmtPub(ts){if(!ts)return '—';var d=new Date(ts);if(isNaN(d.getTime()))return '—';
    var p=function(n){return n<10?'0'+n:''+n;};
    return d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate())+' '+p(d.getHours())+':'+p(d.getMinutes());}
  function render(){
    var all=A.getNotices();
    var list=all.filter(function(n){
      if(kw&&n.title.indexOf(kw)<0)return false;
      if(typeFilter&&n.type!==typeFilter)return false;
      return true;
    });
    var h='<div class="card"><div class="toolbar"><div class="toolbar-left">'+
      '<input class="input search-input" id="kw" placeholder="搜索标题" value="'+esc(kw)+'">'+
      '<select class="input" id="typeFilter" style="width:150px"><option value="">请选择分类</option>'+Object.keys(A.ENUM.noticeType).map(function(k){return '<option value="'+k+'"'+(typeFilter===k?' selected':'')+'>'+A.ENUM.noticeType[k]+'</option>';}).join('')+'</select>'+
      '<button class="btn" id="btnReset">重置</button></div>'+
      '<div class="toolbar-right"><button class="btn btn-primary" id="btnAdd">＋ 新增</button></div></div>';
    h+='<div class="table-wrap"><div class="table-tools"><button class="icon-btn" title="刷新" onclick="render()">↻</button></div>';
    h+='<table><thead><tr><th style="width:60px">序号</th><th>公告标题</th><th>发布人</th><th>通知范围</th><th>通知方式</th><th>分类</th><th>状态</th><th>是否定时</th><th style="width:170px">发布时间</th><th>操作</th></tr></thead><tbody>';
    if(!list.length)h+='<tr><td colspan="10"><div class="empty">暂无数据</div></td></tr>';
    list.forEach(function(n,i){
      var methods=(n.noticeMethods||'').split(',').map(function(m){return '<span class="tag gray" style="margin:1px 2px">'+(A.ENUM.noticeMethod[m]||m)+'</span>';}).join('')||'无';
      h+='<tr><td>'+(i+1)+'</td><td class="name" style="max-width:240px">'+esc(n.title)+'</td><td>'+esc(n.createUserString)+'</td>'+
        '<td><span class="tag blue">'+(A.ENUM.noticeScope[n.noticeScope]||'—')+'</span></td><td>'+methods+'</td>'+
        '<td><span class="tag '+(typeColor[n.type]||'gray')+'">'+(A.ENUM.noticeType[n.type]||'—')+'</span></td>'+
        '<td>'+A.enumTag(A.ENUM.noticeStatus,n.status)+'</td>'+
        '<td><span class="tag '+(n.isTiming?'blue':'red')+'">'+(n.isTiming?'是':'否')+'</span></td>'+
        '<td>'+fmtPub(n.publishTime)+'</td>'+
        '<td><div class="op"><a onclick="detail(\''+n.id+'\')">详情</a><span class="sep">|</span><a onclick="view(\''+n.id+'\')">查看</a><span class="sep">|</span><a onclick="more(\''+n.id+'\')">更多 ▾</a></div></td></tr>';
    });
    h+='</tbody></table></div></div>';
    $('content').innerHTML=h;
    $('kw').oninput=function(e){kw=e.target.value;render();$('kw').focus();};
    $('typeFilter').onchange=function(e){typeFilter=e.target.value;render();};
    $('btnReset').onclick=function(){kw='';typeFilter='';render();};
    $('btnAdd').onclick=function(){formNotice(null);};
  }
  function find(id){return A.getNotices().filter(function(n){return n.id===id;})[0];}
  function detail(id){
    var n=find(id);
    var items=[['ID',n.id],['标题',n.title],['分类',A.ENUM.noticeType[n.type]],['通知范围',A.ENUM.noticeScope[n.noticeScope]],
      ['通知方式',(n.noticeMethods||'').split(',').map(function(m){return A.ENUM.noticeMethod[m]||m;}).join(', ')],['是否定时',n.isTiming?'是':'否'],
      ['发布时间',fmtPub(n.publishTime)],['状态',A.ENUM.noticeStatus[n.status].t],['创建人',n.createUserString]];
    A.drawer('公告详情','<div class="desc-list">'+items.map(function(x){return '<div class="desc-item"><div class="l">'+x[0]+'</div><div class="v">'+x[1]+'</div></div>';}).join('')+'</div>',null);
  }
  function view(id){
    var n=find(id);
    A.modal(n.title,'<div style="font-size:12px;color:var(--muted);margin-bottom:16px">发布人：'+esc(n.createUserString)+'　发布时间：'+fmtPub(n.publishTime)+'</div>'+
      '<div style="text-align:center;font-size:20px;font-weight:600;padding:10px 0 20px">'+esc(n.title)+'</div>'+
      '<div style="font-size:13px;line-height:2;color:var(--ink2);white-space:pre-wrap">'+esc(n.content||'这是一篇公告的正文内容（演示）。')+'</div>',null,{width:700,okText:'关闭'});
  }
  function more(id){
    var n=find(id);
    var mm=A.modal('更多操作','<div style="font-size:13px;line-height:2.4"><div class="link" id="e">修改</div><div class="link" style="color:var(--danger)" id="d">删除</div></div>',null,{okText:'关闭'});
    mm.el.querySelector('[data-cancel]').onclick=mm.close;
    mm.el.querySelector('#e').onclick=function(){mm.close();formNotice(id);};
    mm.el.querySelector('#d').onclick=function(){mm.close();A.confirmBox('是否确定删除公告「'+esc(n.title)+'」？',function(){A.saveNotices(A.getNotices().filter(function(x){return x.id!==id;}));A.log('通知公告','删除','删除公告');A.toast('删除成功');render();},'删除');};
  }
  function toLocalInput(ts){
    if(!ts)return '';var d=new Date(ts);if(isNaN(d.getTime()))return '';
    var p=function(n){return n<10?'0'+n:''+n;};
    return d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate())+'T'+p(d.getHours())+':'+p(d.getMinutes());
  }
  function formNotice(id){
    var n=id?find(id):null,isEdit=!!n;
    var scope=n?n.noticeScope:'1';
    var typeOpts=Object.keys(A.ENUM.noticeType).map(function(k){return '<option value="'+k+'"'+((n&&n.type===k)?' selected':'')+'>'+A.ENUM.noticeType[k]+'</option>';}).join('');
    var scopeOpts=Object.keys(A.ENUM.noticeScope).map(function(k){return '<label class="check-line"><input type="radio" name="scope" value="'+k+'"'+(scope===k?' checked':'')+'>'+A.ENUM.noticeScope[k]+'</label>';}).join('');
    var body='<div class="form-grid"><div class="form-row"><label>标题 <span class="req">*</span></label><div class="ctl"><input class="input" id="f_title" value="'+esc(n?n.title:'')+'" placeholder="请输入标题"></div></div>'+
      '<div class="form-row"><label>分类 <span class="req">*</span></label><div class="ctl"><select class="input" id="f_type">'+typeOpts+'</select></div></div></div>'+
      '<div class="form-row"><label>通知范围 <span class="req">*</span></label><div class="ctl" id="f_scope">'+scopeOpts+'</div></div>'+
      '<div class="form-row"><label>通知方式</label><div class="ctl"><label class="check-line"><input type="checkbox" class="method" value="1"'+((!n||(n.noticeMethods||'').indexOf('1')>=0)?' checked':'')+'>系统消息</label><label class="check-line"><input type="checkbox" class="method" value="2"'+((n&&(n.noticeMethods||'').indexOf('2')>=0)?' checked':'')+'>登录弹窗</label></div></div>'+
      '<div class="form-grid"><div class="form-row"><label>定时发布</label><div class="ctl"><div class="switch '+((n&&n.isTiming)?'on':'')+'" id="f_timing"></div></div></div>'+
      '<div class="form-row" id="pubTimeRow" style="display:'+((n&&n.isTiming)?'':'none')+'"><label>发布时间 <span class="req">*</span></label><div class="ctl"><input class="input" type="datetime-local" id="f_pubTime" value="'+toLocalInput(n&&n.publishTime?n.publishTime:Date.now())+'"></div></div></div>'+
      '<div class="form-row"><label>发布状态</label><div class="ctl"><select class="input" id="f_status">'+
        '<option value="1"'+((n&&n.status==='1')?' selected':'')+'>草稿</option>'+
        '<option value="2"'+((n&&n.status==='2')?' selected':'')+'>待发布</option>'+
        '<option value="3"'+((!n||n.status==='3')?' selected':'')+'>已发布（教师/学生端首页可见）</option></select></div></div>'+
      '<div class="form-row"><label>内容</label><div class="ctl"><textarea class="input" id="f_content" style="min-height:100px" placeholder="请输入内容">'+esc(n&&n.content||'')+'</textarea></div></div>';

    var mm=A.drawer(isEdit?'修改公告':'新增公告',body,function(m){
      var title=m.querySelector('#f_title').value.trim();if(!title){A.toast('请输入标题','err');return false;}
      var sc=m.querySelector('input[name=scope]:checked').value;
      var timing=m.querySelector('#f_timing').classList.contains('on');
      var pubTs=timing?(new Date(m.querySelector('#f_pubTime').value).getTime()):Date.now();
      if(timing&&!pubTs){A.toast('请选择发布时间','err');return false;}
      var methods=[];m.querySelectorAll('.method:checked').forEach(function(c){methods.push(c.value);});
      var data={title:title,type:m.querySelector('#f_type').value,noticeScope:sc,
        noticeMethods:methods.join(','),isTiming:timing,
        status:m.querySelector('#f_status').value,content:m.querySelector('#f_content').value.trim(),
        createUserString:isEdit?n.createUserString:'系统管理员',publishTime:pubTs};
      var arr=A.getNotices();
      if(isEdit)arr=arr.map(function(x){return x.id===id?Object.assign({},x,data):x;});else{data.id=A.uid('n');arr.unshift(data);}
      A.saveNotices(arr);A.log('通知公告',isEdit?'修改':'新增','公告「'+title+'」');A.toast(isEdit?'修改成功':'新增成功');render();
    },{wide:true});
    var m=mm.el;

    m.querySelector('#f_timing').onclick=function(){
      this.classList.toggle('on');
      m.querySelector('#pubTimeRow').style.display=this.classList.contains('on')?'':'none';
    };
  }
  render();
})();