(function(){
  var T=window.T,$=T.$,esc=T.esc;
  if(!T.requireLogin())return;
  T.mountTopbar('question-bank.html');
  var TYPE={single:'单选题',multi:'多选题',blank:'填空题',judge:'判断题'};
  var DIFF={easy:'简单',medium:'中等',hard:'困难'};
  var clsId='',tab='q';

  function initClass(){
    var cs=T.getClasses();
    $('classSel').innerHTML=cs.length?cs.map(function(c){return '<option value="'+c.id+'">'+esc(c.name)+'</option>';}).join(''):'<option value="">暂无班级</option>';
    clsId=cs.length?cs[0].id:'';
    $('classSel').onchange=function(){clsId=this.value;render();};
  }
  function questions(){return T.getQB().questions.filter(function(q){return q.classId===clsId;});}
  function papers(){return T.getPapers().filter(function(p){return p.classId===clsId;});}

  function render(){
    if(tab==='q')renderQ();else renderP();
  }
  function renderQ(){
    var list=questions();
    var paperMap={};papers().forEach(function(p){paperMap[p.id]=p.name;});
    $('content').innerHTML='<div class="filters">'+
      '<input class="input" id="qSearch" placeholder="搜索题干/答案">'+
      '<select class="input" id="qType"><option value="">全部题型</option>'+Object.keys(TYPE).map(function(k){return '<option value="'+k+'">'+TYPE[k]+'</option>';}).join('')+'</select>'+
      '<select class="input" id="qPaper"><option value="">全部试卷</option>'+papers().map(function(p){return '<option value="'+p.id+'">'+esc(p.name)+'</option>';}).join('')+'</select>'+
      '<span class="grow"></span><span class="chip">共 '+list.length+' 题</span></div>'+
      (list.length?'<table><thead><tr><th>题干</th><th>题型</th><th>知识点</th><th>难度</th><th>分值</th><th>所属试卷</th><th>操作</th></tr></thead><tbody id="qBody">'+
      list.map(function(q){
        return '<tr><td style="max-width:360px"><div class="name" style="white-space:normal">'+esc(q.stem)+'</div><div class="sub">答案：'+esc(q.answer||'—')+'</div></td>'+
          '<td>'+TYPE[q.type]+'</td><td>'+esc(q.point||'—')+'</td><td><span class="chip '+(q.difficulty==='hard'?'red':q.difficulty==='easy'?'green':'')+'">'+(DIFF[q.difficulty]||'中等')+'</span></td>'+
          '<td>'+q.score+'</td><td>'+esc(paperMap[q.paper]||'—')+'</td>'+
          '<td><div class="op"><a data-edit="'+q.id+'">编辑</a><span class="danger" data-del="'+q.id+'">删除</span></div></td></tr>';
      }).join('')+'</tbody></table>':'<div class="empty">暂无题目<br>点击「添加题目」或「上传试卷」开始</div>');
    function filter(){
      var kw=($('qSearch').value||'').toLowerCase(),t=$('qType').value,p=$('qPaper').value;
      Array.prototype.forEach.call(document.querySelectorAll('#qBody tr'),function(tr){
        var ok=tr.textContent.toLowerCase().indexOf(kw)>=0&&(!t||tr.children[1].textContent===TYPE[t])&&(!p||paperMapOf(tr)===p);
        tr.style.display=ok?'':'none';
      });
      function paperMapOf(tr){var txt=tr.children[5].textContent.trim();var f=papers().filter(function(x){return x.name===txt;})[0];return f?f.id:'';}
    }
    if($('qSearch')){$('qSearch').oninput=filter;$('qType').onchange=filter;$('qPaper').onchange=filter;}
    bindQ();
  }
  function bindQ(){
    Array.prototype.forEach.call(document.querySelectorAll('[data-del]'),function(el){
      el.onclick=function(){
        if(!confirm('确定删除该题目？'))return;
        var qb=T.getQB();qb.questions=qb.questions.filter(function(x){return x.id!==el.getAttribute('data-del');});T.saveQB(qb);render();T.toast('已删除');
      };
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-edit]'),function(el){
      el.onclick=function(){questionForm(questions().filter(function(x){return x.id===el.getAttribute('data-edit');})[0]);};
    });
  }
  function questionForm(q){
    var ps=papers();
    T.modal(q?'编辑题目':'添加题目',
      '<div class="form-grid"><div class="form-row"><label>题型</label><select class="input" id="fType">'+
        Object.keys(TYPE).map(function(k){return '<option value="'+k+'"'+((q?q.type:'single')===k?' selected':'')+'>'+TYPE[k]+'</option>';}).join('')+'</select></div>'+
      '<div class="form-row"><label>知识点</label><input class="input" id="fPoint" value="'+esc(q?q.point:'')+'"></div></div>'+
      '<div class="form-row"><label>题干</label><textarea class="input" id="fStem">'+esc(q?q.stem:'')+'</textarea></div>'+
      '<div class="form-grid"><div class="form-row"><label>答案</label><input class="input" id="fAnswer" value="'+esc(q?q.answer:'')+'"></div>'+
      '<div class="form-row"><label>分值</label><input class="input" type="number" id="fScore" value="'+(q?q.score:5)+'"></div></div>'+
      '<div class="form-grid"><div class="form-row"><label>难度</label><select class="input" id="fDiff">'+
        Object.keys(DIFF).map(function(k){return '<option value="'+k+'"'+((q?q.difficulty:'medium')===k?' selected':'')+'>'+DIFF[k]+'</option>';}).join('')+'</select></div>'+
      '<div class="form-row"><label>所属试卷</label><select class="input" id="fPaper"><option value="">未分配</option>'+
        ps.map(function(p){return '<option value="'+p.id+'"'+((q&&q.paper===p.id)?' selected':'')+'>'+esc(p.name)+'</option>';}).join('')+'</select></div></div>'+
      '<div class="form-row"><label>解析</label><textarea class="input" id="fAna">'+esc(q?q.analysis:'')+'</textarea></div>',
      function(mask){
        var stem=mask.querySelector('#fStem').value.trim();
        if(!stem){T.toast('请填写题干');return false;}
        var qb=T.getQB();
        var obj=q||{id:T.uid('q'),classId:clsId,options:[]};
        obj.type=mask.querySelector('#fType').value;obj.point=mask.querySelector('#fPoint').value.trim();
        obj.stem=stem;obj.answer=mask.querySelector('#fAnswer').value.trim();
        obj.score=+mask.querySelector('#fScore').value||5;obj.difficulty=mask.querySelector('#fDiff').value;
        obj.paper=mask.querySelector('#fPaper').value;obj.analysis=mask.querySelector('#fAna').value.trim();
        if(q)qb.questions=qb.questions.map(function(x){return x.id===q.id?obj:x;});else qb.questions.push(obj);
        T.saveQB(qb);render();T.toast('已保存');
      });
  }

  function renderP(){
    var ps=papers(),qb=T.getQB();
    $('content').innerHTML=ps.length?ps.map(function(p){
      var qs=qb.questions.filter(function(q){return q.paper===p.id;});
      return '<div class="paper-card"><div class="hd"><b>'+esc(p.name)+'</b><span class="chip blue">'+qs.length+' 题</span>'+
        '<span class="chip">'+esc(p.date||'')+'</span><span class="spacer"></span>'+
        '<button class="btn btn-sm" data-rename="'+p.id+'">重命名</button><button class="btn btn-sm btn-danger" data-pdel="'+p.id+'">删除</button></div>'+
        '<div class="qs">'+(qs.length?qs.slice(0,6).map(function(q,i){return (i+1)+'. '+esc(q.stem.slice(0,50))+(q.stem.length>50?'…':'');}).join('<br>')+(qs.length>6?'<br>…':''):'暂无题目')+'</div></div>';
    }).join(''):'<div class="empty">暂无试卷<br>点击「上传试卷」创建一套试卷</div>';
    Array.prototype.forEach.call(document.querySelectorAll('[data-pdel]'),function(el){
      el.onclick=function(){
        if(!confirm('删除试卷？试卷内的题目也会一并删除。'))return;
        var id=el.getAttribute('data-pdel'),qb=T.getQB();
        qb.questions=qb.questions.filter(function(q){return q.paper!==id;});T.saveQB(qb);
        T.savePapers(T.getPapers().filter(function(p){return p.id!==id;}));render();T.toast('已删除');
      };
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-rename]'),function(el){
      el.onclick=function(){
        var p=papers().filter(function(x){return x.id===el.getAttribute('data-rename');})[0];
        T.modal('重命名试卷','<div class="form-row"><label>试卷名称</label><input class="input" id="fName" value="'+esc(p.name)+'"></div>',function(mask){
          var n=mask.querySelector('#fName').value.trim();if(!n){T.toast('请填写名称');return false;}
          T.savePapers(T.getPapers().map(function(x){return x.id===p.id?Object.assign({},x,{name:n}):x;}));render();T.toast('已保存');
        });
      };
    });
  }

  function uploadPaper(){
    if(!clsId){T.toast('请先创建班级');return;}
    T.modal('上传试卷',
      '<div class="form-row"><label>选择试卷文件（仅读取文件名，内容录入到本机）</label><input type="file" class="input" id="fFile"></div>'+
      '<div class="form-row"><label>试卷名称</label><input class="input" id="fName" placeholder="如：数据结构·期中测试"></div>'+
      '<div class="form-row"><label>批量录入题目（每行一题：题型|知识点|题干|答案，题型可选 single/multi/blank/judge）</label>'+
      '<textarea class="input" id="fQs" style="min-height:170px" placeholder="single|图|下列关于图的说法正确的是？|A\nblank|排序|稳定的排序算法是？|归并排序"></textarea></div>',
      function(mask){
        var file=mask.querySelector('#fFile').files[0];
        var name=mask.querySelector('#fName').value.trim()||(file?file.name.replace(/\.[^.]+$/,''):'');
        if(!name){T.toast('请填写试卷名称');return false;}
        var lines=mask.querySelector('#fQs').value.split(/\r?\n/).map(function(x){return x.trim();}).filter(Boolean);
        var pp={id:T.uid('pp'),classId:clsId,name:name,date:T.fmtDate(Date.now()),ids:[]};
        var qb=T.getQB(),newQs=[];
        lines.forEach(function(line){
          var p=line.split('|');if(p.length<3)return;
          var q={id:T.uid('q'),classId:clsId,paper:pp.id,type:TYPE[p[0]]?p[0]:'single',point:p[1].trim(),difficulty:'medium',score:5,
            stem:p[2].trim(),options:[],answer:(p[3]||'').trim(),analysis:''};
          newQs.push(q);pp.ids.push(q.id);
        });
        qb.questions=qb.questions.concat(newQs);T.saveQB(qb);
        var ps=T.getPapers();ps.push(pp);T.savePapers(ps);
        tab='p';updateTabs();render();T.toast('试卷已创建，含 '+newQs.length+' 道题');
      },'上传');
  }
  function updateTabs(){
    Array.prototype.forEach.call($('tabs').children,function(b){b.classList.toggle('active',b.getAttribute('data-t')===tab);});
  }

  $('btnAddQ').onclick=function(){if(!clsId){T.toast('请先创建班级');return;}questionForm();};
  $('btnUploadP').onclick=uploadPaper;
  $('btnPublish').onclick=function(){
    var n=T.publishToStudents();T.toast(n?('已发布 '+n+' 项内容到学生端'):'暂无可发布的内容');
  };
  Array.prototype.forEach.call($('tabs').children,function(b){
    b.onclick=function(){tab=b.getAttribute('data-t');updateTabs();render();};
  });

  initClass();render();
})();