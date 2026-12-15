(function(){
  var T=window.T,$=T.$,esc=T.esc;
  if(!T.requireLogin())return;
  T.mountTopbar('knowledge.html');
  var TYPES={outline:'教学大纲',slides:'课件',video:'视频',exam:'考试要求'};
  var clsId='',catId='',type='',open={};

  function initClass(){
    var cs=T.getClasses();
    $('classSel').innerHTML=cs.length?cs.map(function(c){return '<option value="'+c.id+'">'+esc(c.name)+'</option>';}).join(''):'<option value="">暂无班级</option>';
    clsId=cs.length?cs[0].id:'';
    open=initOpen();
    $('classSel').onchange=function(){clsId=this.value;catId='';type='';open=initOpen();renderCats();renderMats();};
  }

  function kb(){return T.getKB();}
  function initOpen(){
    var o={},co=courses()[0];
    if(co){
      o['c:'+co.id]=true;
      var h=chapters().filter(function(x){return x.course===co.id;})[0];
      if(h)o['h:'+h.id]=true;
    }
    return o;
  }
  function courses(){return kb().courses.filter(function(c){return c.classId===clsId;});}
  function chapters(){return kb().chapters.filter(function(c){return c.classId===clsId;});}
  function cats(){return kb().cats.filter(function(c){return c.classId===clsId;});}
  function mats(){return kb().mats.filter(function(m){return m.classId===clsId;});}
  function kindOf(id){
    if(courses().some(function(x){return x.id===id;}))return 'course';
    if(chapters().some(function(x){return x.id===id;}))return 'chapter';
    return 'point';
  }
  function pointIdsOf(id){
    if(!id)return cats().map(function(p){return p.id;});
    var k=kindOf(id);
    if(k==='point')return [id];
    if(k==='chapter')return cats().filter(function(p){return p.chapter===id;}).map(function(p){return p.id;});
    var hids=chapters().filter(function(h){return h.course===id;}).map(function(h){return h.id;});
    return cats().filter(function(p){return hids.indexOf(p.chapter)>=0;}).map(function(p){return p.id;});
  }
  function fullName(id){
    var p=cats().filter(function(x){return x.id===id;})[0];if(!p)return '未分类';
    var h=chapters().filter(function(x){return x.id===p.chapter;})[0];
    var co=h?courses().filter(function(x){return x.id===h.course;})[0]:null;
    return (co?co.name+' / ':'')+(h?h.name+' / ':'')+p.name;
  }
  function nodeName(id){
    var arr=kindOf(id)==='course'?courses():kindOf(id)==='chapter'?chapters():cats();
    var x=arr.filter(function(v){return v.id===id;})[0];return x?x.name:'该分类';
  }
  function removeNode(kind,id){
    var label=kind==='course'?'及其下章节、知识点和资料':kind==='chapter'?'及其下知识点和资料':'及其下资料';
    if(!confirm('删除「'+nodeName(id)+'」'+label+'？'))return;
    var d=kb(),ids=pointIdsOf(id);
    d.mats=d.mats.filter(function(m){return ids.indexOf(m.cat)<0;});
    if(kind==='course'){
      var hids=d.chapters.filter(function(x){return x.classId===clsId&&x.course===id;}).map(function(x){return x.id;});
      d.cats=d.cats.filter(function(p){return hids.indexOf(p.chapter)<0;});
      d.chapters=d.chapters.filter(function(x){return !(x.classId===clsId&&x.course===id);});
      d.courses=d.courses.filter(function(x){return !(x.classId===clsId&&x.id===id);});
    }else if(kind==='chapter'){
      d.cats=d.cats.filter(function(p){return p.chapter!==id;});
      d.chapters=d.chapters.filter(function(x){return x.id!==id;});
    }else d.cats=d.cats.filter(function(p){return p.id!==id;});
    if(catId===id||ids.indexOf(catId)>=0)catId='';
    T.saveKB(d);renderCats();renderMats();T.toast('已删除');
  }

  function renderCats(){
    var all=mats(),html='<div class="cat'+(catId===''?' active':'')+'" data-id="">全部资料<span class="cnt">'+all.length+'</span></div>';
    courses().forEach(function(co){
      var hs=chapters().filter(function(h){return h.course===co.id;}),oc=!!open['c:'+co.id];
      var head='<div class="cat lv-co'+(catId===co.id?' active':'')+'" data-id="'+co.id+'"><span class="tw">'+(oc?'▾':'▸')+'</span>'+esc(co.name)+
        '<span class="grow"></span><span class="x" data-delnode="course" data-id="'+co.id+'" title="删除课程">✕</span><span class="cnt">'+pointIdsOf(co.id).length+'</span></div>';
      if(!oc){html+=head;return;}
      var inner=hs.map(function(h){
        var ps=cats().filter(function(p){return p.chapter===h.id;}),oh=!!open['h:'+h.id];
        var s='<div class="cat lv-ch'+(catId===h.id?' active':'')+'" data-id="'+h.id+'"><span class="tw">'+(oh?'▾':'▸')+'</span>'+esc(h.name)+
          '<span class="grow"></span><span class="x" data-delnode="chapter" data-id="'+h.id+'" title="删除章节">✕</span><span class="cnt">'+ps.length+'</span></div>';
        if(oh){
          s+=ps.map(function(p){
            return '<div class="cat lv-pt'+(catId===p.id?' active':'')+'" data-id="'+p.id+'">'+esc(p.name)+
              '<span class="grow"></span><span class="x" data-delnode="point" data-id="'+p.id+'" title="删除知识点">✕</span><span class="cnt">'+all.filter(function(m){return m.cat===p.id;}).length+'</span></div>';
          }).join('')+'<div class="cat-add" data-add="point" data-id="'+h.id+'">＋ 新建知识点</div>';
        }
        return s;
      }).join('');
      html+=head+inner+'<div class="cat-add lv-add-chapter" data-add="chapter" data-id="'+co.id+'">＋ 新建章节</div>';
    });
    $('catList').innerHTML=html;
    Array.prototype.forEach.call($('catList').querySelectorAll('.cat,.cat-add'),function(el){
      el.onclick=function(e){
        var add=e.target.getAttribute('data-add');
        if(add){openEditor(add,e.target.getAttribute('data-id'));return;}
        var del=e.target.getAttribute('data-delnode');
        if(del){removeNode(del,e.target.getAttribute('data-id'));return;}
        var id=el.getAttribute('data-id'),k=id?kindOf(id):'';
        if(k==='course')open['c:'+id]=!open['c:'+id];
        if(k==='chapter')open['h:'+id]=!open['h:'+id];
        catId=id;renderCats();renderMats();
      };
    });
  }

  function renderTabs(){
    var keys=[''].concat(Object.keys(TYPES));
    $('typeTabs').innerHTML=keys.map(function(k){
      return '<button data-t="'+k+'" class="'+(type===k?'active':'')+'">'+(k?TYPES[k]:'全部类型')+'</button>';
    }).join('');
    Array.prototype.forEach.call($('typeTabs').children,function(b){b.onclick=function(){type=b.getAttribute('data-t');renderTabs();renderMats();};});
  }

  function renderMats(){
    if(!clsId){$('matList').innerHTML='<div class="empty">请先到「班级学生」创建一个班级</div>';return;}
    var ids=pointIdsOf(catId);
    var list=mats().filter(function(m){return (!catId||ids.indexOf(m.cat)>=0)&&(!type||m.type===type);});
    if(!list.length){$('matList').innerHTML='<div class="empty">该范围内暂无资料<br>点击右上角「上传资料」添加</div>';return;}
    $('matList').innerHTML='<table><thead><tr><th>资料名称</th><th>类型</th><th>所属知识点</th><th>大小</th><th>日期</th><th>操作</th></tr></thead><tbody>'+
      list.map(function(m){
        return '<tr><td><div class="name">'+esc(m.name)+'</div>'+(m.content?'<div class="sub">已添加文本/链接内容</div>':'')+'</td>'+
          '<td><span class="chip blue">'+TYPES[m.type]+'</span></td><td>'+esc(fullName(m.cat))+'</td>'+
          '<td>'+esc(m.size||'—')+'</td><td style="color:var(--muted)">'+esc(m.date||'')+'</td>'+
          '<td><div class="op"><a data-edit="'+m.id+'">编辑</a><span class="danger" data-del="'+m.id+'">删除</span></div></td></tr>';
      }).join('')+'</tbody></table>';
    Array.prototype.forEach.call(document.querySelectorAll('[data-del]'),function(el){
      el.onclick=function(){
        if(!confirm('确定删除该资料？'))return;
        var kb=T.getKB();kb.mats=kb.mats.filter(function(x){return x.id!==el.getAttribute('data-del');});T.saveKB(kb);renderCats();renderMats();T.toast('已删除');
      };
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-edit]'),function(el){
      el.onclick=function(){uploadForm(mats().filter(function(x){return x.id===el.getAttribute('data-edit');})[0]);};
    });
  }

  function uploadForm(m){
    T.modal(m?'编辑资料':'上传资料',
      '<div class="form-row"><label>选择文件（仅读取文件名与大小，内容存本机）</label><input type="file" class="input" id="fFile"></div>'+
      '<div class="form-row"><label>资料名称</label><input class="input" id="fName" value="'+esc(m?m.name:'')+'" placeholder="也可直接填写名称"></div>'+
      '<div class="form-grid"><div class="form-row"><label>类型</label><select class="input" id="fType">'+
        Object.keys(TYPES).map(function(k){return '<option value="'+k+'"'+((m?m.type:'outline')===k?' selected':'')+'>'+TYPES[k]+'</option>';}).join('')+'</select></div>'+
      '<div class="form-row"><label>所属知识点</label><select class="input" id="fCat"><option value="">未分类</option>'+
        courses().map(function(co){
          return '<optgroup label="'+esc(co.name)+'">'+chapters().filter(function(h){return h.course===co.id;}).map(function(h){
            return cats().filter(function(p){return p.chapter===h.id;}).map(function(p){
              return '<option value="'+p.id+'"'+(((m&&m.cat===p.id)||(!m&&catId===p.id))?' selected':'')+'>'+esc(h.name+' / '+p.name)+'</option>';
            }).join('');
          }).join('')+'</optgroup>';
        }).join('')+'</select></div></div>'+
      '<div class="form-row"><label>正文内容或链接（可选，供学生在线查看）</label><textarea class="input" id="fContent" placeholder="粘贴文本内容或资源链接">'+esc(m?m.content:'')+'</textarea></div>',
      function(mask){
        var file=mask.querySelector('#fFile').files[0];
        var name=mask.querySelector('#fName').value.trim()||(file?file.name:'');
        if(!name){T.toast('请填写名称或选择文件');return false;}
        var kb=T.getKB();
        var obj=m||{id:T.uid('mat')};
        obj.classId=clsId;obj.name=name;obj.type=mask.querySelector('#fType').value;
        obj.cat=mask.querySelector('#fCat').value;
        obj.size=file?Math.max(1,Math.round(file.size/1024))+' KB':(m?m.size:'—');
        obj.date=T.fmtDate(Date.now());obj.content=mask.querySelector('#fContent').value.trim();
        if(file&&/video/.test(obj.type)){obj.video='';obj.dur='';}
        if(m)kb.mats=kb.mats.map(function(x){return x.id===m.id?obj:x;});else kb.mats.push(obj);
        T.saveKB(kb);renderCats();renderMats();T.toast('已保存');
      });
  }

  function openEditor(level,parentId){
    var label={course:'课程',chapter:'章节',point:'知识点'}[level];
    var parentName='';
    if(level==='chapter')parentName=(courses().filter(function(x){return x.id===parentId;})[0]||{}).name;
    else if(level==='point'){
      var ph=chapters().filter(function(x){return x.id===parentId;})[0];
      if(ph){var pc=courses().filter(function(x){return x.id===ph.course;})[0];parentName=(pc?pc.name+' / ':'')+ph.name;}
    }
    var tip=level==='course'?'课程是最高层级，例如「数据结构」':'将创建在「'+(parentName||'')+'」下';
    T.modal('新建'+label,
      '<div class="form-row"><label>'+tip+'</label><input class="input" id="nName" placeholder="请输入'+label+'名称"></div>',
      function(mask){
        var name=mask.querySelector('#nName').value.trim();
        if(!name){T.toast('请填写名称');return false;}
        var d=T.getKB();
        if(level==='course'){
          var co={id:T.uid('co'),classId:clsId,name:name};d.courses.push(co);catId=co.id;open['c:'+co.id]=true;
        }else if(level==='chapter'){
          var h={id:T.uid('ch'),classId:clsId,course:parentId,name:name};d.chapters.push(h);catId=h.id;open['h:'+h.id]=true;open['c:'+parentId]=true;
        }else{
          var p={id:T.uid('cat'),classId:clsId,chapter:parentId,name:name};d.cats.push(p);catId=p.id;
          var h2=d.chapters.filter(function(x){return x.id===parentId;})[0];
          if(h2){open['h:'+parentId]=true;open['c:'+h2.course]=true;}
        }
        T.saveKB(d);renderCats();renderMats();T.toast('已新增'+label);
      });
  }
  $('btnNewCat').onclick=function(){openEditor('course');};
  $('btnUpload').onclick=function(){
    if(!clsId){T.toast('请先创建班级');return;}
    uploadForm();
  };
  $('btnPublish').onclick=function(){
    var n=T.publishToStudents();T.toast(n?('已发布 '+n+' 项内容到学生端'):'暂无可发布的内容');
  };

  initClass();renderCats();renderTabs();renderMats();
})();