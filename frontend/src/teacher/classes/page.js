(function(){
  var T=window.T,$=T.$,esc=T.esc;
  if(!T.requireLogin())return;
  T.mountTopbar('classes.html');
  var current=null;

  function classStats(c){
    var rs=T.getRecords().filter(function(r){return r.classId===c.id;});
    var st=T.computeStats(rs);
    return {tests:rs.length,avg:st.avg};
  }

  function renderList(){
    var cs=T.getClasses();
    if(!cs.length){$('clsList').innerHTML='<div class="empty" style="padding:22px 12px">暂无班级<br>点击右上角「新建班级」开始</div>';return;}
    if(!current||!cs.some(function(c){return c.id===current;}))current=cs[0].id;
    $('clsList').innerHTML=cs.map(function(c){
      var s=classStats(c);
      return '<div class="cls-item'+(c.id===current?' active':'')+'" data-id="'+c.id+'">'+
        '<b>'+esc(c.name)+'</b><span>'+esc(c.desc||'未填写描述')+'</span>'+
        '<div class="nums"><span>学生 <b>'+(c.students||[]).length+'</b></span><span>测试 <b>'+s.tests+'</b></span><span>均分 <b>'+s.avg+'%</b></span></div>'+
        '</div>';
    }).join('');
    Array.prototype.forEach.call(document.querySelectorAll('.cls-item'),function(el){
      el.onclick=function(){current=el.getAttribute('data-id');renderList();renderDetail();};
    });
  }

  function renderDetail(){
    var c=T.getClass(current);
    if(!c){$('detail').innerHTML='<div class="empty">请先在左侧新建或选择一个班级</div>';return;}
    var students=c.students||[],recs=T.getRecords();
    var rows=students.map(function(s){
      var sr=recs.filter(function(r){return r.studentId===s.id;});
      var st=T.computeStats(sr);
      return '<tr><td><div class="name">'+esc(s.name)+'</div><div class="sub">'+esc(s.no||'无学号')+'</div></td>'+
        '<td style="color:var(--muted)">'+esc(s.email||'—')+'</td>'+
        '<td>'+sr.length+'</td><td>'+(sr.length?st.avg+'%':'—')+'</td>'+
        '<td><span class="chip '+(st.avg>=80?'green':st.avg>=60?'amber':st.avg?'red':'')+'">'+(st.avg>=80?'优秀':st.avg>=60?'良好':st.avg?'需加强':'暂无数据')+'</span></td>'+
        '<td><div class="op"><a data-edit="'+s.id+'">编辑</a><span class="danger" data-del="'+s.id+'">删除</span></div></td></tr>';
    }).join('');

    $('detail').innerHTML=
      '<div class="hd"><h2>'+esc(c.name)+'</h2><span class="sub">'+esc(c.desc||'')+'</span><span class="spacer"></span>'+
      '<button class="btn btn-sm" id="btnEditClass">编辑班级</button><button class="btn btn-sm btn-danger" id="btnDelClass">删除班级</button></div>'+
      '<div class="searchbar"><button class="btn btn-primary btn-sm" id="btnAddStu">+ 添加学生</button>'+
      '<button class="btn btn-sm" id="btnBatchStu">批量添加</button>'+
      '<button class="btn btn-sm" id="btnPublishData">发布资料到学生端</button>'+
      '<button class="btn btn-sm" id="btnImportRec">导入学生端测试记录</button>'+
      '<span class="spacer"></span><input class="input" id="stuSearch" placeholder="搜索学生姓名/学号"></div>'+
      (students.length?'<table><thead><tr><th>姓名</th><th>邮箱</th><th>测试数</th><th>平均正确率</th><th>状态</th><th>操作</th></tr></thead><tbody id="stuBody">'+rows+'</tbody></table>':
        '<div class="empty">该班级暂无学生<br>点击「添加学生」或「批量添加」开始</div>');

    $('btnEditClass').onclick=function(){classForm(c);};
    $('btnDelClass').onclick=function(){
      if(!confirm('确定删除班级「'+c.name+'」？班级内学生和测试记录也会一并删除。'))return;
      T.saveClasses(T.getClasses().filter(function(x){return x.id!==c.id;}));
      T.saveRecords(T.getRecords().filter(function(r){return r.classId!==c.id;}));
      current=null;renderList();renderDetail();T.toast('班级已删除');
    };
    if($('btnAddStu'))$('btnAddStu').onclick=function(){studentForm(c);};
    if($('btnBatchStu'))$('btnBatchStu').onclick=function(){batchForm(c);};
    if($('btnPublishData'))$('btnPublishData').onclick=function(){
      var n=T.publishToStudents();T.toast(n?('已发布 '+n+' 项内容到学生端'):'暂无可发布的内容');
    };
    if($('btnImportRec'))$('btnImportRec').onclick=function(){
      var unassigned=T.getRecords().filter(function(r){return r.classId===c.id&&!r.studentId;}).length;
      T.modal('导入学生端测试记录',
        '<div class="form-row"><label>学生端记录不含学生身份，请选择这些记录归属的学生</label>'+
        '<select class="input" id="fStu"><option value="">暂不分配（仅班级分析可见）</option>'+
        students.map(function(s){return '<option value="'+s.id+'">'+esc(s.name)+'</option>';}).join('')+'</select></div>'+
        '<div style="font-size:12px;color:var(--muted);line-height:1.8">新导入的记录将归属所选学生；当前班级还有 <b>'+unassigned+'</b> 条未分配记录，选择学生后可一并归属，便于统计该学生的作答情况。</div>',
        function(mask){
          var sid=mask.querySelector('#fStu').value;
          var n=T.importStudentRecords(c.id,sid);
          if(sid&&unassigned){
            var all=T.getRecords();
            all.forEach(function(r){if(r.classId===c.id&&!r.studentId)r.studentId=sid;});
            T.saveRecords(all);
          }
          T.toast('已导入 '+n+' 条记录'+(sid?'并归属到所选学生':''));
          renderList();renderDetail();
        },'导入');
    };
    if($('stuSearch'))$('stuSearch').oninput=function(){
      var q=this.value.trim().toLowerCase();
      Array.prototype.forEach.call(document.querySelectorAll('#stuBody tr'),function(tr){
        tr.style.display=tr.textContent.toLowerCase().indexOf(q)>=0?'':'none';
      });
    };
    Array.prototype.forEach.call(document.querySelectorAll('[data-edit]'),function(el){
      el.onclick=function(){studentForm(c,c.students.filter(function(s){return s.id===el.getAttribute('data-edit');})[0]);};
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-del]'),function(el){
      el.onclick=function(){
        var id=el.getAttribute('data-del');
        if(!confirm('确定删除该学生？'))return;
        c.students=c.students.filter(function(s){return s.id!==id;});
        T.saveClasses(T.getClasses().map(function(x){return x.id===c.id?c:x;}));
        T.saveRecords(T.getRecords().filter(function(r){return r.studentId!==id;}));
        renderList();renderDetail();T.toast('学生已删除');
      };
    });
  }

  function classForm(c){
    T.modal(c?'编辑班级':'新建班级',
      '<div class="form-row"><label>班级名称</label><input class="input" id="fName" value="'+esc(c?c.name:'')+'" placeholder="如：2023 级计算机 1 班"></div>'+
      '<div class="form-row"><label>班级描述</label><input class="input" id="fDesc" value="'+esc(c?c.desc:'')+'" placeholder="如：数据结构课程 · 秋季学期"></div>',
      function(mask){
        var name=mask.querySelector('#fName').value.trim();
        if(!name){T.toast('请填写班级名称');return false;}
        var cs=T.getClasses();
        if(c){c.name=name;c.desc=mask.querySelector('#fDesc').value.trim();T.saveClasses(cs.map(function(x){return x.id===c.id?c:x;}));}
        else{cs.push({id:T.uid('cls'),name:name,desc:mask.querySelector('#fDesc').value.trim(),createdAt:Date.now(),students:[]});T.saveClasses(cs);current=null;}
        renderList();renderDetail();T.toast('已保存');
      });
  }

  function studentForm(c,s){
    T.modal(s?'编辑学生':'添加学生',
      '<div class="form-grid"><div class="form-row"><label>姓名</label><input class="input" id="fName" value="'+esc(s?s.name:'')+'"></div>'+
      '<div class="form-row"><label>学号</label><input class="input" id="fNo" value="'+esc(s?s.no:'')+'"></div></div>'+
      '<div class="form-row"><label>邮箱</label><input class="input" id="fEmail" value="'+esc(s?s.email:'')+'"></div>',
      function(mask){
        var name=mask.querySelector('#fName').value.trim();
        if(!name){T.toast('请填写姓名');return false;}
        var obj={id:s?s.id:T.uid('stu'),name:name,no:mask.querySelector('#fNo').value.trim(),email:mask.querySelector('#fEmail').value.trim()};
        if(s)c.students=c.students.map(function(x){return x.id===s.id?obj:x;});else c.students.push(obj);
        T.saveClasses(T.getClasses().map(function(x){return x.id===c.id?c:x;}));
        renderList();renderDetail();T.toast('已保存');
      });
  }

  function batchForm(c){
    T.modal('批量添加学生',
      '<div class="form-row"><label>每行一名学生，支持「姓名, 学号, 邮箱」或仅姓名</label>'+
      '<textarea class="input" id="fBatch" style="min-height:160px" placeholder="张建国, 20231001, zhang@demo.cn\n李秀英, 20231002"></textarea></div>',
      function(mask){
        var lines=mask.querySelector('#fBatch').value.split(/\r?\n/).map(function(x){return x.trim();}).filter(Boolean);
        if(!lines.length){T.toast('请输入学生名单');return false;}
        lines.forEach(function(line){
          var p=line.split(/[,，\s]+/);
          c.students.push({id:T.uid('stu'),name:p[0],no:p[1]||'',email:p[2]||''});
        });
        T.saveClasses(T.getClasses().map(function(x){return x.id===c.id?c:x;}));
        renderList();renderDetail();T.toast('已添加 '+lines.length+' 名学生');
      },'添加');
  }

  $('btnNewClass').onclick=function(){classForm();};

  if(!T.getClasses().length){current=null;}
  renderList();renderDetail();
})();