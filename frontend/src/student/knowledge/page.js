(function(){
  function $(id){return document.getElementById(id);}
  function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function uid(p){return STU.kbUid(p);}
  function today(){var d=new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');}
  var data=STU.loadKB(), courses=data.courses, chapters=data.chapters, cats=data.cats, mats=data.mats;
  var DEMO={video:'',dur:''};
  mats.forEach(function(m){if(m.type==='video'&&!m.video){m.video=DEMO.video;m.dur=DEMO.dur;}});
  var TYPE={outline:{n:'教学大纲',cls:'outline'},slides:{n:'课件',cls:'slides'},video:{n:'视频',cls:'video'},exam:{n:'考试要求',cls:'exam'}};
  var active=(cats.filter(function(p){return p.id==='p5';}).length?'p5':(cats.length?cats[0].id:'')), page=1, PER=5;
  var open={};
  if(courses.length)open['course:'+courses[0].id]=true;
  var ac=STU.chapterOfPoint(active,data);
  if(ac){open['chapter:'+ac.id]=true;if(ac.course)open['course:'+ac.course]=true;}
  function save(){data.courses=courses;data.chapters=chapters;data.cats=cats;data.mats=mats;STU.saveKB(data);}
  function kindOf(id){
    if(courses.some(function(x){return x.id===id;}))return 'course';
    if(chapters.some(function(x){return x.id===id;}))return 'chapter';
    return 'point';
  }
  function pointIdsOf(id){return STU.pointsOf(id,data);}
  function count(id){var ids=pointIdsOf(id);return mats.filter(function(m){return ids.indexOf(m.cat)>=0;}).length;}
  function toast(msg){var t=$('toast');t.textContent=msg;t.classList.add('show');clearTimeout(t._t);t._t=setTimeout(function(){t.classList.remove('show');},2200);}
  function fmtSize(f){return f?(f.size>1048576?(f.size/1048576).toFixed(1)+' MB':Math.max(1,Math.round(f.size/1024))+' KB'):'—';}
  function addMat(name,type,cat,file,content){
    if(!cat||kindOf(cat)!=='point'){toast('请先在课程章节下选择具体知识点');return null;}
    var m={id:uid('m'),cat:cat,type:type,name:name,size:fmtSize(file),date:today()};
    if(content)m.content=content;
    mats.push(m);
    save();renderAll();toast('已加入「'+cats.filter(function(p){return p.id===cat;})[0].name+'」');
    return m;
  }
  function qs(name){var m=new RegExp('(?:\\?|&)'+name+'=([^&]*)').exec(location.search);return m?decodeURIComponent(m[1]):'';}

  function renderCats(){
    var html=courses.map(function(co){
      var chs=chapters.filter(function(x){return x.course===co.id;});
      var oc=!!open['course:'+co.id];
      if(!oc)return '<div class="cat-item lv-course'+(active===co.id?' active':'')+'" data-kind="course" data-id="'+co.id+'">'+
        '<span class="tw">▸</span><span class="t">'+esc(co.name)+'</span><span class="count">'+count(co.id)+'</span>'+
        '<span class="ops"><span data-rename="course" data-id="'+co.id+'" title="重命名课程">✎</span><span data-remove="course" data-id="'+co.id+'" title="删除课程">✕</span></span></div>';
      var inner=chs.map(function(ch){
        var ps=cats.filter(function(p){return p.chapter===ch.id;});
        var oh=!!open['chapter:'+ch.id];
        var s='<div class="cat-item lv-chapter'+(active===ch.id?' active':'')+'" data-kind="chapter" data-id="'+ch.id+'">'+
          '<span class="tw">'+(oh?'▾':'▸')+'</span><span class="t">'+esc(ch.name)+'</span><span class="count">'+count(ch.id)+'</span>'+
          '<span class="ops"><span data-rename="chapter" data-id="'+ch.id+'" title="重命名章节">✎</span><span data-remove="chapter" data-id="'+ch.id+'" title="删除章节">✕</span></span></div>';
        if(oh){
          s+=ps.map(function(p){
            return '<div class="cat-item lv-point'+(active===p.id?' active':'')+'" data-kind="point" data-id="'+p.id+'">'+
              '<span class="t">'+esc(p.name)+'</span><span class="count">'+count(p.id)+'</span>'+
              '<span class="ops"><span data-rename="point" data-id="'+p.id+'" title="重命名知识点">✎</span><span data-remove="point" data-id="'+p.id+'" title="删除知识点">✕</span></span></div>';
          }).join('')+'<div class="cat-add" data-add="point" data-id="'+ch.id+'">＋ 新建知识点</div>';
        }
        return s;
      }).join('');
      return '<div class="cat-item lv-course'+(active===co.id?' active':'')+'" data-kind="course" data-id="'+co.id+'">'+
        '<span class="tw">▾</span><span class="t">'+esc(co.name)+'</span><span class="count">'+count(co.id)+'</span>'+
        '<span class="ops"><span data-rename="course" data-id="'+co.id+'" title="重命名课程">✎</span><span data-remove="course" data-id="'+co.id+'" title="删除课程">✕</span></span></div>'+
        inner+'<div class="cat-add lv-add-chapter" data-add="chapter" data-id="'+co.id+'">＋ 新建章节</div>';
    }).join('')+'<div class="cat-item cat-new" id="catNew">＋ 新建课程</div>';
    $('catNav').innerHTML=html;
    $('crumbCat').textContent=STU.pathOf(active,data);
    var p=active&&kindOf(active)==='point'?cats.filter(function(x){return x.id===active;})[0]:null;
    $('addPanelTitle').textContent=p?'添加内容到「'+p.name+'」':'添加内容（请在左侧选择具体知识点）';
    $('sideSummary').innerHTML='共 <b>'+courses.length+'</b> 门课程 · <b>'+chapters.length+'</b> 个章节<br><b>'+cats.length+'</b> 个知识点 · 归档 <b>'+mats.length+'</b> 份资料<br><span style="font-size:11px">数据保存在本机浏览器</span>';
  }
  function renderStats(){
    var by={outline:0,slides:0,video:0,exam:0};
    mats.forEach(function(m){if(by[m.type]!=null)by[m.type]++;});
    var cards=[['课程',courses.length],['章节',chapters.length],['知识点',cats.length],['当前范围资料',count(active)],['教学大纲',by.outline],['课件',by.slides],['视频',by.video],['考试要求',by.exam]];
    $('statCards').innerHTML=cards.map(function(x){return '<div class="stat-card"><div class="num">'+x[1]+'</div><div class="lbl">'+x[0]+'</div></div>';}).join('');
  }
  function filtered(){
    var kw=$('docKw').value.trim(), ids=pointIdsOf(active);
    return mats.filter(function(m){return ids.indexOf(m.cat)>=0&&(!kw||m.name.toLowerCase().indexOf(kw.toLowerCase())>=0);});
  }
  function renderDocs(){
    var list=filtered();
    var pages=Math.max(1,Math.ceil(list.length/PER));
    if(page>pages)page=pages;
    var pageList=list.slice((page-1)*PER,page*PER);
    $('listBadge').textContent='当前范围共 '+list.length+' 份';
    var DOC='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>';
    var rows=pageList.map(function(m){
      var t=TYPE[m.type]||TYPE.outline;
      return '<tr><td class="name">'+esc(m.name)+'<span class="sub">'+(m.content?esc(String(m.content).slice(0,46))+'…':t.n)+'</span></td>'+
        '<td><span class="type-tag '+t.cls+'">'+t.n+'</span></td><td>'+esc(m.size)+'</td><td>'+esc(m.date)+'</td>'+
        '<td class="op"><span data-doc="view" data-id="'+m.id+'">查看</span><span class="danger" data-doc="del" data-id="'+m.id+'">删除</span></td></tr>';
    }).join('');
    $('docBody').innerHTML=rows||'<tr><td colspan="5" style="text-align:center;color:var(--muted);padding:32px">当前知识点暂无资料，可在下方添加内容或上传文件</td></tr>';
    $('pageInfo').textContent=list.length?('第 '+(page-1)*PER+1+'–'+Math.min(page*PER,list.length)+' 条，共 '+list.length+' 条'):'共 0 条';
    var btns='<button '+(page<=1?'disabled':'')+' data-page="'+(page-1)+'">上一页</button>';
    for(var i=1;i<=pages;i++)btns+='<button data-page="'+i+'"'+(i===page?' class="cur"':'')+'>'+i+'</button>';
    btns+='<button '+(page>=pages?'disabled':'')+' data-page="'+(page+1)+'">下一页</button>';
    $('pager').innerHTML=btns;
    var cards=pageList.map(function(m){
      var t=TYPE[m.type]||TYPE.outline;
      if(m.type==='video'){
        return '<div class="doc-card vcard">'+
          '<div class="vthumb" data-doc="view" data-id="'+m.id+'" title="点击播放">'+
            '<img src="" alt="视频封面">'+
            '<span class="vmark">视频资料</span><span class="vdur">'+(m.dur||'06:00')+'</span>'+
            '<span class="vplay"><svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg></span>'+
          '</div>'+
          '<div class="vbody"><div class="doc-card-name" title="'+esc(m.name)+'">'+esc(m.name)+'</div>'+
          '<div class="doc-card-meta">'+esc(m.size)+' · '+esc(m.date)+'</div>'+
          '<div class="doc-card-op"><span data-doc="view" data-id="'+m.id+'">播放示例</span><span class="danger" data-doc="del" data-id="'+m.id+'">删除</span></div></div></div>';
      }
      return '<div class="doc-card"><div class="doc-card-top"><span class="doc-ic">'+DOC+'</span><span class="type-tag '+t.cls+'">'+t.n+'</span></div>'+
        '<div class="doc-card-name" title="'+esc(m.name)+'">'+esc(m.name)+'</div>'+
        '<div class="doc-card-meta">'+esc(m.size)+' · '+esc(m.date)+'</div>'+
        '<div class="doc-card-op"><span data-doc="view" data-id="'+m.id+'">查看</span><span class="danger" data-doc="del" data-id="'+m.id+'">删除</span></div></div>';
    }).join('');
    cards+='<div class="doc-card doc-add" id="docAdd"><span class="plus">+</span><span>添加资料</span></div>';
    $('docGrid').innerHTML=cards;
  }
  function renderAll(){renderCats();renderStats();renderDocs();}

  /* 三级分类交互 */
  function nodeName(kind,id){
    var arr=kind==='course'?courses:kind==='chapter'?chapters:cats;
    var x=arr.filter(function(v){return v.id===id;})[0];
    return x?x.name:'该分类';
  }
  function removeNode(kind,id){
    var label=kind==='course'?'及其下章节、知识点和资料':kind==='chapter'?'及其下知识点和资料':'及其下资料';
    if(!confirm('删除「'+nodeName(kind,id)+'」'+label+'？'))return;
    var ids=pointIdsOf(id);
    mats=mats.filter(function(m){return ids.indexOf(m.cat)<0;});
    if(kind==='course'){
      var hids=chapters.filter(function(x){return x.course===id;}).map(function(x){return x.id;});
      cats=cats.filter(function(p){return hids.indexOf(p.chapter)<0;});
      chapters=chapters.filter(function(x){return x.course!==id;});
      courses=courses.filter(function(x){return x.id!==id;});
      delete open['course:'+id];
    }else if(kind==='chapter'){
      cats=cats.filter(function(p){return p.chapter!==id;});
      chapters=chapters.filter(function(x){return x.id!==id;});
      delete open['chapter:'+id];
    }else cats=cats.filter(function(p){return p.id!==id;});
    if(active===id||ids.indexOf(active)>=0)active=cats.length?cats[0].id:(courses.length?courses[0].id:'');
    save();renderAll();toast('已删除');
  }
  function onCatClick(e){
    if(e.target.closest('#catNew')||e.target.closest('#sideNewCat')||e.target.closest('#newCatBtn')){openEditor('course');return;}
    var a=e.target.closest('[data-add]');
    if(a){openEditor(a.dataset.add,null,a.dataset.id);return;}
    var r=e.target.closest('[data-rename]');
    if(r){var k=r.dataset.rename,id=r.dataset.id;openEditor(k,nodeOf(k,id));return;}
    var del=e.target.closest('[data-remove]');
    if(del){removeNode(del.dataset.remove,del.dataset.id);return;}
    var item=e.target.closest('[data-kind]');
    if(item){
      var kind=item.dataset.kind,id2=item.dataset.id;
      if(kind==='course')open['course:'+id2]=!open['course:'+id2];
      if(kind==='chapter')open['chapter:'+id2]=!open['chapter:'+id2];
      active=id2;page=1;renderAll();
    }
  }
  function nodeOf(kind,id){
    var arr=kind==='course'?courses:kind==='chapter'?chapters:cats;
    return arr.filter(function(v){return v.id===id;})[0];
  }
  $('catNav').addEventListener('click',onCatClick);
  $('sideNewCat').addEventListener('click',onCatClick);
  $('newCatBtn').addEventListener('click',onCatClick);

  var editCtx=null;
  function openEditor(level,def,parentId){
    editCtx={level:level,def:def||null,parent:parentId||(def?(level==='chapter'?def.course:def.chapter):'')};
    var label={course:'课程',chapter:'章节',point:'知识点'}[level];
    $('nameTitle').textContent=(def?'重命名':'新建')+label;
    if(def)$('nameSub').textContent='修改'+label+'名称';
    else if(level==='course')$('nameSub').textContent='课程是知识库的最高层级，例如「数据结构」';
    else $('nameSub').textContent='将创建在「'+STU.pathOf(editCtx.parent,data)+'」下';
    $('nameInput').value=def?def.name:'';
    $('nameMask').classList.add('show');setTimeout(function(){$('nameInput').focus();},30);
  }
  function closeName(){$('nameMask').classList.remove('show');editCtx=null;}
  $('nameCancel').addEventListener('click',closeName);
  $('nameMask').addEventListener('click',function(e){if(e.target===$('nameMask'))closeName();});
  $('nameConfirm').addEventListener('click',function(){
    if(!editCtx)return;
    var v=$('nameInput').value.trim();if(!v){$('nameInput').focus();return;}
    var level=editCtx.level, def=editCtx.def, parent=editCtx.parent;
    if(level!=='course'&&!parent){toast(level==='chapter'?'请先创建课程':'请先创建章节');return;}
    if(def){def.name=v;}
    else if(level==='course'){
      var co={id:uid('co'),name:v};courses.push(co);active=co.id;open['course:'+co.id]=true;
    }else if(level==='chapter'){
      var ch={id:uid('ch'),course:parent,name:v};chapters.push(ch);active=ch.id;open['chapter:'+ch.id]=true;open['course:'+parent]=true;
    }else{
      var p={id:uid('p'),chapter:parent,name:v};cats.push(p);active=p.id;open['chapter:'+parent]=true;
      var h=chapters.filter(function(x){return x.id===parent;})[0];if(h)open['course:'+h.course]=true;
    }
    save();renderAll();toast((def?'已重命名':'已创建')+'「'+v+'」');closeName();
  });
  $('nameInput').addEventListener('keydown',function(e){if(e.key==='Enter')$('nameConfirm').click();});

  /* 资料查看 / 删除 / 分页 */
  function onDocClick(e){
    var doc=e.target.closest('[data-doc]');
    if(doc){
      var m=mats.filter(function(x){return x.id===doc.dataset.id;})[0];if(!m)return;
      if(doc.dataset.doc==='view'){
        if(m.type==='video'){
          $('vbTitle').textContent=m.name;
          $('vbPlayer').src=m.video||DEMO.video;
          $('videoMask').classList.add('show');$('vbPlayer').play().catch(function(){});
        }else alert('【'+m.name+'】\n\n类型：'+(TYPE[m.type]||TYPE.outline).n+'\n大小：'+m.size+'\n上传时间：'+m.date+'\n\n'+(m.content||'（暂无正文内容，资料已归档到知识库）').slice(0,500));
      }
      else if(confirm('确认删除资料「'+m.name+'」？')){mats=mats.filter(function(x){return x.id!==m.id;});save();renderAll();toast('已删除资料');}
      return;
    }
    var add=e.target.closest('#docAdd');
    if(add){$('fileInput').click();return;}
    var pg=e.target.closest('[data-page]');
    if(pg&&!pg.disabled){page=+pg.dataset.page;renderDocs();}
  }
  $('docBody').addEventListener('click',onDocClick);
  $('docGrid').addEventListener('click',onDocClick);
  $('pager').addEventListener('click',onDocClick);
  function closeVideo(){$('videoMask').classList.remove('show');$('vbPlayer').pause();$('vbPlayer').currentTime=0;}
  $('vbClose').addEventListener('click',closeVideo);
  $('videoMask').addEventListener('click',function(e){if(e.target===$('videoMask'))closeVideo();});
  document.addEventListener('keydown',function(e){if(e.key==='Escape')closeVideo();});
  $('docKw').addEventListener('input',function(){page=1;renderDocs();});
  $('globalKw').addEventListener('keydown',function(e){
    if(e.key==='Enter'){var v=this.value.trim();$('docKw').value=v;page=1;renderDocs();}
  });

  /* 上传弹窗 */
  function defaultPoint(){
    if(active&&kindOf(active)==='point')return active;
    return pointIdsOf(active)[0]||(cats.length?cats[0].id:'');
  }
  function openUpload(){
    var sel=defaultPoint();
    $('upCat').innerHTML=courses.map(function(co){
      var hs=chapters.filter(function(h){return h.course===co.id;});
      return '<optgroup label="'+esc(co.name)+'">'+hs.map(function(h){
        var ps=cats.filter(function(p){return p.chapter===h.id;});
        return ps.map(function(p){return '<option value="'+p.id+'"'+(p.id===sel?' selected':'')+'>'+esc(h.name+' / '+p.name)+'</option>';}).join('');
      }).join('')+'</optgroup>';
    }).join('');
    $('upName').value='';$('upFile').value='';$('upMask').classList.add('show');
  }
  $('pickFileBtn').addEventListener('click',openUpload);
  $('upCancel').addEventListener('click',function(){$('upMask').classList.remove('show');});
  $('upMask').addEventListener('click',function(e){if(e.target===$('upMask'))$('upMask').classList.remove('show');});
  $('upConfirm').addEventListener('click',function(){
    var f=$('upFile').files[0];var name=$('upName').value.trim()||(f?f.name:'');
    if(!name){$('upName').focus();return;}
    addMat(name,$('upType').value,$('upCat').value,f);$('upMask').classList.remove('show');
  });
  function addFromInput(input,type){
    var f=input.files[0];if(!f)return;
    addMat(f.name,type,defaultPoint(),f);input.value='';
  }
  $('fileInput').addEventListener('change',function(){addFromInput(this,'outline');});
  $('dropInput').addEventListener('change',function(){addFromInput(this,'outline');});
  $('dropZone').addEventListener('click',function(){$('dropInput').click();});
  $('dropZone').addEventListener('dragover',function(e){e.preventDefault();this.classList.add('drag');});
  $('dropZone').addEventListener('dragleave',function(){this.classList.remove('drag');});
  $('dropZone').addEventListener('drop',function(e){
    e.preventDefault();this.classList.remove('drag');
    var f=e.dataTransfer.files[0];if(!f)return;
    var ext=(f.name.split('.').pop()||'').toLowerCase();
    var t={pdf:'outline',ppt:'slides',pptx:'slides',doc:'outline',docx:'outline',mp4:'video',mov:'video'}[ext]||'outline';
    addMat(f.name,t,defaultPoint(),f);
  });

  /* 添加面板 */
  $('addTabs').addEventListener('click',function(e){
    var b=e.target.closest('.tab');if(!b)return;
    Array.prototype.forEach.call(this.querySelectorAll('.tab'),function(x){x.classList.toggle('active',x===b);});
    ['text','file','url'].forEach(function(p){$('panel-'+p).classList.toggle('active',p===b.dataset.panel);});
  });
  $('addTextBtn').addEventListener('click',function(){
    var txt=$('pasteText').value.trim();if(!txt){$('pasteText').focus();return;}
    addMat(txt.slice(0,24)+(txt.length>24?'…':''),$('pasteType').value,defaultPoint(),null,txt);
    $('pasteText').value='';
  });
  $('addUrlBtn').addEventListener('click',function(){
    var u=$('urlInput').value.trim();if(!/^https?:\/\//.test(u)){alert('请输入合法的网页链接');return;}
    addMat(u.slice(0,42)+(u.length>42?'…':''),$('urlType').value,defaultPoint(),null,u);
    $('urlInput').value='';
  });

  var kw=qs('kw');if(kw){$('docKw').value=kw;}
  var catParam=qs('cat');
  if(catParam&&nodeOf(kindOf(catParam),catParam)){
    active=catParam;
    var h=STU.chapterOfPoint(catParam,data)||chapters.filter(function(x){return x.id===catParam;})[0];
    if(h){open['chapter:'+h.id]=true;if(h.course)open['course:'+h.course]=true;}
    var co=courses.filter(function(x){return x.id===catParam;})[0];
    if(co)open['course:'+co.id]=true;
  }
  renderAll();
})();