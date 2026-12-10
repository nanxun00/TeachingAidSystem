(function(){
  var A=window.ADM,$=A.$;
  if(A.currentUser()){location.replace('index.html');return;}
  $('captchaImg').onclick=function(){A.toast('验证码已刷新','ok');};
  $('form').onsubmit=function(e){
    e.preventDefault();
    var r=A.login($('username').value.trim(),$('password').value);
    if(!r.ok){$('alert').innerHTML='<div class="alert warning">'+A.esc(r.msg)+'</div>';return;}
    A.toast('欢迎使用','ok');
    setTimeout(function(){location.replace('index.html');},300);
  };
})();