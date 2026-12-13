/* 学生端公共工具：顶栏个人空间入口 + 登录态（全部数据存本机 localStorage） */
(function(global){
  var AUTH='study_auth';
  function currentUser(){
    try{return JSON.parse(localStorage.getItem(AUTH)||'null');}catch(e){return null;}
  }
  function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}

  /* 在顶栏右上角注入“个人空间”入口；按当前页深度自动计算 profile.html 路径 */
  function injectProfileEntry(){
    var bar=document.querySelector('header.topbar');
    if(!bar||bar.querySelector('.space-link'))return;
    var u=currentUser();
    var name=u&&u.name?u.name:'同学';
    var link=document.createElement('a');
    link.href='profile.html';
    link.className='space-link';
    link.style.cssText='display:inline-flex;align-items:center;gap:6px;margin-left:auto;padding:6px 13px;border-radius:999px;background:#eaf1ff;color:#2563eb;font-size:12.5px;font-weight:600;white-space:nowrap;text-decoration:none';
    link.title='个人空间';
    link.innerHTML='<span style="width:20px;height:20px;border-radius:50%;background:linear-gradient(135deg,#4080ff,#165dff);color:#fff;display:inline-grid;place-items:center;font-size:11px">'+(esc(name).charAt(0))+'</span>'+esc(name)+' · 个人空间';
    // 去掉占位 spacer 的撑开作用，避免与 margin-left:auto 叠加产生双份空隙
    var spacer=bar.querySelector('.spacer');
    if(spacer&&spacer.style)spacer.style.flex='0 0 8px';
    bar.appendChild(link);
  }

  /* 知识库三级结构：课程 → 章节 → 知识点（兼容旧版扁平 cats 数据） */
  var KB_KEY='edu_kb_v1';
  function kbUid(p){return p+Date.now().toString(36)+Math.random().toString(36).slice(2,5);}
  function seedKB(){
    return {
      courses:[{id:'co1',name:'数据结构'},{id:'co2',name:'计算机网络'},{id:'co3',name:'概率论与数理统计'}],
      chapters:[
        {id:'ch1',course:'co1',name:'第1章 绪论'},
        {id:'ch2',course:'co1',name:'第2章 线性表'},
        {id:'ch3',course:'co1',name:'第3章 栈与队列'},
        {id:'ch4',course:'co1',name:'第4章 树与二叉树'},
        {id:'ch5',course:'co1',name:'第5章 图'},
        {id:'ch6',course:'co1',name:'第6章 查找'},
        {id:'ch7',course:'co1',name:'第7章 排序'},
        {id:'ch8',course:'co2',name:'第1章 计算机网络概述'},
        {id:'ch9',course:'co2',name:'第2章 物理层与数据链路层'},
        {id:'ch10',course:'co2',name:'第3章 网络层'},
        {id:'ch11',course:'co3',name:'第1章 随机事件与概率'},
        {id:'ch12',course:'co3',name:'第2章 随机变量及其分布'}
      ],
      cats:[
        {id:'p1',chapter:'ch1',name:'数据结构基本概念'},
        {id:'p2',chapter:'ch1',name:'算法复杂度分析'},
        {id:'p3',chapter:'ch2',name:'顺序表'},
        {id:'p4',chapter:'ch2',name:'链表'},
        {id:'p5',chapter:'ch3',name:'栈'},
        {id:'p6',chapter:'ch3',name:'队列'},
        {id:'p7',chapter:'ch3',name:'栈的应用'},
        {id:'p8',chapter:'ch4',name:'树的基本概念'},
        {id:'p9',chapter:'ch4',name:'二叉树遍历'},
        {id:'p10',chapter:'ch4',name:'哈夫曼树'},
        {id:'p11',chapter:'ch5',name:'图的存储'},
        {id:'p12',chapter:'ch5',name:'图的遍历'},
        {id:'p13',chapter:'ch5',name:'最短路径'},
        {id:'p14',chapter:'ch6',name:'顺序查找与二分查找'},
        {id:'p15',chapter:'ch6',name:'哈希查找'},
        {id:'p16',chapter:'ch7',name:'冒泡排序与快速排序'},
        {id:'p17',chapter:'ch7',name:'堆排序'},
        {id:'p18',chapter:'ch8',name:'计算机网络体系结构'},
        {id:'p19',chapter:'ch9',name:'差错控制'},
        {id:'p20',chapter:'ch10',name:'IP 协议与路由'},
        {id:'p21',chapter:'ch11',name:'古典概型'},
        {id:'p22',chapter:'ch12',name:'离散型随机变量'}
      ],
      mats:[
        {id:'m1',cat:'p5',type:'outline',name:'栈与队列教学大纲.pdf',size:'186 KB',date:'2026-09-01'},
        {id:'m2',cat:'p5',type:'slides',name:'第03章-栈与队列.pptx',size:'3.4 MB',date:'2026-09-05'},
        {id:'m3',cat:'p5',type:'video',name:'栈与队列专题讲解.mp4',size:'96 MB',date:'2026-09-07',video:'',dur:''},
        {id:'m4',cat:'p6',type:'exam',name:'队列单元测验要求.pdf',size:'88 KB',date:'2026-09-10'},
        {id:'m5',cat:'p8',type:'outline',name:'树与二叉树教学大纲.pdf',size:'204 KB',date:'2026-09-08'},
        {id:'m6',cat:'p9',type:'slides',name:'二叉树遍历课件.pptx',size:'4.1 MB',date:'2026-09-08'},
        {id:'m7',cat:'p9',type:'video',name:'二叉树遍历讲解.mp4',size:'134 MB',date:'2026-09-11',video:'',dur:''},
        {id:'m8',cat:'p1',type:'outline',name:'数据结构导论.pdf',size:'152 KB',date:'2026-09-01'},
        {id:'m9',cat:'p14',type:'slides',name:'第08章-查找.pptx',size:'2.6 MB',date:'2026-09-20'},
        {id:'m10',cat:'p16',type:'video',name:'排序算法专题.mp4',size:'128 MB',date:'2026-09-24',video:'',dur:''},
        {id:'m11',cat:'p20',type:'slides',name:'网络层协议精讲.pptx',size:'3.2 MB',date:'2026-10-12'},
        {id:'m12',cat:'p21',type:'outline',name:'概率论教学大纲.pdf',size:'176 KB',date:'2026-10-15'}
      ]
    };
  }
  function saveKB(d){try{localStorage.setItem(KB_KEY,JSON.stringify(d));}catch(e){}}
  function loadKB(){
    var d=null;
    try{d=JSON.parse(localStorage.getItem(KB_KEY)||'null');}catch(e){}
    if(!d||!Array.isArray(d.cats)||!Array.isArray(d.mats)){d=seedKB();saveKB(d);return d;}
    var changed=false;
    if(!Array.isArray(d.courses)||!d.courses.length){
      var co={id:'co1',name:'数据结构'},chs=[],pts=[];
      (d.cats||[]).forEach(function(c,i){
        var ch={id:kbUid('ch'),course:co.id,name:'第'+(i+1)+'章 '+c.name};
        chs.push(ch);pts.push({id:c.id,chapter:ch.id,name:c.name});
      });
      d.courses=[co];d.chapters=chs;d.cats=pts;changed=true;
    }
    if(!Array.isArray(d.chapters)){d.chapters=[];changed=true;}
    if(changed)saveKB(d);
    return d;
  }
  function chapterOfPoint(id,d){
    d=d||loadKB();
    var p=(d.cats||[]).filter(function(x){return x.id===id;})[0];
    return p?(d.chapters||[]).filter(function(x){return x.id===p.chapter;})[0]||null:null;
  }
  function courseOfPoint(id,d){
    d=d||loadKB();
    var h=chapterOfPoint(id,d);
    return h?(d.courses||[]).filter(function(x){return x.id===h.course;})[0]||null:null;
  }
  function pathOf(id,d){
    d=d||loadKB();
    if(!id)return '—';
    var co=(d.courses||[]).filter(function(x){return x.id===id;})[0];
    if(co)return co.name;
    var h=(d.chapters||[]).filter(function(x){return x.id===id;})[0];
    if(h){co=(d.courses||[]).filter(function(x){return x.id===h.course;})[0];return (co?co.name+' / ':'')+h.name;}
    var p=(d.cats||[]).filter(function(x){return x.id===id;})[0];
    if(p){h=(d.chapters||[]).filter(function(x){return x.id===p.chapter;})[0];if(h){co=(d.courses||[]).filter(function(x){return x.id===h.course;})[0];return (co?co.name+' / ':'')+h.name+' / '+p.name;}return p.name;}
    return '—';
  }
  function pointsOf(id,d){
    d=d||loadKB();
    if(!id)return [];
    if((d.courses||[]).some(function(x){return x.id===id;})){
      var hids=(d.chapters||[]).filter(function(x){return x.course===id;}).map(function(x){return x.id;});
      return (d.cats||[]).filter(function(x){return hids.indexOf(x.chapter)>=0;}).map(function(x){return x.id;});
    }
    if((d.chapters||[]).some(function(x){return x.id===id;})){
      return (d.cats||[]).filter(function(x){return x.chapter===id;}).map(function(x){return x.id;});
    }
    return [id];
  }

  global.STU={currentUser:currentUser,injectProfileEntry:injectProfileEntry,
    loadKB:loadKB,saveKB:saveKB,pathOf:pathOf,pointsOf:pointsOf,
    chapterOfPoint:chapterOfPoint,courseOfPoint:courseOfPoint,kbUid:kbUid};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',injectProfileEntry);
  else injectProfileEntry();
})(window);
