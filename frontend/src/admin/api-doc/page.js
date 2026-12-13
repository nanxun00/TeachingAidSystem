(function(){
  var A=window.ADM,$=A.$,esc=A.esc;
  if(!A.requireLogin())return;
  A.mountShell('api-doc.html','接口文档');

  var data=[
    {sec:'0. 通用约定',pages:[
      {t:'请求与响应',route:'axios baseURL = /dev-api → http://localhost:8000',rows:[],note:'统一响应 ApiRes&lt;T&gt; = { code, data, msg, success, timestamp }；分页请求 page / size，返回 { list, total }；401 自动刷新 Access Token，失败跳对应端登录页。'},
      {t:'三套认证（完全隔离）',route:'',rows:[
        ['POST','/auth/login','框架管理端登录'],['POST','/auth/refresh','框架管理端刷新'],['POST','/auth/logout','框架管理端退出'],
        ['GET','/edu/auth/captcha','教师端图形验证码'],['POST','/edu/auth/login','教师端登录'],['POST','/edu/auth/refresh','教师端刷新'],['POST','/edu/auth/logout','教师端退出'],
        ['GET','/edu/student/auth/captcha','学生端图形验证码'],['POST','/edu/student/auth/email-code','发送邮箱验证码'],['POST','/edu/student/auth/register','学生注册'],['POST','/edu/student/auth/login','学生登录'],['POST','/edu/student/auth/refresh','学生刷新'],['POST','/edu/student/auth/logout','学生退出']
      ],note:'Access Token 存内存，Refresh Token 在后端 HttpOnly Cookie。教师端、学生端路由守卫完全分离，学生端无任何跳教师端的入口。'},
      {t:'安全与稳定性设计（必读）',route:'',rows:[],note:'1) 不信任前端数据：正确率、得分、掌握度、判分一律后端查库计算；AI 接口只接收分析范围。2) 不信任 LLM 输出：不要求 LLM 直出严格 JSON，后端解析文本后做结构化校验 + 兜底（缺字段补齐、敏感词过滤、超时回退规则报告），返回稳定结构。3) 上传内容不假设规整：题目/试卷走 OCR + LLM 解析并返回置信度与告警。4) PDF 由后端生成文件流下载，前端不做 window.print()。5) 权限隔离：身份以 token 为准，后端按身份过滤数据，不依赖前端传的 classId/studentId。6) 数据独立：师生题库/知识库/试卷均按个人命名空间隔离；教师通过显式同步接口复制独立副本到本班学生，普通列表不再隐式共享班级数据。'}
    ]},
    {sec:'1. 数据加载与同步（所有页面初始化）',pages:[
      {t:'Bootstrap 与整块同步',route:'',rows:[
        ['GET','/edu/bootstrap','一次拉全量数据（班级/学生/知识库/题库/试卷/记录/知识点），所有页面初始化'],
        ['PUT','/edu/sync/classes','整块保存班级 + 学生'],['PUT','/edu/sync/kb','整块保存知识库'],
        ['PUT','/edu/sync/questions','整块保存题库'],['PUT','/edu/sync/papers','整块保存试卷'],['PUT','/edu/sync/records','整块保存测试记录'],
        ['POST','/edu/sync/students','教师同步个人库到本班学生（复制独立副本，重复同步覆盖副本）']
      ],note:'当前 HTML 演示用 localStorage 模拟这些接口；真实系统由这些接口返回权威数据。后端实现细粒度 CRUD 后，页面从整块同步切换为逐条增删改。/edu/publish/students 为兼容别名，语义同样是同步副本而非共享发布。'}
    ]},
    {sec:'2. 教师端页面接口（5 页）',pages:[
      {t:'教师登录',route:'/edu/login',rows:[['GET','/edu/auth/captcha','验证码'],['POST','/edu/auth/login','登录'],['POST','/edu/auth/refresh','刷新会话'],['POST','/edu/auth/logout','退出']]},
      {t:'教师工作台',route:'/edu/teacher/workbench',rows:[['GET','/edu/bootstrap','加载班级/学生/记录/知识点'],['GET','/edu/stats/workbench','班级概览（学生数/测试数/均分/薄弱点）'],['GET','/edu/stats/summary?scope=all','学情速览'],['GET','/edu/records?limit=10','最近测试记录']]},
      {t:'班级学生',route:'/edu/teacher/classes',rows:[['GET','/edu/students?classId=&keyword=','搜索学生（正确率后端算）'],['POST/PUT/DELETE','/edu/classes[/{id}]','班级增删改'],['POST/PUT/DELETE','/edu/students[/{id}]','学生增删改'],['POST','/edu/students/batch','批量添加'],['DELETE','/edu/students/{id}','删除学生并级联删记录'],['POST','/edu/sync/students','同步教师个人库到本班学生（独立副本）']]},
      {t:'知识库管理',route:'/edu/teacher/knowledge',rows:[['GET','/edu/categories?classId=','分类列表'],['GET','/edu/materials?classId=&type=&kw=','资料筛选'],['POST/PUT/DELETE','/edu/categories[/{id}]','分类增删改'],['POST/PUT/DELETE','/edu/materials[/{id}]','资料增删改'],['POST','/edu/materials/ai-upload','上传内容转发 Python 整理并回写资料'],['POST','/system/file/upload','通用文件存储【框架】'],['POST','/edu/graph/mastery','标记知识点掌握度']]},
      {t:'题库试卷',route:'/edu/teacher/questions',rows:[['GET','/edu/questions?classId=&type=&difficulty=&kw=','多维筛选'],['POST/PUT/DELETE','/edu/questions[/{id}]','题目增删改'],['POST','/edu/questions/batch','批量录入'],['POST/PUT/DELETE','/edu/papers[/{id}]','试卷增删改'],['POST','/edu/paper/parse','AI 解析上传试卷/题目（关键）']],note:'题目解析：提交试卷原文文本 → Java 转发 Python 大模型结构化（切题、题型、选项、答案、解析、知识点/难度/分值）→ 返回 { questions, confidences, warnings, rawText }。低置信度前端提示人工校对，确认后批量入库。'}
    ]},
    {sec:'3. 学生端页面接口（11 页）',pages:[
      {t:'学生登录 / 注册',route:'/edu/student/login · /edu/student/register',rows:[['GET','/edu/student/auth/captcha','图形验证码'],['POST','/edu/student/auth/email-code','邮箱验证码'],['POST','/edu/student/auth/register','注册'],['POST','/edu/student/auth/login','登录'],['POST','/edu/student/auth/refresh','刷新']]},
      {t:'学生知识库',route:'/edu/student/knowledge',rows:[['GET','/edu/bootstrap','加载个人知识库（仅本人命名空间）'],['GET','/edu/materials?classId=&cat=&type=&kw=','筛选/查看（后端按个人库过滤）']]},
      {t:'知识图谱',route:'/edu/student/graph',rows:[['GET','/edu/graph?classId=','个人知识图谱架构（Java）+ 节点内容（Python）'],['PUT','/edu/graph/mastery','标记掌握度（教师/管理员）']]},
      {t:'学生题库',route:'/edu/student/questions',rows:[['GET','/edu/questions?classId=&paper=&type=&difficulty=&kw=','个人题库多维筛选（仅本人命名空间）']]},
      {t:'智能组卷',route:'/edu/student/paper-gen',rows:[['POST','/edu/paper/generate','AI 组卷（只读取学生个人题库，Python 选题）'],['GET','/edu/questions?...','检索组卷'],['POST/PUT/DELETE','/edu/papers[/{id}]','保存/删除试卷'],['GET','/edu/pdf/paper?id=','导出试卷 PDF']]},
      {t:'测试中心',route:'/edu/student/test-center',rows:[['GET','/edu/bootstrap','加载试卷/记录'],['GET','/edu/stats/summary?scope=student','个人统计（后端算）'],['DELETE','/edu/records/{id}','删除记录（校验归属本人）']]},
      {t:'在线答题',route:'/edu/student/test-take',rows:[['GET','/edu/papers/{id}','加载试卷（含题目）'],['POST','/edu/exam/submit','交卷判分（只交答案）']],note:'请求：{ paperId, answers:{"q_1":"A","q_2":"A,C"}, times }。后端查标准答案→本地判分→生成记录→返回 { record, details[] }。学生身份从 token 取；只允许交个人命名空间内的试卷（教师同步副本或个人创建）。'},
      {t:'测试结果',route:'/edu/student/test-result',rows:[['GET','/edu/exam/result?recordId=','结果明细（后端判定）'],['GET','/edu/pdf/result?id=','下载成绩单 PDF']]},
      {t:'学生学情分析',route:'/edu/student/analysis',rows:[['POST','/edu/ai/analysis','AI 综合诊断（scope=student）']],note:'支持 paperScope=all（全部试卷）与 papers（指定 paperIds）；只发测试答题数据给 Python，Python 返回一段话，Java 统一为 report.full。'},
      {t:'AI 报告',route:'/edu/student/ai-report',rows:[['POST','/edu/ai/analysis','生成报告（reportType=report）'],['GET','/edu/pdf/analysis?id=','下载 PDF 报告（本地导出，不调大模型）']]}
    ]},
    {sec:'4. AI 与智能接口（核心）',pages:[
      {t:'AI / 智能接口汇总',route:'',rows:[
        ['POST','/edu/ai/analysis','学情分析（仅学生端，发答题数据，Python 回一段话）'],['GET','/edu/stats/summary','统计聚合（后端算）'],['GET','/edu/stats/workbench','工作台统计（后端算）'],['GET','/edu/graph','知识图谱（Java 架构 + Python 内容）'],
        ['POST','/edu/paper/generate','智能组卷（学生端只读个人题库，Python 选题）'],['POST','/edu/paper/parse','题目文本解析（Python 结构化）'],['POST','/edu/materials/ai-upload','资料内容转发 Python 整理并回写'],
        ['POST','/edu/exam/submit','交卷判分'],['GET','/edu/exam/result','测试结果明细'],['GET','/edu/pdf/analysis','下载 AI 报告 PDF'],['GET','/edu/pdf/result','下载成绩单 PDF'],['GET','/edu/pdf/paper','下载试卷 PDF']
      ],note:'PDF 接口返回 application/pdf 文件流，前端用 http.download 触发浏览器下载；不使用前端排版打印。'}
    ]},
    {sec:'5. 通知公告（管理端维护 · 教师/学生首页展示）',pages:[
      {t:'数据流',route:'',rows:[],note:'管理端「通知公告」页增删改公告并发布(status=3)；教师工作台、学生学情分析首页只展示“已发布”公告（发布时间倒序、最多 5 条）。可见范围由后端按身份与 noticeScope 过滤，前端不决定谁能看。公告随 GET /edu/bootstrap 的 notices[] 下发，也可 GET /edu/notices 单独刷新，二者数据须一致。'},
      {t:'教师/学生首页公告',route:'教师工作台 · 学生学情分析',rows:[
        ['GET','/edu/notices?scope=teacher','教师端首页公告（后端只返回可见且已发布）'],
        ['GET','/edu/notices?scope=student','学生端首页公告（后端按班级/范围过滤）'],
        ['GET','/edu/bootstrap','随全量数据下发 notices[]，首页直接读 visibleNotices']
      ],note:'后端只返回 status=3 且当前用户可见的公告，按 publishTime 倒序。前端点击公告弹窗展示正文 content。'},
      {t:'管理端公告维护',route:'通知公告',rows:[
        ['GET','/edu/notices/admin?keyword=&type=&status=&page=&size=','公告列表（分页/筛选），返回 {list,total}'],
        ['POST','/edu/notices','新增公告（status=1 草稿 / 2 待发布）'],
        ['PUT','/edu/notices/{id}','修改公告'],
        ['DELETE','/edu/notices/{id}','删除公告'],
        ['PUT','/edu/notices/{id}/status','发布/撤回（status=3 发布，1 撤回）']
      ],note:'请求体 EduNoticeReq：{title,type,content,noticeScope,noticeMethods,status,isTiming,publishTime?}。isTiming=true 附 publishTime（datetime-local）。发布写 publishTime 后前台按范围可见，撤回后前台立即隐藏。'},
      {t:'枚举与模型',route:'',rows:[],note:'EduNotice{id,title,type,content?,createUserString,noticeScope,noticeMethods,status,isTiming,publishTime}。枚举：分类 1 教学通知/2 系统公告/3 资源更新；范围 1 全体/2 教师/3 学生/4 访客（前台按范围过滤：教师端显示全体+教师，学生端显示全体+学生）；方式 1 系统消息/2 登录弹窗；状态 1 草稿/2 待发布/3 已发布。前端封装：listNotices / listNoticesAdmin / addNotice / updateNotice / deleteNotice / publishNotice。'}
    ]},
    {sec:'6. 关键数据模型',pages:[
      {t:'数据模型',route:'',rows:[],note:'EduClass{id,name,desc,students[]} · EduStudent{id,name,no,email} · EduCategory{id,classId,name} · EduMaterial{id,classId,cat,type,name,size,date,content,video} · EduQuestion{id,classId,paper,type,point,difficulty,score,stem,options,answer,analysis} · EduPaper{id,classId,name,date,ids[]} · EduRecord{id,studentId,classId,paperId,score,accuracy,duration} · EduNotice{id,title,type,content,noticeScope,noticeMethods,status,publishTime} · AiAnalysisReq{scope,classId,studentId,paperIds,reportType} · AiReportResp{lead,strong,weak,typeText,timeText,tags[]} · AiParseQuestionResp{questions[],confidences[],warnings[],rawText}。枚举：资料 outline/slides/video/exam；题型 single/multi/blank/judge；难度 easy/medium/hard。'},
      {t:'前端封装位置',route:'',rows:[],note:'方法在 src/apis/edu/index.ts，类型在 src/apis/edu/type.ts，经 src/apis/index.ts 统一导出。后端按本文路径实现后，把页面中的本地计算切换为接口调用即可。'}
    ]}
  ];

  var total=data.reduce(function(s,g){return s+g.pages.reduce(function(x,p){return x+p.rows.length;},0);},0);
  var h='<div class="doc-hd"><h2>教学辅助系统 · 前后端接口文档</h2><p>后端权威 · 前端轻薄　|　前端只采集输入、发请求、展示结果、触发下载；后端负责查询聚合、判分、组卷、AI 调用与校验、PDF 渲染、权限隔离。　|　共 '+total+' 个接口约定</p></div>';
  data.forEach(function(g){
    h+='<div class="doc-sec"><h3>'+g.sec+'</h3>';
    g.pages.forEach(function(p){
      h+='<div class="page-block"><div class="hd"><span>'+p.t+'</span>'+(p.route?'<span class="route">'+esc(p.route)+'</span>':'')+'</div>';
      if(p.rows.length){
        h+='<table><thead><tr><th style="width:120px">方法</th><th>接口路径</th><th>功能说明</th></tr></thead><tbody>';
        p.rows.forEach(function(r){var mc={GET:'blue',POST:'green',PUT:'orange',DELETE:'red'}[r[0].split('/')[0]]||'gray';
          h+='<tr><td><span class="tag '+mc+'">'+esc(r[0])+'</span></td><td><code style="font-size:12px;color:var(--primary)">'+esc(r[1])+'</code></td><td>'+r[2]+'</td></tr>';});
        h+='</tbody></table>';
      }
      if(p.note)h+='<div class="note">'+p.note+'</div>';
      h+='</div>';
    });
    h+='</div>';
  });
  $('content').innerHTML=h;
})();