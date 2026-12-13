(function(){
  var A=window.ADM,$=A.$,esc=A.esc;
  if(!A.requireLogin())return;
  A.mountShell('analysis.html','分析页');

  function lineSvg(color,dash){var pts=[];for(var i=0;i<12;i++)pts.push(20+Math.random()*55);var w=160,ht=46,step=w/11;
    var d=pts.map(function(v,i){return (i?'L':'M')+(i*step)+','+(ht-v*0.55);}).join(' ');
    return '<svg viewBox="0 0 '+w+' '+ht+'" preserveAspectRatio="none" style="width:100%;height:100%"><path d="'+d+'" fill="none" stroke="'+color+'" stroke-width="2"'+(dash?' stroke-dasharray="4 3"':'')+'/></svg>';}
  function donut(items){var colors=['#8D4EDA','#00B2FF','#86DF6C','#ff7d00'];var total=items.reduce(function(s,x){return s+x.v;},0),acc=0;
    var stops=items.map(function(x,i){var a=acc/total*100;acc+=x.v;var b=acc/total*100;return colors[i%colors.length]+' '+a+'% '+b+'%';}).join(',');
    return '<div class="pie-wrap"><div style="width:120px;height:120px;border-radius:50%;background:conic-gradient('+stops+');position:relative;flex:0 0 120px">'+
      '<div style="position:absolute;inset:26px;background:#fff;border-radius:50%"></div></div>'+
      '<div class="legend-col">'+items.map(function(x,i){return '<span><i style="background:'+colors[i%colors.length]+'"></i>'+esc(x.n)+' '+x.v+'%</span>';}).join('')+'</div></div>';}
  function mapBars(){var data=[['广东',18420],['北京',12680],['浙江',9870],['江苏',8560],['上海',7420],['四川',6180],['山东',5340]];
    var max=data[0][1];
    return data.map(function(d){return '<div class="progress-row"><span class="n" style="width:56px">'+d[0]+'</span><span class="t"><i style="width:'+Math.round(d[1]/max*100)+'%"></i></span><span class="v">'+d[1].toLocaleString()+'</span></div>';}).join('');}
  function timeBars(){var vals=[];for(var i=0;i<48;i++)vals.push(8+Math.round(Math.abs(Math.sin(i/5))*40+Math.random()*12));
    var max=Math.max.apply(null,vals);
    return {bars:vals.map(function(v){return '<div class="bar" style="height:'+Math.round(v/max*100)+'%"></div>';}).join(''),
      xs:'<span>00:00</span><span>04:00</span><span>08:00</span><span>12:00</span><span>16:00</span><span>20:00</span><span>23:00</span>'};
  }

  var h='';
  // 数据总览
  h+='<div class="card"><div class="card-hd"><h2>数据总览</h2></div><div class="card-bd"><div class="grid g4">'+
    '<div class="stat-card blue"><div><div class="st">访问次数</div><div class="sv">128,436</div></div><div class="sd">今日 <span class="up">2,318 ↑</span>　同比 <span class="up">12.5%</span></div><div class="ov"><div class="chart">'+lineSvg('#246EFF')+'</div></div></div>'+
    '<div class="stat-card blue"><div><div class="st">独立IP</div><div class="sv">28,094</div></div><div class="sd">今日 <span class="up">684 ↑</span>　同比 <span class="up">8.2%</span></div><div class="ov"><div class="chart">'+lineSvg('#246EFF')+'</div></div></div>'+
    '<div class="stat-card blue"><div><div class="st">统计示例</div><div class="sv">88,888</div></div><div class="sd">较昨日 <span class="up">88.8% ↑</span></div><div class="ov"><div class="chart">'+lineSvg('#246EFF',true)+'</div></div></div>'+
    '<div class="stat-card purple"><div><div class="st">统计示例</div><div class="sv">88,888</div></div><div class="sd">较昨日 <span class="up">88.8% ↑</span></div><div class="ov"><div class="chart">'+donut([{n:'示例1',v:30},{n:'示例2',v:20},{n:'示例3',v:10}])+'</div></div></div>'+
    '</div></div></div>';

  // 地理位置 + 终端/浏览器
  h+='<div class="grid" style="grid-template-columns:3fr 1fr;margin-top:14px;align-items:stretch">';
  h+='<div class="card"><div class="card-hd"><h2>地理位置</h2><span class="radio-tip">中国</span></div><div class="card-bd"><div class="geo-top"><span>访客地域分布 Top7</span><span>共 128,436 次访问</span></div>'+mapBars()+'</div></div>';
  h+='<div class="gap-sm"><div class="card"><div class="card-hd"><h2>终端</h2></div><div class="card-bd">'+donut([{n:'桌面端',v:61},{n:'移动端',v:28},{n:'平板',v:11}])+'</div></div>'+
    '<div class="card"><div class="card-hd"><h2>浏览器</h2></div><div class="card-bd">'+donut([{n:'Chrome',v:52},{n:'Edge',v:22},{n:'Safari',v:14},{n:'其他',v:12}])+'</div></div></div>';
  h+='</div>';

  // 访问时段分析（不含热门模块）
  var tb=timeBars();
  h+='<div class="card" style="margin-top:14px"><div class="card-hd"><h2>访问时段分析</h2></div><div class="card-bd">'+
    '<div class="timeline">'+tb.bars+'</div><div class="timeline-x">'+tb.xs+'</div>'+
    '<div class="zoom"><div class="zh" style="left:0"></div><div class="zh" style="right:0"></div></div></div></div>';

  $('content').innerHTML=h;
})();