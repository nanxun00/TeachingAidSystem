(function(){
  var T=window.T,$=T.$,esc=T.esc;
  if(!T.requireLogin())return;
  T.mountTopbar('profile.html');
  var u=T.currentUser()||{};
  var name=u.name||'教师',user=u.user||'—';
  $('pAvatar').textContent=name.slice(0,1);
  $('pName').textContent=name+' 老师';
  $('pAccount').textContent='账号：'+user;
  $('iName').textContent=name;
  $('iUser').textContent=user;
  $('iLogin').textContent=u.ts?new Date(u.ts).toLocaleString('zh-CN'):'—';
})();