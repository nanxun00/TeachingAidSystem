(function(){
  var AUTH='teacher_auth_v1',USERS='teacher_users_v1';
  function $(id){return document.getElementById(id);}
  var defaults=[{user:'teacher',pass:'teacher123',name:'张明'}];
  var users;
  try{users=JSON.parse(localStorage.getItem(USERS))||defaults;}catch(e){users=defaults;}

  var code='';
  var chars='ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  function drawCode(){
    code='';
    for(var i=0;i<4;i++)code+=chars.charAt(Math.floor(Math.random()*chars.length));
    var c=$('captcha'),ctx=c.getContext('2d'),w=c.width,h=c.height;
    ctx.fillStyle='#f7f9ff';ctx.fillRect(0,0,w,h);
    ctx.strokeStyle='rgba(37,99,235,.10)';
    for(var x=0;x<w;x+=16){ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,h);ctx.stroke();}
    for(var i=0;i<4;i++){
      ctx.strokeStyle='rgba(37,99,235,'+(0.18+Math.random()*0.22)+')';
      ctx.lineWidth=1;
      ctx.beginPath();ctx.moveTo(Math.random()*w,Math.random()*h);ctx.lineTo(Math.random()*w,Math.random()*h);ctx.stroke();
    }
    var colors=['#2563eb','#1e40af','#0e9f8a','#334155'];
    for(var i=0;i<4;i++){
      ctx.save();
      ctx.translate(16+i*23,27);
      ctx.rotate((Math.random()-0.5)*0.45);
      ctx.font='bold 21px Arial';
      ctx.fillStyle=colors[i];
      ctx.fillText(code.charAt(i),0,0);
      ctx.restore();
    }
    for(var i=0;i<22;i++){
      ctx.fillStyle='rgba(100,116,139,'+(0.12+Math.random()*0.2)+')';
      ctx.fillRect(Math.random()*w,Math.random()*h,1.6,1.6);
    }
  }
  drawCode();
  $('captcha').onclick=function(){drawCode();$('captchaInput').value='';$('err').textContent='';};

  $('fLogin').onsubmit=function(e){
    e.preventDefault();
    var u=$('user').value.trim(),p=$('pass').value,cv=$('captchaInput').value.trim().toUpperCase();
    if(!u||!p){$('err').textContent='请输入账号和密码';return;}
    if(!cv){$('err').textContent='请输入验证码';return;}
    if(cv!==code){$('err').textContent='验证码错误，请重新输入';drawCode();$('captchaInput').value='';return;}
    var found=null;
    for(var i=0;i<users.length;i++){if(users[i].user===u&&users[i].pass===p){found=users[i];break;}}
    if(!found){$('err').textContent='账号或密码错误，请重试';drawCode();$('captchaInput').value='';return;}
    $('err').textContent='';
    var data={user:found.user,name:found.name,ts:Date.now()};
    if($('remember').checked)localStorage.setItem(AUTH,JSON.stringify(data));
    else sessionStorage.setItem(AUTH,JSON.stringify(data));
    $('submit').disabled=true;$('submit').textContent='登录中…';
    setTimeout(function(){location.href='index.html';},350);
  };
})();