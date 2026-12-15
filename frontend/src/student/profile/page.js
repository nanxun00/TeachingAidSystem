(function(){
  function $(id){return document.getElementById(id);}
  var u=window.STU.currentUser()||{};
  var name=u.name||'同学',email=u.email||'—';
  $('av').textContent=name.charAt(0);
  $('nm').textContent=name;
  $('em').textContent=email;
  $('iName').textContent=name;
  $('iEmail').textContent=email;
  $('iTs').textContent=u.ts?new Date(u.ts).toLocaleString('zh-CN'):'—';
  $('btnOut').onclick=function(){localStorage.removeItem('study_auth');location.href='index.html';};
})();