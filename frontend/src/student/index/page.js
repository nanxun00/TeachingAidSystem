(function(){
  function $(id){return document.getElementById(id);}
  function setErr(id,on){$(id).classList.toggle('invalid',on);}
  function showAlert(msg,ok){
    $('alertText').textContent=msg;
    $('alert').className='alert show '+(ok?'ok':'err');
  }
  function validEmail(v){return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v);}
  /* 图形验证码 */
  var captchaCode='';
  function drawCaptcha(){
    var canvas=$('captchaImg'), ctx=canvas.getContext('2d');
    var chars='ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
    captchaCode='';
    for(var i=0;i<4;i++) captchaCode+=chars.charAt(Math.floor(Math.random()*chars.length));
    ctx.fillStyle='#F8FAFC'; ctx.fillRect(0,0,canvas.width,canvas.height);
    for(var i=0;i<4;i++){
      ctx.strokeStyle='rgba(148,163,184,.45)'; ctx.lineWidth=1;
      ctx.beginPath(); ctx.moveTo(Math.random()*canvas.width,Math.random()*canvas.height);
      ctx.lineTo(Math.random()*canvas.width,Math.random()*canvas.height); ctx.stroke();
    }
    var colors=['#1D4ED8','#2563EB','#475569','#0F172A'];
    ctx.font='bold 21px Arial'; ctx.textBaseline='middle';
    for(var i=0;i<4;i++){
      ctx.fillStyle=colors[i];
      ctx.save();
      ctx.translate(14+i*25+(Math.random()*4-2), 20+(Math.random()*6-3));
      ctx.rotate((Math.random()-.5)*.32);
      ctx.fillText(captchaCode.charAt(i),0,0);
      ctx.restore();
    }
  }
  $('captchaImg').addEventListener('click',drawCaptcha);
  $('captchaRefresh').addEventListener('click',drawCaptcha);
  $('captcha').addEventListener('input',function(){setErr('fCaptcha',false);$('alert').className='alert';});
  drawCaptcha();
  $('email').addEventListener('input',function(){setErr('fEmail',false);$('alert').className='alert';});
  $('pwd').addEventListener('input',function(){setErr('fPwd',false);$('alert').className='alert';});
  $('loginForm').addEventListener('submit',function(e){
    e.preventDefault();
    var email=$('email').value.trim(), pwd=$('pwd').value, captcha=$('captcha').value.trim();
    var badEmail=!validEmail(email); setErr('fEmail',badEmail);
    var badPwd=!pwd; setErr('fPwd',badPwd);
    var badCaptcha=!captcha||captcha.toUpperCase()!==captchaCode.toUpperCase(); setErr('fCaptcha',badCaptcha);
    if(badCaptcha)drawCaptcha();
    if(badEmail||badPwd||badCaptcha){showAlert('请正确填写表单，包括图形验证码',false);return;}
    var users=[];
    try{users=JSON.parse(localStorage.getItem('study_users')||'[]');}catch(err){users=[];}
    var found=null;
    for(var i=0;i<users.length;i++){if(users[i].email.toLowerCase()===email.toLowerCase()){found=users[i];break;}}
    if(!found){showAlert('该邮箱尚未注册，请先注册',false);return;}
    if(found.password!==pwd){showAlert('密码错误，请重新输入',false);return;}
    localStorage.setItem('study_auth',JSON.stringify({name:found.name,email:found.email,ts:Date.now()}));
    showAlert('登录成功，正在进入…',true);
    setTimeout(function(){location.href='learning-analysis.html';},600);
  });
})();