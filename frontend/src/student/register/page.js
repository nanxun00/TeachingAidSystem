(function(){
  function $(id){return document.getElementById(id);}
  function setErr(id,on){$(id).classList.toggle('invalid',on);}
  function showAlert(msg,ok){
    $('alertText').textContent=msg;
    $('alert').className='alert show '+(ok?'ok':'err');
  }
  function validEmail(v){return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v);}
  function emailExists(email){
    var users=[];
    try{users=JSON.parse(localStorage.getItem('study_users')||'[]');}catch(err){users=[];}
    return users.some(function(u){return u.email.toLowerCase()===email.toLowerCase();});
  }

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
  drawCaptcha();

  /* 邮箱验证码 */
  var sentCode='', timer=null;
  $('sendCode').addEventListener('click',function(){
    var email=$('email').value.trim();
    if(!validEmail(email)){
      setErr('fEmail',true);
      $('codeHint').className='hint bad';
      $('codeHint').textContent='请先填写正确的邮箱';
      return;
    }
    if(emailExists(email)){
      setErr('fEmail',true);
      showAlert('该邮箱已被注册',false);
      return;
    }
    sentCode=String(Math.floor(100000+Math.random()*900000));
    $('codeHint').className='hint ok';
    $('codeHint').textContent='验证码已发送至 '+email+'（演示验证码：'+sentCode+'）';
    if(timer)clearInterval(timer);
    var btn=this, sec=60; btn.disabled=true; btn.textContent=sec+'s 后重发';
    timer=setInterval(function(){
      sec--;
      if(sec<=0){clearInterval(timer);btn.disabled=false;btn.textContent='发送验证码';}
      else btn.textContent=sec+'s 后重发';
    },1000);
  });

  /* 输入时清除错误 */
  ['name','email','emailCode','captcha','pwd','pwd2'].forEach(function(id){
    $(id).addEventListener('input',function(){
      var f='f'+id.charAt(0).toUpperCase()+id.slice(1);
      if($(f))setErr(f,false);
      $('alert').className='alert';
    });
  });
  $('email').addEventListener('blur',function(){
    var v=this.value.trim();
    if(v&&!validEmail(v)){setErr('fEmail',true);return;}
    if(v&&emailExists(v)){
      setErr('fEmail',true);
      $('emailHint').className='hint bad';
      $('emailHint').textContent='该邮箱已被注册，请更换';
    }else if(v){
      setErr('fEmail',false);
      $('emailHint').className='hint ok';
      $('emailHint').textContent='邮箱可用';
    }
  });
  $('email').addEventListener('input',function(){
    $('emailHint').className='hint';
    $('emailHint').textContent='邮箱将作为登录账号，请确保真实有效';
  });

  /* 提交 */
  $('regForm').addEventListener('submit',function(e){
    e.preventDefault();
    var name=$('name').value.trim(), email=$('email').value.trim();
    var code=$('emailCode').value.trim(), captcha=$('captcha').value.trim();
    var pwd=$('pwd').value, pwd2=$('pwd2').value;

    var badName=!name; setErr('fName',badName);
    var badEmail=!validEmail(email); setErr('fEmail',badEmail);
    var badCode=!code||code!==sentCode; setErr('fEmailCode',badCode);
    var badCaptcha=!captcha||captcha.toUpperCase()!==captchaCode.toUpperCase(); setErr('fCaptcha',badCaptcha);
    var badPwd=pwd.length<6; setErr('fPwd',badPwd);
    var badPwd2=!pwd2||pwd!==pwd2; setErr('fPwd2',badPwd2);

    if(badName||badEmail||badCode||badCaptcha||badPwd||badPwd2){
      showAlert('请检查表单填写内容',false);
      if(badCaptcha)drawCaptcha();
      return;
    }
    if(emailExists(email)){
      setErr('fEmail',true);
      showAlert('该邮箱已被注册',false);return;
    }
    var users=[];
    try{users=JSON.parse(localStorage.getItem('study_users')||'[]');}catch(err){users=[];}
    users.push({name:name,email:email,password:pwd});
    localStorage.setItem('study_users',JSON.stringify(users));
    showAlert('注册成功，即将跳转到登录页',true);
    setTimeout(function(){location.href='index.html';},800);
  });
})();