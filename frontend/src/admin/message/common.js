/* ContiNew Admin 原版翻版 —— 公共数据/工具，数据存 localStorage */
(function(global){
  var K={
    auth:'ca_auth_v2',
    users:'ca_users_v2',roles:'ca_roles_v2',menus:'ca_menus_v2',depts:'ca_depts_v2',dicts:'ca_dicts_v2',
    notices:'ca_notices_v2',files:'ca_files_v2',configs:'ca_configs_v2',logs:'ca_logs_v2',
    tenants:'ca_tenants_v2',packages:'ca_packages_v2',generators:'ca_generators_v2',
    jobs:'ca_jobs_v2',jobLogs:'ca_job_logs_v2',apps:'ca_apps_v2',
    smsConfigs:'ca_sms_configs_v2',smsLogs:'ca_sms_logs_v2',clients:'ca_clients_v2',
    online:'ca_online_v2',messages:'ca_messages_v2',myNotices:'ca_my_notices_v2'
  };
  function load(k,d){try{var v=JSON.parse(localStorage.getItem(k));return v==null?d:v;}catch(e){return d;}}
  function save(k,v){try{localStorage.setItem(k,JSON.stringify(v));return true;}catch(e){return false;}}
  function uid(p){return (p||'id')+'_'+Date.now().toString(36)+Math.random().toString(36).slice(2,6);}
  function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
  function p2(n){return n<10?'0'+n:''+n;}
  function fmtDate(ts){var d=new Date(ts);return d.getFullYear()+'-'+p2(d.getMonth()+1)+'-'+p2(d.getDate());}
  function fmtTime(ts){var d=new Date(ts);return fmtDate(ts)+' '+p2(d.getHours())+':'+p2(d.getMinutes())+':'+p2(d.getSeconds());}
  function $(id){return document.getElementById(id);}
  function colorOf(s){var cs=['#165dff','#00b42a','#722ed1','#ff7d00','#f53f3f','#14c9c9'];var h=0;s=String(s||'');for(var i=0;i<s.length;i++)h=(h*31+s.charCodeAt(i))>>>0;return cs[h%cs.length];}

  /* ===== 枚举（严格对应原版常量/SQL） ===== */
  var ENUM={
    status:{'1':{t:'启用',c:'green'},'2':{t:'禁用',c:'red'}},
    gender:{'1':'男','2':'女','0':'未知'},
    category:{管理员:'blue',教师:'green',学生:'cyan',访客:'gray'},
    userCategories:['管理员','教师','学生','访客'],
    roleNames:['管理员','教师','学生','访客'],
    menuType:{'1':{t:'目录',c:'blue'},'2':{t:'菜单',c:'green'},'3':{t:'按钮',c:''}},
    noticeType:{'1':'教学通知','2':'系统公告','3':'资源更新'},
    noticeStatus:{'1':{t:'草稿',c:'gray'},'2':{t:'待发布',c:'orange'},'3':{t:'已发布',c:'green'}},
    noticeScope:{'1':'全体','2':'教师','3':'学生','4':'访客'},
    noticeMethod:{'1':'系统消息','2':'登录弹窗'},
    fileType:{'0':'全部','1':'其他','2':'图片','3':'文档','4':'视频','5':'音频'},
    smsSupplier:{alibaba:'阿里云',tencent:'腾讯云',cloopen:'容联云'},
    clientType:{PC:'PC桌面端',ANDROID:'安卓',XCX:'小程序'},
    triggerType:{'1':{t:'Cron',c:'blue'},'2':{t:'间隔',c:'green'}},
    jobStatus:{'1':'启用','0':'禁用'},
    executeStatus:{'1':{t:'成功',c:'green'},'2':{t:'执行中',c:'blue'},'3':{t:'失败',c:'red'}},
    successFailure:{'1':{t:'成功',c:'green'},'2':{t:'失败',c:'red'}},
    bool:{true:{t:'是',c:'blue'},false:{t:'否',c:'red'}}
  };
  function statusTag(v){var o=ENUM.status[String(v)]||ENUM.status['2'];return '<span class="tag '+o.c+'"><span class="dot" style="background:currentColor"></span>'+o.t+'</span>';}
  function enumTag(map,v){var o=map[String(v)]||{t:String(v==null?'—':v),c:'gray'};return '<span class="tag '+(o.c||'')+'">'+o.t+'</span>';}

  /* ===== 导航（对齐原版菜单结构） ===== */
  var NAV=[
    {grp:'工作台',items:[{href:'index.html',name:'工作台',icon:'▦'},{href:'analysis.html',name:'分析页',icon:'▤'}]},
    {grp:'教学系统管理',items:[
      {href:'user.html',name:'用户管理',icon:'◈'},
      {href:'role.html',name:'角色管理',icon:'◉'},
      {href:'file.html',name:'文件管理',icon:'▣'}]},
    {grp:'个人与消息',items:[
      {href:'profile.html',name:'个人中心',icon:'◍'},
      {href:'message.html',name:'消息中心',icon:'✉'},
      {href:'notice.html',name:'通知公告',icon:'✦'}]},
    {grp:'系统',items:[
      {href:'config.html',name:'系统配置',icon:'⚙'},
      {href:'log.html',name:'操作日志',icon:'◷'},
      {href:'api-doc.html',name:'接口文档',icon:'◈'}]}
  ];
  function findNav(href){for(var i=0;i<NAV.length;i++)for(var j=0;j<NAV[i].items.length;j++)if(NAV[i].items[j].href===href)return {item:NAV[i].items[j],grp:NAV[i].grp};return null;}
  function currentUser(){var raw=null;try{raw=localStorage.getItem(K.auth)||sessionStorage.getItem(K.auth);}catch(e){}if(!raw)return null;try{return JSON.parse(raw);}catch(e){return null;}}
  var ACCOUNT={username:'admin',password:'admin123',nickname:'管理员',id:'1'};
  function login(username,password){
    if(String(username||'').trim()!==ACCOUNT.username||String(password||'')!==ACCOUNT.password)return {ok:false,msg:'用户名或密码错误'};
    var u={id:ACCOUNT.id,username:ACCOUNT.username,nickname:ACCOUNT.nickname,role:'超级管理员',ts:Date.now()};
    try{localStorage.setItem(K.auth,JSON.stringify(u));}catch(e){}
    log('登录日志','登录','登录成功',1);
    return {ok:true};
  }
  function logout(){try{localStorage.removeItem(K.auth);sessionStorage.removeItem(K.auth);}catch(e){}location.replace('login.html');}
  function requireLogin(){if(!currentUser()){location.replace('login.html');return false;}return true;}
  function mountShell(active,title){
    var u=currentUser()||{nickname:'管理员',role:'—'};
    var info=findNav(active);
    var navHtml=NAV.map(function(g){
      return '<div class="grp">'+g.grp+'</div>'+g.items.map(function(it){
        return '<a href="'+it.href+'"'+(it.href===active?' class="active"':'')+'><span class="ni">'+it.icon+'</span>'+it.name+'</a>';
      }).join('');
    }).join('');
    var shell='<div class="layout">'+
      '<aside class="sidebar" id="sidebar"><div class="logo"><div class="txt"><b>教学辅助系统后台</b></div></div>'+
      '<nav class="nav">'+navHtml+'</nav></aside>'+
      '<div class="main-wrap"><header class="topbar">'+
      '<button class="icon-btn menu-toggle" id="menuToggle">☰</button>'+
      '<div class="crumb">'+((info?info.grp+' <span class="sep">/</span> ':'')+'<b>'+(title||(info&&info.item.name)||'')+'</b>')+'</div>'+
      '<span class="spacer"></span><button class="icon-btn" title="通知" onclick="location.href=\'message.html\'">✉</button>'+
      '<div class="user-chip" onclick="location.href=\'profile.html\'"><div class="avatar">'+(u.nickname||'管').slice(0,1)+'</div><span>'+esc(u.nickname)+'</span></div>'+
      '<button class="icon-btn" title="退出登录" onclick="ADM.logout()">⏻</button>'+
      '</header><main class="content" id="content"></main></div></div>';
    var host=$('app');if(host)host.innerHTML=shell;
    var mt=$('menuToggle');if(mt)mt.onclick=function(){var sb=$('sidebar');if(sb)sb.classList.toggle('open');};
  }
  function toast(msg,type){
    var t=document.createElement('div');t.className='toast '+(type||'ok');t.textContent=msg;document.body.appendChild(t);
    requestAnimationFrame(function(){t.classList.add('show');});
    setTimeout(function(){t.classList.remove('show');setTimeout(function(){if(t.parentNode)t.remove();},220);},2000);
  }
  function drawer(title,body,onOk,opt){
    opt=opt||{};var mask=document.createElement('div');mask.className='mask';
    var w=opt.wide?' wide':(opt.xwide?' xwide':'');
    mask.innerHTML='<div class="drawer'+w+'"><div class="hd"><h3>'+esc(title)+'</h3><span class="x">&times;</span></div>'+
      '<div class="bd">'+body+'</div><div class="ft"><button class="btn" data-cancel>取消</button>'+(onOk?'<button class="btn btn-primary" data-ok>'+esc(opt.okText||'确定')+'</button>':'')+'</div></div>';
    document.body.appendChild(mask);
    return bindDialog(mask,onOk);
  }
  function modal(title,body,onOk,opt){
    opt=opt||{};var mask=document.createElement('div');mask.className='mask center';
    mask.innerHTML='<div class="modal" style="'+(opt.width?'width:min('+opt.width+'px,100%)':'')+'"><div class="hd"><h3>'+esc(title)+'</h3><span class="x">&times;</span></div>'+
      '<div class="bd">'+body+'</div><div class="ft"><button class="btn" data-cancel>取消</button>'+(onOk?'<button class="btn btn-primary" data-ok>'+esc(opt.okText||'确定')+'</button>':'')+'</div></div>';
    document.body.appendChild(mask);
    return bindDialog(mask,onOk);
  }
  function confirmBox(msg,onOk,okText){
    var mask=document.createElement('div');mask.className='mask center';
    mask.innerHTML='<div class="modal" style="width:min(420px,100%)"><div class="hd"><h3>提示</h3><span class="x">&times;</span></div>'+
      '<div class="bd" style="font-size:13px;line-height:1.9">'+msg+'</div>'+
      '<div class="ft"><button class="btn" data-cancel>取消</button><button class="btn btn-danger" data-ok>'+esc(okText||'确定')+'</button></div></div>';
    document.body.appendChild(mask);
    return bindDialog(mask,onOk);
  }
  function bindDialog(mask,onOk){
    function close(){if(mask.parentNode)mask.remove();}
    var x=mask.querySelector('.x');if(x)x.onclick=close;
    var c=mask.querySelector('[data-cancel]');if(c)c.onclick=close;
    mask.onclick=function(e){if(e.target===mask)close();};
    var ok=mask.querySelector('[data-ok]');if(ok)ok.onclick=function(){if(!onOk||onOk(mask)!==false)close();};
    return {el:mask,close:close};
  }
  function log(module,type,detail,status){
    var arr=load(K.logs,[]),u=currentUser()||{nickname:'未知'};
    arr.unshift({id:uid('log'),user:u.nickname,module:module,type:type,detail:detail,ip:'192.168.1.'+Math.floor(Math.random()*200+1),
      method:({登录:'POST',新增:'POST',修改:'PUT',删除:'DELETE',查询:'GET',导出:'GET',重置密码:'PUT'})[type]||'GET',status:status||1,ts:Date.now()});
    if(arr.length>300)arr=arr.slice(0,300);
    save(K.logs,arr);
  }

  /* ===== 数据访问 ===== */
  var GETTERS={};
  ['users','roles','menus','depts','dicts','notices','files','configs','logs','tenants','packages','generators','jobs','jobLogs','apps','smsConfigs','smsLogs','clients','online','messages','myNotices'].forEach(function(n){
    GETTERS['get'+cap(n)]=function(){return load(K[n],[]);};
    GETTERS['save'+cap(n)]=function(v){return save(K[n],v);};
  });
  function cap(s){return s.charAt(0).toUpperCase()+s.slice(1);}
  GETTERS.getConfig=function(){return load(K.configs,null);};
  GETTERS.saveConfig=function(v){return save(K.configs,v);};

  /* ===== 种子数据（字段严格对应原版） ===== */
  function seed(){
    if(!get('users').length)saveData('users',[
      {id:'1',username:'admin',nickname:'系统管理员',gender:'1',status:'1',category:'管理员',roles:['管理员'],phone:'13800000000',email:'admin@edu.cn',description:'系统内置超级管理员',sys:true,createTime:Date.now()-180*86400000},
      {id:uid('u'),username:'zhanglaoshi',nickname:'张老师',gender:'1',status:'1',category:'教师',roles:['教师'],phone:'13800138000',email:'zhang@edu.cn',description:'计算机学院教师',sys:false,createTime:Date.now()-90*86400000},
      {id:uid('u'),username:'lilaoshi',nickname:'李老师',gender:'2',status:'1',category:'教师',roles:['教师'],phone:'13800138001',email:'li@edu.cn',description:'软件学院教师',sys:false,createTime:Date.now()-60*86400000},
      {id:uid('u'),username:'stu001',nickname:'王小明',gender:'1',status:'1',category:'学生',roles:['学生'],phone:'13900139000',email:'wang@stu.edu.cn',description:'2023级计算机1班',sys:false,createTime:Date.now()-30*86400000},
      {id:uid('u'),username:'stu002',nickname:'陈静',gender:'0',status:'1',category:'学生',roles:['学生'],phone:'13900139001',email:'chen@stu.edu.cn',description:'2023级计算机2班',sys:false,createTime:Date.now()-15*86400000},
      {id:uid('u'),username:'guest01',nickname:'访客用户',gender:'0',status:'2',category:'访客',roles:['访客'],phone:'13700137000',email:'guest@edu.cn',description:'外部访客账号',sys:false,createTime:Date.now()-10*86400000}
    ]);
    if(!get('roles').length)saveData('roles',[
      {id:'1',name:'管理员',code:'super_admin',sort:1,status:'1',dataScope:'1',description:'拥有教学系统全部权限，不可删除',sys:true,perms:['*']},
      {id:uid('r'),name:'教师',code:'sys_admin',sort:2,status:'1',dataScope:'2',description:'管理本班学生、知识库、题库与学情分析',sys:false,perms:['teacher:workbench:view','teacher:classes:list','teacher:classes:create','teacher:classes:update','teacher:kb:list','teacher:kb:upload','teacher:qb:list','teacher:qb:parse','teacher:paper:generate','teacher:analysis:run','teacher:analysis:pdf']},
      {id:uid('r'),name:'学生',code:'common',sort:3,status:'1',dataScope:'5',description:'在线学习、测试与查看个人报告',sys:false,perms:['student:kb:view','student:graph:view','student:qb:list','student:paper:generate','student:exam:take','student:exam:submit','student:exam:result','student:report:view','student:report:pdf']},
      {id:uid('r'),name:'访客',code:'guest',sort:4,status:'1',dataScope:'5',description:'只读公开内容',sys:false,perms:['student:kb:view']}
    ]);
    if(!get('depts').length)saveData('depts',[
      {id:'1',name:'顶析数字',parentId:'0',sort:1,status:'1',sys:true,description:'顶级部门',createTime:Date.now()-200*86400000},
      {id:'2',name:'总公司',parentId:'1',sort:1,status:'1',sys:true,description:'总公司',createTime:Date.now()-190*86400000},
      {id:'3',name:'研发部门',parentId:'2',sort:1,status:'1',sys:false,description:'产品研发',createTime:Date.now()-180*86400000},
      {id:'4',name:'市场部门',parentId:'2',sort:2,status:'1',sys:false,description:'市场推广',createTime:Date.now()-170*86400000},
      {id:'5',name:'测试部门',parentId:'2',sort:3,status:'1',sys:false,description:'质量保障',createTime:Date.now()-160*86400000},
      {id:'6',name:'深圳分公司',parentId:'1',sort:2,status:'2',sys:false,description:'华南区域',createTime:Date.now()-150*86400000}
    ]);
    if(!get('menus').length)saveData('menus',[
      {id:'1',title:'工作台',type:'2',icon:'desktop',path:'/dashboard/workplace',component:'Dashboard',permission:'',status:'1',hidden:false,cache:false,external:false,sort:1,createTime:Date.now()-200*86400000},
      {id:'2',title:'系统管理',type:'1',icon:'settings',path:'/system',component:'',permission:'',status:'1',hidden:false,cache:false,external:false,sort:2},
      {id:'3',title:'用户管理',type:'2',icon:'user',path:'/system/user',component:'SystemUser',permission:'system:user:list',status:'1',hidden:false,cache:true,external:false,sort:1,parentId:'2'},
      {id:'4',title:'角色管理',type:'2',icon:'user-group',path:'/system/role',component:'SystemRole',permission:'system:role:list',status:'1',hidden:false,cache:true,external:false,sort:2,parentId:'2'},
      {id:'5',title:'菜单管理',type:'2',icon:'menu',path:'/system/menu',component:'SystemMenu',permission:'system:menu:list',status:'1',hidden:false,cache:true,external:false,sort:3,parentId:'2'},
      {id:'6',title:'部门管理',type:'2',icon:'apps',path:'/system/dept',component:'SystemDept',permission:'system:dept:list',status:'1',hidden:false,cache:true,external:false,sort:4,parentId:'2'},
      {id:'7',title:'新增用户',type:'3',icon:'',path:'',component:'',permission:'system:user:create',status:'1',hidden:true,cache:false,external:false,sort:1,parentId:'3'},
      {id:'8',title:'修改用户',type:'3',icon:'',path:'',component:'',permission:'system:user:update',status:'1',hidden:true,cache:false,external:false,sort:2,parentId:'3'}
    ]);
    if(!get('dicts').length)saveData('dicts',[
      {id:uid('dt'),name:'用户性别',code:'sys_user_sex',description:'用户性别列表',status:'1',sys:true,items:[{label:'男',value:'1',color:'blue',status:'1'},{label:'女',value:'2',color:'purple',status:'1'},{label:'未知',value:'0',color:'gray',status:'1'}]},
      {id:uid('dt'),name:'是否正常',code:'sys_normal_disable',description:'通用状态列表',status:'1',sys:true,items:[{label:'启用',value:'1',color:'green',status:'1'},{label:'禁用',value:'2',color:'red',status:'1'}]},
      {id:uid('dt'),name:'通知类型',code:'notice_type',description:'通知类型列表',status:'1',sys:true,items:[{label:'产品新闻',value:'1',color:'blue',status:'1'},{label:'企业动态',value:'2',color:'green',status:'1'}]},
      {id:uid('dt'),name:'任务状态',code:'job_status_enum',description:'任务状态',status:'1',sys:false,items:[{label:'启用',value:'1',color:'green',status:'1'},{label:'禁用',value:'0',color:'red',status:'1'}]}
    ]);
    if(!get('notices').length)saveData('notices',[
      {id:uid('n'),title:'关于系统升级维护的通知',type:'2',createUserString:'系统管理员',noticeScope:'1',noticeMethods:'1,2',status:'3',isTiming:false,publishTime:Date.now()-2*86400000,content:'教学辅助系统将于本周日凌晨进行升级维护，期间暂停访问，请提前保存资料。'},
      {id:uid('n'),title:'数据结构教学大纲更新说明',type:'3',createUserString:'张老师',noticeScope:'2',noticeMethods:'1',status:'3',isTiming:false,publishTime:Date.now()-7*86400000,content:'《数据结构》教学大纲已更新，请教师端及时查看资源更新。'},
      {id:uid('n'),title:'国庆节放假安排与学习任务',type:'1',createUserString:'管理员',noticeScope:'1',noticeMethods:'2',status:'2',isTiming:true,publishTime:Date.now()+5*86400000,content:'国庆期间安排如下，请学生按计划完成线上测试。'}
    ]);
    if(!get('files').length)saveData('files',[
      {id:uid('f'),name:'documents',type:0,isDir:true,size:null,storageName:'',updateTime:Date.now()-6*86400000},
      {id:uid('f'),name:'系统架构设计.pdf',type:3,isDir:false,size:2.4*1048576,storageName:'2024/01/architecture.pdf',updateTime:Date.now()-3*86400000},
      {id:uid('f'),name:'产品宣传图.png',type:2,isDir:false,size:860*1024,storageName:'2024/01/banner.png',updateTime:Date.now()-5*86400000},
      {id:uid('f'),name:'年度汇报.mp4',type:4,isDir:false,size:248*1048576,storageName:'2024/01/report.mp4',updateTime:Date.now()-10*86400000},
      {id:uid('f'),name:'需求文档.docx',type:3,isDir:false,size:1.1*1048576,storageName:'2024/01/requirement.docx',updateTime:Date.now()-12*86400000},
      {id:uid('f'),name:'主题曲.mp3',type:5,isDir:false,size:8*1048576,storageName:'2024/01/theme.mp3',updateTime:Date.now()-20*86400000}
    ]);
    if(!load(K.configs,null))saveData('configs',{
      title:'ContiNew Admin',description:'致力打造高质量的后台管理系统框架，开箱即用，持续迭代。',copyright:'© 2026 顶析数字 版权所有',icp:'京ICP备2026000001号',favicon:'',
      passwordErrorLockThreshold:5,accountLockDuration:30,passwordExpirationDays:90,passwordExpirationReminderDays:7,passwordRepetitionTimes:3,passwordMinLength:8,passwordAllowUsername:false,passwordRequireSpecialChar:false,
      captchaEnabled:true,
      mailProtocol:'smtp',mailHost:'smtp.qq.com',mailPort:465,mailUsername:'admin@continew.top',mailPassword:'******',mailSslEnabled:true,mailSslPort:465
    });
    if(!get('logs').length)saveData('logs',seedLogs());
    if(!get('tenants').length)saveData('tenants',[
      {id:uid('t'),code:'T000001',name:'顶析科技',packageName:'企业版',domain:'demo.continew.top',expireTime:null,adminUser:'admin',status:'1',description:'默认租户',sys:true,createTime:Date.now()-100*86400000},
      {id:uid('t'),code:'T000002',name:'示例教育',packageName:'基础版',domain:'edu.continew.top',expireTime:Date.now()+180*86400000,adminUser:'edu_admin',status:'1',description:'教育行业客户',sys:false,createTime:Date.now()-60*86400000},
      {id:uid('t'),code:'T000003',name:'测试租户',packageName:'免费版',domain:'',expireTime:Date.now()-10*86400000,adminUser:'test',status:'2',description:'已过期',sys:false,createTime:Date.now()-30*86400000}
    ]);
    if(!get('packages').length)saveData('packages',[
      {id:uid('p'),name:'免费版',sort:1,status:'1',description:'基础功能',sys:true,createTime:Date.now()-100*86400000},
      {id:uid('p'),name:'基础版',sort:2,status:'1',description:'标准功能',sys:false,createTime:Date.now()-90*86400000},
      {id:uid('p'),name:'企业版',sort:3,status:'1',description:'全部功能',sys:false,createTime:Date.now()-80*86400000}
    ]);
    if(!get('generators').length)saveData('generators',[
      {id:uid('g'),tableName:'sys_user',comment:'系统用户表',classNamePrefix:'SysUser',author:'charles7c',moduleName:'continew-system',packageName:'top.continew.admin.system',configTime:Date.now()-20*86400000},
      {id:uid('g'),tableName:'sys_role',comment:'系统角色表',classNamePrefix:'SysRole',author:'charles7c',moduleName:'continew-system',packageName:'top.continew.admin.system',configTime:Date.now()-18*86400000},
      {id:uid('g'),tableName:'edu_question',comment:'题目表',classNamePrefix:'EduQuestion',author:'admin',moduleName:'continew-edu',packageName:'top.continew.admin.edu',configTime:null}
    ]);
    if(!get('jobs').length)saveData('jobs',[
      {id:uid('j'),name:'数据备份任务',group:'DEFAULT',triggerType:'1',cron:'0 0 2 * * ?',interval:null,taskType:'1',executor:'backupHandler',status:'1',description:'每天凌晨备份数据库',createTime:Date.now()-40*86400000},
      {id:uid('j'),name:'清理过期日志',group:'DEFAULT',triggerType:'2',cron:null,interval:3600,taskType:'1',executor:'clearLogHandler',status:'1',description:'每小时清理一次',createTime:Date.now()-30*86400000},
      {id:uid('j'),name:'发送统计邮件',group:'SYSTEM',triggerType:'1',cron:'0 0 9 ? * MON',interval:null,taskType:'1',executor:'mailHandler',status:'0',description:'每周一发送统计',createTime:Date.now()-20*86400000}
    ]);
    if(!get('jobLogs').length)saveData('jobLogs',[
      {id:uid('jl'),group:'DEFAULT',name:'数据备份任务',scheduleTime:Date.now()-2*3600000,status:'1',reason:'成功',executeTime:Date.now()-2*3600000+1200},
      {id:uid('jl'),group:'DEFAULT',name:'清理过期日志',scheduleTime:Date.now()-3600000,status:'1',reason:'成功',executeTime:Date.now()-3600000+380},
      {id:uid('jl'),group:'SYSTEM',name:'发送统计邮件',scheduleTime:Date.now()-7200000,status:'3',reason:'连接超时',executeTime:Date.now()-7200000+5000}
    ]);
    if(!get('apps').length)saveData('apps',[
      {id:uid('a'),name:'移动端应用',accessKey:'ak_8f3c2e1a9b',secretKey:'sk_7d2b1e4c8f',expireTime:null,status:'1',description:'App 客户端',sys:false,createTime:Date.now()-50*86400000},
      {id:uid('a'),name:'第三方集成',accessKey:'ak_2a9e5c7d1f',secretKey:'sk_9b4f6e2a3c',expireTime:Date.now()+100*86400000,status:'1',description:'对外开放接口',sys:false,createTime:Date.now()-30*86400000}
    ]);
    if(!get('smsConfigs').length)saveData('smsConfigs',[
      {id:uid('sc'),name:'阿里云短信',supplier:'alibaba',isDefault:true,accessKey:'LTAI5tXXXX',secretKey:'******',signName:'ContiNew',templateId:'SMS_123456',status:'1',weight:10,retryInterval:5,retryCount:3,sendLimit:100}
    ]);
    if(!get('smsLogs').length)saveData('smsLogs',[
      {id:uid('sl'),phone:'138****8000',configName:'阿里云短信',status:'1',response:'{"code":"OK"}',user:'张三',ts:Date.now()-3600000},
      {id:uid('sl'),phone:'139****1234',configName:'阿里云短信',status:'2',response:'{"code":"InvalidPhone"}',user:'李四',ts:Date.now()-7200000}
    ]);
    if(!get('clients').length)saveData('clients',[
      {id:uid('cl'),clientId:'web',clientType:'PC',authTypes:['ACCOUNT','EMAIL'],tokenActiveFrequency:-1,tokenTtl:7200,refreshTokenTtl:604800,refreshIdle:0,refreshMode:'COOKIE',status:'1',multiLogin:true,loginCount:-1,createTime:Date.now()-100*86400000},
      {id:uid('cl'),clientId:'app',clientType:'ANDROID',authTypes:['ACCOUNT','PHONE'],tokenActiveFrequency:-1,tokenTtl:7200,refreshTokenTtl:604800,refreshIdle:0,refreshMode:'BODY',status:'1',multiLogin:true,loginCount:2,createTime:Date.now()-90*86400000}
    ]);
    if(!get('online').length)saveData('online',[
      {id:uid('on'),nickname:'admin(username: admin)',ip:'127.0.0.1',address:'内网IP',browser:'Chrome 120',os:'Windows 11',loginTime:Date.now()-30*60000,activeTime:'刚刚',status:true},
      {id:uid('on'),nickname:'张三(username: zhangsan)',ip:'192.168.1.23',address:'广东省深圳市',browser:'Edge 120',os:'Windows 10',loginTime:Date.now()-120*60000,activeTime:'约 3 分钟前',status:true},
      {id:uid('on'),nickname:'李四(username: lisi)',ip:'192.168.1.41',address:'广东省广州市',browser:'Chrome 121',os:'macOS 14',loginTime:Date.now()-360*60000,activeTime:'约 25 分钟前',status:false}
    ]);
    if(!get('messages').length)saveData('messages',[
      {id:uid('m'),title:'系统升级通知',type:'系统消息',status:'0',content:'系统将于本周六进行升级维护，请提前保存数据。',ts:Date.now()-3600000},
      {id:uid('m'),title:'您有新的待办任务',type:'业务消息',status:'0',content:'您有 3 条待办任务需要处理，请及时查看。',ts:Date.now()-86400000},
      {id:uid('m'),title:'密码即将过期提醒',type:'安全消息',status:'1',content:'您的登录密码将在 7 天后过期，请及时修改。',ts:Date.now()-3*86400000}
    ]);
    if(!get('myNotices').length)saveData('myNotices',[
      {id:uid('mn'),title:'关于系统升级维护的通知',category:'产品新闻',status:'0',user:'系统管理员',ts:Date.now()-2*86400000},
      {id:uid('mn'),title:'产品新版本发布说明',category:'产品新闻',status:'1',user:'张三',ts:Date.now()-7*86400000}
    ]);
  }
  function get(n){return load(K[n],[]);}
  function saveData(n,v){return save(K[n],v);}
  function seedLogs(){
    var arr=[],names=['系统管理员','张三','李四'],mods=['登录日志','用户管理','角色管理','部门管理','系统配置','文件管理','代码生成','任务管理'];
    for(var i=0;i<24;i++){
      var m=mods[i%mods.length];
      arr.push({id:uid('log'),user:names[i%names.length],module:m,type:i%9===0?'登录':(i%5===0?'删除':(i%3===0?'新增':'修改')),detail:(i%9===0?'登录成功':'对「'+m+'」执行操作'),ip:'192.168.1.'+(i+10),method:i%3===0?'GET':'POST',status:i%11===0?2:1,ts:Date.now()-i*3*3600000});
    }
    return arr;
  }

  /* 演示种子数据已移除：本静态版不再注入任何测试/展示数据。
     正式数据由后端接口提供（见 docs/教学辅助系统接口规格书.md）。 */
  var API={K:K,ENUM:ENUM,load:load,save:save,uid:uid,esc:esc,$:$,fmtDate:fmtDate,fmtTime:fmtTime,colorOf:colorOf,
    NAV:NAV,currentUser:currentUser,login:login,logout:logout,requireLogin:requireLogin,mountShell:mountShell,
    toast:toast,drawer:drawer,modal:modal,confirmBox:confirmBox,log:log,statusTag:statusTag,enumTag:enumTag,
    get:get,saveData:save};
  for(var key in GETTERS)API[key]=GETTERS[key];
  global.ADM=API;
})(window);
