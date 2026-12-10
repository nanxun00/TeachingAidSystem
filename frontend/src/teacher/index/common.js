/* 教师端公共数据与工具 —— 全部数据存于本机 localStorage */
(function(global){
  var KEYS={
    classes:'teacher_classes_v1',
    kb:'teacher_kb_v1',
    qb:'teacher_qb_v1',
    papers:'teacher_papers_v1',
    records:'teacher_records_v1',
    auth:'teacher_auth_v1',
    stuKb:'edu_kb_v1',
    stuQb:'edu_qb_v1',
    stuPapers:'edu_papers_v1',
    stuRecords:'edu_exam_records_v1'
  };

  function load(k,d){try{var v=JSON.parse(localStorage.getItem(k));return v==null?d:v;}catch(e){return d;}}
  function save(k,v){try{localStorage.setItem(k,JSON.stringify(v));return true;}catch(e){return false;}}
  function uid(p){return (p||'id')+'_'+Date.now().toString(36)+Math.random().toString(36).slice(2,7);}
  function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
  function fmtDate(ts){var d=new Date(ts);return d.getFullYear()+'-'+p2(d.getMonth()+1)+'-'+p2(d.getDate());}
  function p2(n){return n<10?'0'+n:''+n;}
  function fmtTime(sec){sec=Math.round(sec||0);var m=Math.floor(sec/60),s=sec%60;return (m?m+' 分 ':'')+s+' 秒';}
  function $(id){return document.getElementById(id);}

  var NAV=[
    {href:'index.html',name:'工作台'},
    {href:'classes.html',name:'班级学生'},
    {href:'knowledge.html',name:'知识库'},
    {href:'question-bank.html',name:'题库试卷'}
  ];
  function currentUser(){
    var raw=null;
    try{raw=localStorage.getItem(KEYS.auth)||sessionStorage.getItem(KEYS.auth);}catch(e){}
    if(!raw)return null;
    try{return JSON.parse(raw);}catch(e){return null;}
  }
  function requireLogin(){
    if(!currentUser()){location.replace('login.html');return false;}
    return true;
  }
  function logout(){
    try{localStorage.removeItem(KEYS.auth);sessionStorage.removeItem(KEYS.auth);}catch(e){}
    location.replace('login.html');
  }
  function mountTopbar(active){
    var el=$('topbar');
    if(!el)return;
    var u=currentUser();
    el.outerHTML='<header class="topbar"><span class="wordmark">教学辅助系统<small>教师端</small></span>'+
      '<nav class="top-nav">'+NAV.map(function(n){return '<a href="'+n.href+'"'+(n.href===active?' class="active"':'')+'>'+n.name+'</a>';}).join('')+'</nav>'+
      '<span class="spacer"></span>'+
      '<a class="space-link" href="profile.html" title="个人空间">◉ 个人空间</a>'+
      '<span class="who">'+(u&&u.name?esc(u.name):'教师')+' 老师</span>'+
      '<button class="btn btn-sm" id="btnLogout" title="退出登录">退出</button></header>';
    var lb=$('btnLogout');if(lb)lb.onclick=logout;
  }

  function toast(msg){
    var t=document.createElement('div');t.className='toast';t.textContent=msg;document.body.appendChild(t);
    requestAnimationFrame(function(){t.classList.add('show');});
    setTimeout(function(){t.classList.remove('show');setTimeout(function(){t.remove();},250);},2200);
  }
  function modal(title,body,onOk,okText){
    var mask=document.createElement('div');mask.className='modal-mask';
    mask.innerHTML='<div class="modal"><div class="hd"><h3>'+esc(title)+'</h3><span class="x">&times;</span></div>'+
      '<div class="bd">'+body+'</div><div class="ft"><button class="btn" data-cancel>取消</button><button class="btn btn-primary" data-ok>'+esc(okText||'保存')+'</button></div></div>';
    document.body.appendChild(mask);
    function close(){mask.remove();}
    mask.querySelector('.x').onclick=close;
    mask.querySelector('[data-cancel]').onclick=close;
    mask.onclick=function(e){if(e.target===mask)close();};
    mask.querySelector('[data-ok]').onclick=function(){if(!onOk||onOk(mask)!==false)close();};
    return {el:mask,close:close};
  }

  function getClasses(){return load(KEYS.classes,[]);}
  function saveClasses(v){return save(KEYS.classes,v);}
  function getClass(id){return getClasses().filter(function(c){return c.id===id;})[0];}
  function getStudents(classId){
    var cs=classId?getClasses().filter(function(c){return c.id===classId;}):getClasses();
    var out=[];cs.forEach(function(c){(c.students||[]).forEach(function(s){out.push(Object.assign({},s,{classId:c.id,className:c.name}));});});
    return out;
  }
  function getStudent(classId,studentId){
    var c=getClass(classId);if(!c)return null;
    return (c.students||[]).filter(function(s){return s.id===studentId;})[0]||null;
  }

  function getKB(){var d=load(KEYS.kb,null);if(!d)d={};['courses','chapters','cats','mats'].forEach(function(k){if(!Array.isArray(d[k]))d[k]=[];});return d;}
  function saveKB(v){return save(KEYS.kb,v);}
  function getQB(){var d=load(KEYS.qb,null);if(!d||!d.papers||!d.questions)d={papers:[],questions:[]};return d;}
  function saveQB(v){return save(KEYS.qb,v);}
  function getPapers(){return load(KEYS.papers,[]);}
  function savePapers(v){return save(KEYS.papers,v);}
  function getRecords(){return load(KEYS.records,[]);}
  function saveRecords(v){return save(KEYS.records,v);}

  function recordsOf(studentId,classId){
    return getRecords().filter(function(r){return (!studentId||r.studentId===studentId)&&(!classId||r.classId===classId);})
      .slice().sort(function(a,b){return a.ts-b.ts;});
  }

  function computeStats(rs){
    rs=(rs||[]).slice().sort(function(a,b){return a.ts-b.ts;});
    var all=[];rs.forEach(function(r){(r.items||[]).forEach(function(x){all.push(x);});});
    var obj=all.filter(function(x){return !x.subjective;});
    var avg=rs.length?Math.round(rs.reduce(function(s,r){return s+(r.accuracy||0);},0)/rs.length):0;
    var avgTime=obj.length?Math.round(obj.reduce(function(s,x){return s+(x.time||0);},0)/obj.length):0;
    var byP={};
    obj.forEach(function(x){var p=x.point||'未分类';byP[p]=byP[p]||{t:0,r:0};byP[p].t++;if(x.correct)byP[p].r++;});
    var pts=Object.keys(byP).map(function(p){return {name:p,rate:Math.round(byP[p].r/byP[p].t*100)};}).sort(function(a,b){return a.rate-b.rate;});
    var byT={};
    obj.forEach(function(x){var t=x.type;byT[t]=byT[t]||{t:0,r:0};byT[t].t++;if(x.correct)byT[t].r++;});
    var types=Object.keys(byT).map(function(k){return {k:k,rate:Math.round(byT[k].r/byT[k].t*100)};}).sort(function(a,b){return a.rate-b.rate;});
    var byPaper={},order=[];
    rs.forEach(function(r){var k=r.paperName||'未命名试卷';if(!byPaper[k]){byPaper[k]=[];order.push(k);}byPaper[k].push(r.accuracy||0);});
    var trend=order.slice(-8).map(function(k){return Math.round(byPaper[k].reduce(function(a,b){return a+b;},0)/byPaper[k].length);});
    return {testCount:rs.length,objCount:obj.length,avg:avg,avgTime:avgTime,trend:trend,pts:pts,types:types};
  }

  /* 将教师端知识库 / 题库 / 试卷发布到学生端，学生打开学生端页面即可看到 */
  function publishToStudents(){
    var kb=getKB(),qb=getQB(),papers=getPapers(),n=0;
    var sk={courses:[],chapters:[],cats:[],mats:[]};
    var coMap={},chMap={},catMap={};
    kb.courses.forEach(function(c){
      var t=sk.courses.filter(function(x){return x.name===c.name;})[0];
      if(!t){t={id:c.id,name:c.name};sk.courses.push(t);n++;}
      coMap[c.id]=t.id;
    });
    kb.chapters.forEach(function(h){
      var co=coMap[h.course];
      var t=sk.chapters.filter(function(x){return x.course===co&&x.name===h.name;})[0];
      if(!t){t={id:h.id,course:co||'',name:h.name};sk.chapters.push(t);n++;}
      chMap[h.id]=t.id;
    });
    kb.cats.forEach(function(p){
      var h=chMap[p.chapter];
      var t=sk.cats.filter(function(x){return x.chapter===h&&x.name===p.name;})[0];
      if(!t){t={id:p.id,chapter:h||'',name:p.name};sk.cats.push(t);n++;}
      catMap[p.id]=t.id;
    });
    kb.mats.forEach(function(m){
      var cat=catMap[m.cat];
      if(!cat)return;
      if(!sk.mats.some(function(x){return x.cat===cat&&x.name===m.name;})){
        sk.mats.push({id:m.id,cat:cat,type:m.type,name:m.name,size:m.size||'',date:m.date||'',
          content:m.content||'',video:m.video||'',dur:m.dur||''});n++;
      }
    });
    save(KEYS.stuKb,sk);

    var sq={papers:[],questions:[]},qidMap={},ppMap={};
    qb.papers.forEach(function(p){
      var t=sq.papers.filter(function(x){return x.name===p.name;})[0];
      if(!t){t={id:p.id,name:p.name,subject:p.subject||'',date:p.date||fmtDate(Date.now())};sq.papers.push(t);n++;}
      ppMap[p.id]=t.id;
    });
    qb.questions.forEach(function(q){
      var pp=ppMap[q.paper]||(sq.papers[0]||{}).id;
      if(!pp)return;
      var t=sq.questions.filter(function(x){return x.paper===pp&&x.stem===q.stem;})[0];
      if(!t){
        t=Object.assign({},q,{id:q.id,paper:pp});
        delete t.classId;
        sq.questions.push(t);n++;
      }
      qidMap[q.id]=t.id;
    });
    var sp=[];
    papers.forEach(function(p){
      var t=sp.filter(function(x){return x.name===p.name;})[0];
      if(!t){t={id:p.id,name:p.name,date:p.date||fmtDate(Date.now()),ids:[]};sp.push(t);n++;}
      (p.ids||[]).forEach(function(qid){
        var nq=qidMap[qid];
        if(nq&&t.ids.indexOf(nq)<0){t.ids.push(nq);n++;}
      });
    });
    save(KEYS.stuQb,sq);save(KEYS.stuPapers,sp);
    return n;
  }

  function importStudentRecords(classId,studentId){
    var src=load(KEYS.stuRecords,[]);
    var dst=getRecords(),ids={};dst.forEach(function(r){ids[r.id]=1;});
    var n=0;
    src.forEach(function(r){
      if(ids[r.id])return;
      dst.push(Object.assign({},r,{studentId:studentId||'',classId:classId||''}));ids[r.id]=1;n++;
    });
    saveRecords(dst);return n;
  }

  function rand(seed){var x=Math.sin(seed*12.9898)*43758.5453;return x-Math.floor(x);}

  /* 一键生成演示数据：2 个班级 + 学生 + 知识库/题库/试卷 + 有梯度的测试记录 */
  function seedDemo(){
    var classes=getClasses();
    if(classes.length)return false;
    var c1={id:uid('cls'),name:'2023 级计算机 1 班',desc:'数据结构课程 · 秋季学期',createdAt:Date.now(),students:[]};
    var c2={id:uid('cls'),name:'2023 级计算机 2 班',desc:'数据结构课程 · 秋季学期',createdAt:Date.now(),students:[]};
    var names=[['张建国','李秀英','王小明','赵敏','陈静'],['刘洋','孙丽','周杰','吴芳']];
    var bases=[92,84,70,78,88,76,66,86,73];
    var gi=0;
    [c1,c2].forEach(function(c,ci){
      names[ci].forEach(function(name,i){
        c.students.push({id:uid('stu'),name:name,no:(ci?'20232':'20231')+'00'+(i+1),email:'s'+(ci+1)+(i+1)+'@demo.cn',_base:bases[gi++]});
      });
    });
    classes=[c1,c2];saveClasses(classes);

    var kpLevel={'线性表':92,'栈与队列':89,'查找':85,'排序':78,'树与二叉树':68,'图':60};
    var kpNames=Object.keys(kpLevel);
    var typeBias={single:6,judge:3,blank:-3,multi:-11};
    var typeList=['single','multi','blank','judge'];
    var paperNames=['第01次测验 · 线性表与栈','第02次测验 · 树结构基础','第03次测验 · 图算法入门','第04次测验 · 查找与排序',
                    '第05次测验 · 期中综合测评','第06次测验 · 树与二叉树专项','第07次测验 · 图的遍历与应用','第08次测验 · 期末模拟卷'];

    var kb={courses:[],chapters:[],cats:[],mats:[]};
    var kpChapter={'线性表':'第2章 线性表','栈与队列':'第3章 栈与队列','树与二叉树':'第4章 树与二叉树','图':'第5章 图','查找':'第6章 查找','排序':'第7章 排序'};
    classes.forEach(function(c){
      var co={id:uid('co'),classId:c.id,name:'数据结构'};kb.courses.push(co);
      var hmap={};
      kpNames.forEach(function(n){
        var hn=kpChapter[n];
        if(!hmap[hn]){hmap[hn]={id:uid('ch'),classId:c.id,course:co.id,name:hn};kb.chapters.push(hmap[hn]);}
        kb.cats.push({id:uid('cat'),classId:c.id,chapter:hmap[hn].id,name:n});
      });
      [['outline','数据结构教学大纲.pdf'],['slides','第03章-栈与队列.pptx'],['video','图结构专题讲解.mp4'],['exam','期末考试要求.pdf'],
       ['slides','二叉树遍历课件.pptx'],['outline','查找与排序教学大纲.pdf']].forEach(function(t,i){
        kb.mats.push({id:uid('mat'),classId:c.id,cat:kb.cats.filter(function(x){return x.classId===c.id;})[i%kpNames.length].id,
          type:t[0],name:t[1],size:(120+i*47)+' KB',date:fmtDate(Date.now()-(30-i*3)*86400000),content:'',video:'',dur:''});
      });
    });
    saveKB(kb);

    var qb={papers:[],questions:[]},papers=[];
    classes.forEach(function(c){
      paperNames.forEach(function(pname,pi){
        var pp={id:uid('pp'),classId:c.id,name:pname,date:fmtDate(Date.now()-(40-pi*5)*86400000),ids:[]};
        var qi=0;
        kpNames.forEach(function(point){
          for(var k=0;k<2;k++){
            var type=typeList[qi%typeList.length];qi++;
            var stem=({
              single:'关于'+point+'，下列说法正确的是？',
              multi:'下列关于'+point+'的描述，正确的有哪些？',
              blank:point+'的核心特点是____。',
              judge:point+'的相关操作时间复杂度一定为 O(1)。'
            })[type];
            var q={id:uid('q'),classId:c.id,paper:pp.id,type:type,point:point,
              difficulty:kpLevel[point]<65?'hard':kpLevel[point]<80?'medium':'easy',score:5,stem:stem,
              options:type==='blank'?[]:['A. 选项一','B. 选项二','C. 选项三','D. 选项四'],answer:type==='multi'?'A,B':'A',
              analysis:'本题考查'+point+'的基本概念与典型应用。'};
            qb.questions.push(q);pp.ids.push(q.id);
          }
        });
        papers.push(pp);
      });
      qb.papers.push({id:uid('qp'),classId:c.id,name:'课程题库',subject:'数据结构',date:fmtDate(Date.now())});
    });
    saveQB(qb);savePapers(papers);

    var recs=[];
    var sgi=0;
    classes.forEach(function(c){
      c.students.forEach(function(s){
        var base=s._base||70, sg=sgi++;
        for(var i=0;i<8;i++){
          var pp=papers.filter(function(p){return p.classId===c.id;})[i];
          var items=[],qi=0;
          kpNames.forEach(function(point){
            for(var k=0;k<2;k++){
              var type=typeList[qi%typeList.length];qi++;
              var seed=sg*1000+i*100+qi*7+k;
              var p=base*0.46+kpLevel[point]*0.46+typeBias[type]*0.6+((i/7)*14-6)+(rand(seed)*2-1)*3.5;
              p=Math.max(15,Math.min(98,p));
              items.push({qid:uid('it'),type:type,point:point,score:5,correct:rand(seed+777)<p/100,
                time:22+Math.floor(rand(seed+333)*38),subjective:false});
            }
          });
          var right=items.filter(function(x){return x.correct;}).length;
          var acc=Math.round(right/items.length*100);
          recs.push({id:uid('rec'),studentId:s.id,classId:c.id,paperId:pp.id,paperName:pp.name,
            ts:Date.now()-(40-i*5)*86400000,items:items,score:acc,total:100,correctCount:right,objCount:items.length,
            accuracy:acc,duration:items.reduce(function(a,x){return a+x.time;},0)});
        }
      });
    });
    saveRecords(recs);
    return true;
  }

  global.T={
    KEYS:KEYS,load:load,save:save,uid:uid,esc:esc,$:$,fmtDate:fmtDate,fmtTime:fmtTime,
    mountTopbar:mountTopbar,toast:toast,modal:modal,
    currentUser:currentUser,requireLogin:requireLogin,logout:logout,
    getClasses:getClasses,saveClasses:saveClasses,getClass:getClass,getStudents:getStudents,getStudent:getStudent,
    getKB:getKB,saveKB:saveKB,getQB:getQB,saveQB:saveQB,getPapers:getPapers,savePapers:savePapers,
    getRecords:getRecords,saveRecords:saveRecords,recordsOf:recordsOf,computeStats:computeStats,
    publishToStudents:publishToStudents,importStudentRecords:importStudentRecords,seedDemo:seedDemo
  };

  if(currentUser()){
    try{
      if(!getClasses().length&&!localStorage.getItem('teacher_demo_init_v1')){
        seedDemo();
        localStorage.setItem('teacher_demo_init_v1','1');
      }
    }catch(e){}
  }
})(window);
