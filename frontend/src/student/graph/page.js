(function(){
  function $(id){return document.getElementById(id);}
  function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function toast(msg){var t=$('toast');t.textContent=msg;t.classList.add('show');clearTimeout(t._t);t._t=setTimeout(function(){t.classList.remove('show');},2200);}
  var data=STU.loadKB(), courses=data.courses, chapters=data.chapters, cats=data.cats, mats=data.mats;
  var courseId='', kw='';
  var TMAP={outline:{n:'教学大纲',c:'#5b6470'},slides:{n:'课件',c:'#2563eb'},video:{n:'视频',c:'#a8672d'},exam:{n:'考试要求',c:'#7550a8'}};
  function count(point){return mats.filter(function(m){return m.cat===point;}).length;}
  function resOf(point){return mats.filter(function(m){return m.cat===point;});}
  function chsOf(co){return co?chapters.filter(function(c){return c.course===co;}):chapters;}
  function ptsOf(h){return cats.filter(function(p){return p.chapter===h&&(!kw||p.name.indexOf(kw)>=0);});}
  function coursePoints(){var ids=chsOf(courseId).map(function(c){return c.id;});return cats.filter(function(p){return ids.indexOf(p.chapter)>=0&&(!kw||p.name.indexOf(kw)>=0);});}
  function courseName(){if(!courseId)return '全部课程';var co=courses.filter(function(x){return x.id===courseId;})[0];return co?co.name:'';}
  function chapterName(id){var h=chapters.filter(function(x){return x.id===id;})[0];return h?h.name:'—';}

  function renderCourseSel(){
    $('courseSel').innerHTML='<option value=""'+(!courseId?' selected':'')+'>全部课程</option>'+
      courses.map(function(c){return '<option value="'+c.id+'"'+(c.id===courseId?' selected':'')+'>'+esc(c.name)+'</option>';}).join('');
  }

  /* 简单三层：课程在上、章节居中、知识点在下，直线连接 */
  var EDGES=[];
  function layout(){
    var nodes=[];EDGES=[];
    var cs=courses.filter(function(co){return !courseId||co.id===courseId;});
    var groups=cs.map(function(co){
      return {co:co,chs:chsOf(co.id).map(function(h){return {h:h,pts:ptsOf(h.id)};}).filter(function(g){return !kw||g.pts.length;})};
    });
    var total=groups.reduce(function(n,g){return n+Math.max(1,g.chs.length);},0)||1;
    var step=640/total,slot=0;
    groups.forEach(function(g){
      var xs=[],span=Math.max(1,g.chs.length);
      for(var i=0;i<span;i++)xs.push(60+(slot+i+0.5)*step);
      slot+=span;
      var coX=xs.reduce(function(a,b){return a+b;},0)/xs.length;
      nodes.push({id:g.co.id,name:g.co.name,type:'course',x:coX,y:80});
      g.chs.forEach(function(c,i){
        var hx=xs[i];
        nodes.push({id:c.h.id,name:c.h.name,type:'chapter',x:hx,y:230});
        EDGES.push([g.co.id,c.h.id]);
        c.pts.forEach(function(p,j){
          var px=hx+(j-(c.pts.length-1)/2)*30;
          nodes.push({id:p.id,name:p.name,type:'point',x:px,y:380,cnt:count(p.id),chapter:c.h.id});
          EDGES.push([c.h.id,p.id]);
        });
      });
    });
    return {nodes:nodes,edges:EDGES};
  }

  var scale=1, tx=0, ty=0, selected=null, points=[];
  function renderGraph(){
    var g=layout();
    points=g.nodes;
    var map={};points.forEach(function(p){map[p.id]=p;});
    var svg=$('graphSvg');
    var html='<g transform="translate('+tx+','+ty+') scale('+scale+')">';
    EDGES.forEach(function(e){
      var a=map[e[0]],b=map[e[1]];if(!a||!b)return;
      html+='<path d="M'+a.x.toFixed(1)+','+a.y.toFixed(1)+' L'+b.x.toFixed(1)+','+b.y.toFixed(1)+'" fill="none" stroke="#cbd5e1" stroke-width="1"/>';
    });
    points.forEach(function(p){
      var isOn=selected===p.id;
      var fill=p.type==='course'?'#eef2f7':'#fff';
      var stroke=p.type==='point'?'#cbd5e1':'#94a3b8';
      var r=p.type==='course'?28:p.type==='chapter'?22:16;
      var label=p.name;
      html+='<g class="g-node'+(isOn?' on':'')+'" data-id="'+p.id+'" transform="translate('+p.x.toFixed(1)+','+p.y.toFixed(1)+')">'+
        '<circle r="'+r+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+(isOn?2.2:1.2)+'"/>'+
        '<text y="'+ (r+16) +'" text-anchor="middle" font-size="11" fill="#475569">'+esc(label)+'</text>'+
        '<title>'+esc(p.name)+'</title></g>';
    });
    html+='</g>';svg.innerHTML=html;
    $('graphBadge').textContent=chsOf(courseId).length+' 个章节 · '+coursePoints().length+' 个知识点 · '+EDGES.length+' 条关联';
  }
  function renderPoints(){
    var html='';
    chsOf(courseId).forEach(function(h){
      var ps=ptsOf(h.id);
      if(!ps.length)return;
      html+='<div class="ptgroup" data-id="'+h.id+'">'+esc(h.name)+'</div>';
      ps.forEach(function(c){
        html+='<div class="point'+(selected===c.id?' active':'')+'" data-id="'+c.id+'"><i style="background:#0d9488"></i><span class="t">'+esc(c.name)+'</span><span class="n">'+count(c.id)+'</span></div>';
      });
    });
    $('pointList').innerHTML=html||'<div class="detail-empty">没有匹配的知识点</div>';
  }
  function renderStats(){
    var ps=coursePoints(),ids=ps.map(function(p){return p.id;});
    var total=mats.filter(function(m){return ids.indexOf(m.cat)>=0;}).length;
    var cards=[['课程',courses.length],['章节',chsOf(courseId).length],['知识点',ps.length],['关联资料',total]];
    $('statCards').innerHTML=cards.map(function(x){return '<div class="stat-card"><div class="num">'+x[1]+'</div><div class="lbl">'+x[0]+'</div></div>';}).join('');
  }
  function barsHtml(rows,total,color){
    if(!rows.length)return '<div class="detail-empty" style="padding:18px 0">暂无统计数据</div>';
    return rows.map(function(r){
      var pct=total?Math.round(r.n/total*100):0;
      return '<div class="topq-row"><div class="q"><span>'+esc(r.name)+'</span><b>'+r.n+' · '+pct+'%</b></div>'+
        '<div class="track"><i style="width:'+Math.max(3,pct)+'%;background:'+(r.color||color)+'"></i></div></div>';
    }).join('');
  }
  function renderCharts(){
    var ps=coursePoints(),total=ps.length||1;
    var hs=chsOf(courseId).map(function(h){return {name:h.name,n:ptsOf(h.id).length};});
    $('chapterBars').innerHTML=barsHtml(hs,total,'#2563eb');
    var ids=ps.map(function(p){return p.id;}),by={};
    mats.forEach(function(m){if(ids.indexOf(m.cat)>=0)by[m.type]=(by[m.type]||0)+1;});
    var tTotal=Object.keys(by).reduce(function(s,k){return s+by[k];},0)||1;
    var types=Object.keys(TMAP).map(function(k){return {name:TMAP[k].n,n:by[k]||0,color:TMAP[k].c};});
    $('typeBars').innerHTML=barsHtml(types,tTotal,'#2563eb');
  }
  function renderDetailTable(){
    $('detailBody').innerHTML=coursePoints().map(function(c){
      var r=resOf(c.id),types=[];
      r.forEach(function(x){var t=TMAP[x.type];if(t&&types.indexOf(t.n)<0)types.push(t.n);});
      return '<tr><td class="name">'+esc(c.name)+'</td><td style="color:var(--muted)">'+esc(chapterName(c.chapter))+'</td>'+
        '<td>'+r.length+' 份</td><td style="color:var(--muted);font-size:13px">'+esc(types.join('、')||'—')+'</td>'+
        '<td><span class="op" data-locate="'+c.id+'">定位节点</span></td></tr>';
    }).join('')||'<tr><td colspan="5" style="text-align:center;color:var(--muted);padding:28px">当前课程暂无知识点，请先在「知识库管理」页添加课程、章节与知识点</td></tr>';
  }
  function renderDetail(){
    var node=points.filter(function(x){return x.id===selected;})[0];
    if(!node){$('graphDetail').innerHTML='<div class="detail-empty">点击图谱中的节点<br>查看课程 / 章节 / 知识点详情</div>';return;}
    if(node.type==='course'){
      var hs=chsOf(node.id),ps=coursePoints();
      $('graphDetail').innerHTML='<div class="gd-name">'+esc(node.name)+'</div><span class="gd-badge plain">课程</span>'+
        '<div class="gd-desc">本课程下共 '+hs.length+' 个章节、'+ps.length+' 个知识点，点击章节可查看其知识点。</div>'+
        '<div class="gd-stat"><span>章节数</span><b>'+hs.length+'</b></div>'+
        '<div class="gd-res"><div style="font-size:12px;color:var(--muted);margin-bottom:4px">章节列表</div>'+
        (hs.length?hs.slice(0,10).map(function(h){return '<div class="gd-stat"><span data-goto="'+h.id+'" style="cursor:pointer;color:var(--brand)">'+esc(h.name)+'</span><b>'+ptsOf(h.id).length+' 个知识点</b></div>';}).join(''):'<div style="font-size:12px;color:var(--muted)">暂无章节</div>')+'</div>';
      bindGoto();return;
    }
    if(node.type==='chapter'){
      var ps2=ptsOf(node.id);
      $('graphDetail').innerHTML='<div class="gd-name">'+esc(node.name)+'</div><span class="gd-badge plain">章节 · '+esc(courseName())+'</span>'+
        '<div class="gd-desc">本章节包含 '+ps2.length+' 个知识点，点击知识点可在知识库中查看对应资料。</div>'+
        '<div class="gd-res"><div style="font-size:12px;color:var(--muted);margin-bottom:4px">知识点列表</div>'+
        (ps2.length?ps2.map(function(p){return '<div class="gd-stat"><span data-goto="'+p.id+'" style="cursor:pointer;color:var(--brand)"><i style="display:inline-block;width:7px;height:7px;border-radius:50%;background:#2563eb;margin-right:7px"></i>'+esc(p.name)+'</span><b>'+count(p.id)+' 份</b></div>';}).join(''):'<div style="font-size:12px;color:var(--muted)">暂无知识点</div>')+'</div>';
      bindGoto();return;
    }
    var c=node,r=resOf(c.id);
    var types={};r.forEach(function(x){types[x.type]=(types[x.type]||0)+1;});
    var typeHtml=Object.keys(types).map(function(k){
      var t=TMAP[k]||{n:k,c:'#81858c'};
      return '<div class="gd-stat"><span>'+t.n+'</span><b>'+types[k]+' 份</b></div>';
    }).join('');
    $('graphDetail').innerHTML=
      '<div class="gd-name">'+esc(c.name)+'</div><span class="gd-badge plain">知识点</span>'+
      '<div class="gd-desc">所属课程：'+esc(courseName())+'<br>所属章节：'+esc(chapterName(c.chapter))+'<br>该知识点已归档 '+r.length+' 份教学资料，可在知识库中维护对应资料。</div>'+
      '<div class="gd-stat"><span>关联资料</span><b>'+r.length+' 份</b></div>'+typeHtml+
      '<div class="gd-res"><div style="font-size:12px;color:var(--muted);margin-bottom:4px">资料列表</div>'+
      (r.length?r.slice(0,6).map(function(x){return '<a href="knowledge.html?cat='+c.id+'">· '+esc(x.name||'未命名资料')+'</a>';}).join(''):'<div style="font-size:12px;color:var(--muted)">暂无归档资料</div>')+'</div>';
  }
  function bindGoto(){
    Array.prototype.forEach.call($('graphDetail').querySelectorAll('[data-goto]'),function(el){
      el.onclick=function(){select(el.getAttribute('data-goto'));};
    });
  }
  function renderAll(){renderCourseSel();renderGraph();renderPoints();renderStats();renderCharts();renderDetailTable();renderDetail();}

  /* 交互 */
  function select(id){selected=id;renderAll();}
  $('pointList').addEventListener('click',function(e){
    var p=e.target.closest('[data-id]');if(p)select(p.dataset.id);
  });
  $('detailBody').addEventListener('click',function(e){
    var b=e.target.closest('[data-locate]');if(!b)return;
    kw='';$('pointKw').value='';select(b.dataset.locate);
    $('graphSvg').scrollIntoView({behavior:'smooth',block:'center'});
  });
  $('graphSvg').addEventListener('click',function(e){
    var g=e.target.closest('[data-id]');if(g)select(g.dataset.id);
  });
  /* 悬停显示简要信息 */
  $('graphSvg').addEventListener('mousemove',function(e){
    var g=e.target.closest('[data-id]');$('graphSvg').style.cursor=g?'pointer':'grab';
  });
  $('pointKw').addEventListener('input',function(){kw=this.value.trim();selected=null;renderAll();});
  $('courseSel').addEventListener('change',function(){courseId=this.value||'';selected=null;renderAll();});
  $('btnGen').addEventListener('click',function(){
    data=STU.loadKB();courses=data.courses;chapters=data.chapters;cats=data.cats;mats=data.mats;
    if(courseId&&!courses.some(function(c){return c.id===courseId;}))courseId='';
    kw='';$('pointKw').value='';selected=null;scale=1;tx=0;ty=0;
    renderAll();toast('图谱已根据知识库资料重新生成');
  });
  /* 画布平移与缩放 */
  var drag=null;
  $('graphSvg').addEventListener('mousedown',function(e){drag={x:e.clientX,y:e.clientY,tx:tx,ty:ty};});
  window.addEventListener('mousemove',function(e){
    if(!drag)return;
    tx=drag.tx+(e.clientX-drag.x);ty=drag.ty+(e.clientY-drag.y);
    var g=$('graphSvg').querySelector('g');if(g)g.setAttribute('transform','translate('+tx+','+ty+') scale('+scale+')');
  });
  window.addEventListener('mouseup',function(){drag=null;});
  $('graphSvg').addEventListener('wheel',function(e){
    e.preventDefault();scale=Math.max(.5,Math.min(2,scale+(e.deltaY>0?-.1:.1)));
    var g=$('graphSvg').querySelector('g');if(g)g.setAttribute('transform','translate('+tx+','+ty+') scale('+scale+')');
  },{passive:false});

  var qs=new RegExp('(?:\\?|&)cat=([^&]*)').exec(location.search);
  if(qs){
    var target=decodeURIComponent(qs[1]);
    var h=STU.chapterOfPoint(target,data)||chapters.filter(function(x){return x.id===target;})[0];
    if(h)courseId=h.course;
    else if(courses.some(function(x){return x.id===target;}))courseId=target;
    selected=target;
  }
  renderAll();
})();