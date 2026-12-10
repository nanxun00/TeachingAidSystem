(function(){
  var PKEY='edu_papers_v1', QKEY='edu_qb_v1', RKEY='edu_exam_records_v1';
  function $(id){return document.getElementById(id);}
  function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function load(k,d){try{return JSON.parse(localStorage.getItem(k))||d;}catch(e){return d;}}
  function uid(){return 'r'+Date.now().toString(36)+Math.random().toString(36).slice(2,5);}
  function qs(name){var m=new RegExp('(?:\\?|&)'+name+'=([^&]*)').exec(location.search);return m?decodeURIComponent(m[1]):'';}
  var TYPES={single:'单选题',multi:'多选题',blank:'填空题',judge:'判断题'};
  var paperId=qs('paper'), papers=load(PKEY,[]), allQ=(load(QKEY,{}).questions||[]).filter(function(q){return q.type!=='short';});
  var paper=papers.filter(function(p){return p.id===paperId;})[0];
  var ids=paper?(paper.ids||[]).filter(function(id){return allQ.some(function(q){return q.id===id;});}):[];
  var questions=ids.map(function(id){return allQ.filter(function(q){return q.id===id;})[0];});
  if(!paper||!questions.length){$('empty').hidden=false;}else{$('work').hidden=false;}

  var answers={}, marks={}, times={}, idx=0, startAt=Date.now(), lastSwitch=Date.now(), timer=null;
  function recordTime(){var q=questions[idx];if(q)times[q.id]=(times[q.id]||0)+(Date.now()-lastSwitch)/1000;lastSwitch=Date.now();}
  function fmt(ms){var s=Math.floor(ms/1000),h=Math.floor(s/3600),m=Math.floor(s%3600/60),ss=s%60;
    return String(h).padStart(2,'0')+':'+String(m).padStart(2,'0')+':'+String(ss).padStart(2,'0');}
  function tick(){$('timerText').textContent=fmt(Date.now()-startAt);}
  if(questions.length){tick();timer=setInterval(tick,1000);}

  $('paperName').textContent=paper?paper.name:'—';
  var total=questions.reduce(function(s,q){return s+(+q.score||0);},0);
  $('paperMeta').textContent=questions.length+' 道题 · '+total+' 分 · 全部自动阅卷';

  function renderCards(){
    $('cardGrid').innerHTML=questions.map(function(q,i){
      var done=answers[q.id]!=null&&String(answers[q.id]).length>0;
      return '<div class="card-num'+(done?' done':'')+(i===idx?' cur':'')+(marks[q.id]?' mark':'')+'" data-i="'+i+'" title="第 '+(i+1)+' 题">'+String(i+1).padStart(2,'0')+'</div>';
    }).join('');
  }
  function renderQ(){
    if(!questions.length)return;
    var q=questions[idx], n=idx+1;
    var head='<div class="qmeta"><span>第 '+n+' / '+questions.length+' 题</span><span class="tag">'+(TYPES[q.type]||q.type)+'</span>'+
      '<span class="tag diff-'+q.difficulty+'">'+({easy:'简单',medium:'中等',hard:'困难'}[q.difficulty]||'—')+'</span>'+
      '<span>'+esc(q.point||'未分类')+'</span><span>'+(+q.score||0)+' 分</span></div>';
    var body='';
    if(q.type==='single'||q.type==='judge'){
      var opts=q.options&&q.options.length?q.options:(q.type==='judge'?['A. 正确','B. 错误']:[]);
      body='<div class="opts">'+opts.map(function(o){
        var k=String(o).trim().charAt(0);
        return '<div class="opt'+(String(answers[q.id]||'')===k?' on':'')+'" data-k="'+esc(k)+'"><span class="k">'+esc(k)+'</span><span class="v">'+esc(String(o).replace(/^[A-Da-d][.．、:：]\s*/,''))+'</span></div>';
      }).join('')+'</div>';
    }else if(q.type==='multi'){
      var sel=String(answers[q.id]||'').split(',').filter(Boolean);
      body='<div class="opts">'+(q.options||[]).map(function(o){
        var k=String(o).trim().charAt(0);
        return '<div class="opt'+(sel.indexOf(k)>=0?' on':'')+'" data-k="'+esc(k)+'"><span class="k">'+esc(k)+'</span><span class="v">'+esc(String(o).replace(/^[A-Da-d][.．、:：]\s*/,''))+'</span></div>';
      }).join('')+'</div><div style="font-size:12px;color:var(--muted);margin-top:8px">可多选，再次点击取消</div>';
    }else if(q.type==='blank'){
      body='<input class="blank-answer" id="blankInput" placeholder="请输入答案" value="'+esc(answers[q.id]||'')+'">';
    }else{
      body='<input class="blank-answer" id="blankInput" placeholder="请输入答案" value="'+esc(answers[q.id]||'')+'">';
    }
    $('qwrap').innerHTML='<div class="qstem">'+n+'. '+esc(q.stem)+'</div>'+head+body;
    renderCards();
    $('markBtn').textContent=marks[q.id]?'取消标记':'标记本题';
    $('prevBtn').disabled=idx===0;
    var isLast=idx===questions.length-1;
    $('nextBtn').textContent=isLast?'交卷':'下一题';
    $('nextBtn').classList.toggle('btn-primary',isLast);
    $('nextBtn').classList.toggle('btn-ghost',!isLast);
  }
  function go(i){if(i<0||i>=questions.length)return;recordTime();idx=i;renderQ();}
  $('cardGrid').addEventListener('click',function(e){var b=e.target.closest('[data-i]');if(b)go(+b.dataset.i);});
  $('prevBtn').addEventListener('click',function(){go(idx-1);});
  $('nextBtn').addEventListener('click',function(){
    if(idx===questions.length-1){$('submitBtn').click();return;}
    go(idx+1);
  });
  $('qwrap').addEventListener('click',function(e){
    var q=questions[idx];if(!q)return;
    var o=e.target.closest('.opt');if(!o)return;
    var k=o.dataset.k;
    if(q.type==='multi'){
      var sel=String(answers[q.id]||'').split(',').filter(Boolean),p=sel.indexOf(k);
      if(p>=0)sel.splice(p,1);else sel.push(k);
      answers[q.id]=sel.sort().join(',');
    }else answers[q.id]=k;
    renderQ();
  });
  $('qwrap').addEventListener('input',function(e){
    var q=questions[idx];if(!q)return;
    if(e.target.id==='blankInput')answers[q.id]=e.target.value;
  });
  $('markBtn').addEventListener('click',function(){var q=questions[idx];if(!q)return;if(marks[q.id])delete marks[q.id];else marks[q.id]=1;renderQ();});

  function norm(s){return String(s==null?'':s).replace(/[\s，,、；;。]/g,'').toLowerCase();}
  function correctFor(q,ans){
    if(ans==null||ans==='')return false;
    if(q.type==='multi'){
      var a=norm(q.answer).split('').filter(function(c){return /[a-d]/.test(c);}).sort().join('');
      var b=norm(ans).split('').filter(function(c){return /[a-d]/.test(c);}).sort().join('');
      return a.length>0&&a===b;
    }
    if(q.type==='judge'){
      var yes=['正确','对','是','√','a','true'],no=['错误','错','否','×','b','false'];
      var aa=norm(q.answer),bb=norm(ans);
      if(yes.indexOf(aa)>=0&&yes.indexOf(bb)>=0)return true;
      if(no.indexOf(aa)>=0&&no.indexOf(bb)>=0)return true;
    }
    return norm(q.answer)===norm(ans);
  }
  $('submitBtn').addEventListener('click',function(){
    var answered=Object.keys(answers).filter(function(k){return String(answers[k]||'').length>0;}).length;
    if(answered<questions.length&&!confirm('还有 '+(questions.length-answered)+' 题未作答，确认交卷？'))return;
    recordTime();
    var totalTime=Object.keys(times).reduce(function(s,k){return s+times[k];},0);
    var items=questions.map(function(q){
      var c=correctFor(q,answers[q.id]);
      return {qid:q.id,type:q.type,stem:q.stem,point:q.point||'未分类',score:+q.score||0,
        studentAnswer:answers[q.id]||'',correctAnswer:q.answer||'',correct:c,
        time:Math.round(times[q.id]||0),subjective:false};
    });
    var obj=items;
    var right=obj.filter(function(x){return x.correct;}).length;
    var got=obj.filter(function(x){return x.correct;}).reduce(function(s,x){return s+x.score;},0);
    var objTotal=obj.reduce(function(s,x){return s+x.score;},0);
    var rec={id:uid(),paperId:paper.id,paperName:paper.name,ts:Date.now(),
      items:items,score:got,total:objTotal,correctCount:right,objCount:obj.length,
      accuracy:objTotal?Math.round(got/objTotal*100):0,duration:Math.round(totalTime)};
    try{var rs=load(RKEY,[]);rs.push(rec);localStorage.setItem(RKEY,JSON.stringify(rs));}catch(e){}
    if(timer)clearInterval(timer);
    location.href='test-result.html?id='+encodeURIComponent(rec.id);
  });
  if(questions.length)renderQ();
})();