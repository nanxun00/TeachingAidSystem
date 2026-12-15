(function(){
  var RKEY='edu_exam_records_v1';
  function $(id){return document.getElementById(id);}
  function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function qs(name){var m=new RegExp('(?:\\?|&)'+name+'=([^&]*)').exec(location.search);return m?decodeURIComponent(m[1]):'';}
  function load(k,d){try{return JSON.parse(localStorage.getItem(k))||d;}catch(e){return d;}}
  function fmtTime(sec){sec=Math.round(sec||0);var m=Math.floor(sec/60),s=sec%60;return (m?m+' 分 ':'')+s+' 秒';}
  function fmtDate(ts){var d=new Date(ts);return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')+' '+String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0');}
  var TYPES={single:'单选题',multi:'多选题',blank:'填空题',judge:'判断题'};
  var rec=load(RKEY,[]).filter(function(r){return r.id===qs('id');})[0];
  if(!rec){$('notFound').hidden=false;}else{
    $('main').hidden=false;
    $('subTitle').textContent=rec.paperName+' · '+fmtDate(rec.ts);
    $('scoreNum').textContent=rec.score;$('totalNum').textContent=rec.total;
    $('accNum').textContent=(rec.accuracy||0)+'%';
    $('rightNum').textContent=rec.correctCount+' / '+rec.objCount;
    $('timeNum').textContent=fmtTime(rec.duration);
    var R=78,C=2*Math.PI*R,pct=Math.max(0,Math.min(100,rec.accuracy||0)),len=C*pct/100;
    $('ring').insertAdjacentHTML('afterbegin','<svg viewBox="0 0 170 170"><circle cx="85" cy="85" r="'+R+'" fill="none" stroke="#eef0f3" stroke-width="13"/><circle cx="85" cy="85" r="'+R+'" fill="none" stroke="'+(pct>=80?'#1a9e55':pct>=60?'#b4793a':'#d33')+'" stroke-width="13" stroke-linecap="round" stroke-dasharray="'+len.toFixed(1)+' '+(C-len).toFixed(1)+'"/></svg>');

    function ansText(s){return String(s==null||s===''?'未作答':s);}
    $('qList').innerHTML=(rec.items||[]).map(function(x,i){
      var cls=x.correct?'right':'wrong';
      var tag=x.correct?'<span class="result-tag ok">正确</span>':'<span class="result-tag no">'+(x.studentAnswer?'错误':'未作答')+'</span>';
      return '<div class="qcard '+cls+'"><div class="qc-head"><span>第 '+(i+1)+' 题</span><span class="tag">'+(TYPES[x.type]||x.type)+'</span>'+
        '<span>'+esc(x.point||'未分类')+'</span><span>'+(+x.score||0)+' 分</span><span>用时 '+fmtTime(x.time)+'</span>'+tag+'</div>'+
        '<div class="qstem">'+esc(x.stem)+'</div><div class="qans"><span><b>你的答案：</b><span class="'+(x.correct?'ok':'')+'">'+esc(ansText(x.studentAnswer))+'</span></span>'+
        '<span><b>正确答案：</b><span class="ok">'+esc(ansText(x.correctAnswer))+'</span></span></div></div>';
    }).join('');

    var wrong={};
    (rec.items||[]).forEach(function(x){if(!x.correct){wrong[x.point]=(wrong[x.point]||0)+1;}});
    var keys=Object.keys(wrong).sort(function(a,b){return wrong[b]-wrong[a];});
    if(keys.length){$('weakSection').hidden=false;
      $('weakList').innerHTML=keys.map(function(k){return '<div class="weak-row"><span>'+esc(k)+'</span><b>错 '+wrong[k]+' 题</b></div>';}).join('');}
  }
})();