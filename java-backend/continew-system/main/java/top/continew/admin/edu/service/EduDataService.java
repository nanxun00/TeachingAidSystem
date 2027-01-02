/*
 * Copyright (c) 2022-present Charles7c Authors. All Rights Reserved.
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

package top.continew.admin.edu.service;

import cn.hutool.core.util.StrUtil;
import cn.hutool.crypto.digest.BCrypt;
import cn.hutool.json.JSONUtil;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.extension.toolkit.Db;
import org.redisson.api.RBucket;
import org.springframework.stereotype.Service;
import top.continew.admin.edu.constant.EduError;
import top.continew.admin.edu.exception.EduException;
import top.continew.admin.edu.model.dto.EduBootstrapDTO;
import top.continew.admin.edu.model.entity.EduChapterDO;
import top.continew.admin.edu.model.entity.EduClassDO;
import top.continew.admin.edu.model.entity.EduCourseDO;
import top.continew.admin.edu.model.entity.EduMaterialDO;
import top.continew.admin.edu.model.entity.EduMaterialFileDO;
import top.continew.admin.edu.model.entity.EduNoticeDO;
import top.continew.admin.edu.model.entity.EduPaperDO;
import top.continew.admin.edu.model.entity.EduPointDO;
import top.continew.admin.edu.model.entity.EduQuestionDO;
import top.continew.admin.edu.model.entity.EduRecordDO;
import top.continew.admin.edu.model.entity.EduStudentDO;
import top.continew.admin.edu.model.entity.EduTeacherDO;
import top.continew.admin.edu.util.EduContext;
import top.continew.admin.manage.notice.enums.NoticeScopeEnum;
import top.continew.admin.manage.notice.enums.NoticeStatusEnum;
import top.continew.admin.manage.notice.model.entity.NoticeDO;

import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Collectors;

/**
 * 教学数据服务：细粒度 CRUD、bootstrap、发布、级联删除。
 *
 * @author continew
 * @since 1.0.0
 */
@Service
public class EduDataService {

    private final javax.sql.DataSource dataSource;

    public EduDataService(javax.sql.DataSource dataSource) {
        this.dataSource = dataSource;
    }

    private static final String DEFAULT_STUDENT_PASSWORD = "123456";

    /** bootstrap 缓存版本键：任何写操作递增版本，立即失效全部用户的 bootstrap 缓存 */
    private static final String BOOTSTRAP_VERSION_KEY = "edu:bootstrap:ver";
    /** bootstrap 结果缓存键前缀，TTL 60 秒 */
    private static final String BOOTSTRAP_CACHE_PREFIX = "edu:bootstrap:v";
    /** 试卷缓存键前缀（交卷判分热点），TTL 10 分钟 */
    private static final String PAPER_CACHE_PREFIX = "edu:paper:";
    /** 试卷题目缓存键前缀（交卷判分热点），TTL 10 分钟 */
    private static final String PAPER_QUESTIONS_CACHE_PREFIX = "edu:paperq:";

    /* ==================== bootstrap ==================== */

    /**
     * 按身份返回可见范围的全量数据。
     *
     * <p>学生：只返回以自己 ID 为命名空间的个人知识库/题库/试卷；
     * 教师：只返回自己所带班级的知识库/题库/试卷；管理端：返回全部。
     * 班级、学生、测试记录仍按原有班级权限返回，不随个人库范围收敛。</p>
     */
    public EduBootstrapDTO bootstrap(String role, String studentId, String teacherId) {
        String identity = "student".equals(role) ? studentId : ("teacher".equals(role)
            ? teacherId : "all");
        RBucket<String> bucket = top.continew.starter.cache.redisson.util.RedisUtils.getClient()
            .getBucket(BOOTSTRAP_CACHE_PREFIX + bootstrapVersion() + ":" + role + ":" + identity);
        String cached = bucket.get();
        if (StrUtil.isNotBlank(cached)) {
            return JSONUtil.toBean(cached, EduBootstrapDTO.class);
        }
        EduBootstrapDTO dto = buildBootstrap(role, studentId, teacherId);
        bucket.set(JSONUtil.toJsonStr(dto), java.time.Duration.ofSeconds(60));
        return dto;
    }

    /**
     * 数据变更后递增版本号，使所有 bootstrap 缓存立即失效。
     */
    public void bumpBootstrapVersion() {
        top.continew.starter.cache.redisson.util.RedisUtils.getClient()
            .getAtomicLong(BOOTSTRAP_VERSION_KEY).incrementAndGet();
    }

    private long bootstrapVersion() {
        Object ver = top.continew.starter.cache.redisson.util.RedisUtils
            .get(BOOTSTRAP_VERSION_KEY);
        return ver == null ? 0 : Long.parseLong(String.valueOf(ver));
    }

    private EduBootstrapDTO buildBootstrap(String role, String studentId, String teacherId) {
        boolean student = "student".equals(role);
        boolean teacher = "teacher".equals(role);
        List<String> ownClassIds = student ? classIdsOfStudent(studentId)
            : (teacher ? classIdsOfTeacher(teacherId) : null);
        String personalScope = student ? studentId : null;
        List<String> dataClassIds = student ? List.of(studentId) : ownClassIds;

        List<EduClassDO> classes;
        List<EduStudentDO> students;
        if (student) {
            classes = Db.list(Wrappers.lambdaQuery(EduClassDO.class).in(EduClassDO::getId,
                ownClassIds.isEmpty() ? List.of("__none__") : ownClassIds));
            students = Collections.singletonList(Db.getById(studentId, EduStudentDO.class));
        } else if (teacher) {
            classes = Db.list(Wrappers.lambdaQuery(EduClassDO.class).in(EduClassDO::getId,
                ownClassIds.isEmpty() ? List.of("__none__") : ownClassIds));
            students = Db.list(Wrappers.lambdaQuery(EduStudentDO.class).in(EduStudentDO::getClassId,
                ownClassIds.isEmpty() ? List.of("__none__") : ownClassIds));
        } else {
            classes = Db.list(EduClassDO.class);
            students = Db.list(EduStudentDO.class);
        }

        List<EduCourseDO> courses = visibleInScope(Db.list(EduCourseDO.class), dataClassIds,
            personalScope, EduCourseDO::getClassId, EduCourseDO::getId, null);
        List<EduChapterDO> chapters = visibleInScope(Db.list(EduChapterDO.class), dataClassIds,
            personalScope, EduChapterDO::getClassId, EduChapterDO::getId, null);
        List<EduPointDO> points = visibleInScope(Db.list(EduPointDO.class), dataClassIds,
            personalScope, EduPointDO::getClassId, EduPointDO::getId, null);
        List<EduMaterialDO> mats = visibleInScope(Db.list(EduMaterialDO.class), dataClassIds,
            personalScope, EduMaterialDO::getClassId, EduMaterialDO::getId, null);
        List<EduQuestionDO> questions = visibleInScope(Db.list(EduQuestionDO.class), dataClassIds,
            personalScope, EduQuestionDO::getClassId, EduQuestionDO::getId, null);
        List<EduPaperDO> papers = visibleInScope(Db.list(EduPaperDO.class), dataClassIds,
            personalScope, EduPaperDO::getClassId, EduPaperDO::getId, EduPaperDO::getOwnerId);

        List<EduRecordDO> records;
        if (student) {
            records = Db.lambdaQuery(EduRecordDO.class).eq(EduRecordDO::getStudentId, studentId)
                .list();
        } else if (teacher) {
            List<String> studentIds = students.stream().map(EduStudentDO::getId)
                .collect(Collectors.toList());
            records = studentIds.isEmpty() ? List.of() : Db.lambdaQuery(EduRecordDO.class)
                .in(EduRecordDO::getStudentId, studentIds).list();
        } else {
            records = Db.list(EduRecordDO.class);
        }
        List<EduNoticeDO> notices = publishedNotices(role);
        Map<String, Object> profile = new LinkedHashMap<>();
        profile.put("role", role);
        if (student) {
            profile.put("studentId", studentId == null ? "" : studentId);
            profile.put("classId", ownClassIds.isEmpty() ? "" : ownClassIds.get(0));
        }
        if (teacher) {
            profile.put("teacherId", teacherId == null ? "" : teacherId);
        }
        return EduBootstrapDTO.builder().classes(classes).students(students).courses(courses)
            .chapters(chapters).cats(points).mats(mats).questions(questions).papers(papers)
            .records(records).notices(notices).profile(profile).build();
    }

    private <T> List<T> studentOnly(List<T> list, boolean student) {
        if (!student) {
            return list;
        }
        return list.stream().filter(this::publishedOf).collect(Collectors.toList());
    }

    private boolean publishedOf(Object entity) {
        if (entity instanceof EduMaterialDO m) {
            return integerTrue(m.getPublished());
        }
        if (entity instanceof EduQuestionDO q) {
            return integerTrue(q.getPublished());
        }
        if (entity instanceof EduPaperDO p) {
            return integerTrue(p.getPublished());
        }
        if (entity instanceof EduCourseDO || entity instanceof EduChapterDO
            || entity instanceof EduPointDO) {
            return true;
        }
        return false;
    }

    private boolean integerTrue(Integer v) {
        return v != null && v == 1;
    }

    private <T, R> List<T> filterByClasses(List<T> list, List<String> classIds,
        java.util.function.Function<T, String> classIdGetter,
        java.util.function.Function<T, String> idGetter) {
        if (classIds == null) {
            return list;
        }
        return list.stream().filter(e -> classIds.contains(classIdGetter.apply(e)) || classIds
            .contains(idGetter.apply(e))).collect(Collectors.toList());
    }

    /**
     * 按数据范围过滤知识库/题库：学生只看个人命名空间，教师只看自己所带班级，管理端看全部。
     */
    private <T> List<T> visibleInScope(List<T> all, List<String> classIds, String personalScope,
        java.util.function.Function<T, String> classIdGetter,
        java.util.function.Function<T, String> idGetter,
        java.util.function.Function<T, String> ownerGetter) {
        if (classIds == null) {
            return all;
        }
        if (StrUtil.isNotBlank(personalScope)) {
            return all.stream().filter(e -> personalScope.equals(classIdGetter.apply(e))
                || personalScope.equals(idGetter.apply(e))
                || (ownerGetter != null && personalScope.equals(ownerGetter.apply(e))))
                .collect(Collectors.toList());
        }
        return all.stream().filter(e -> classIds.contains(classIdGetter.apply(e))
            || classIds.contains(idGetter.apply(e))).collect(Collectors.toList());
    }

    /**
     * 学生数据范围只有个人命名空间；班级只用于班级/学生列表，不再共享班级题库。
     */
    public List<String> dataScopesOfStudent(String studentId) {
        return List.of(StrUtil.isBlank(studentId) ? "__none__" : studentId);
    }

    /**
     * 教师负责的班级 ID 列表。
     */
    public List<String> classIdsOfTeacher(String teacherId) {
        if (StrUtil.isBlank(teacherId)) {
            return Collections.emptyList();
        }
        return Db.lambdaQuery(EduClassDO.class).eq(EduClassDO::getTeacherId, teacherId).list()
            .stream().map(EduClassDO::getId).filter(StrUtil::isNotBlank)
            .collect(Collectors.toList());
    }

    /**
     * 校验班级是否归当前教师所有。
     */
    public void requireOwnClass(String teacherId, String classId) {
        if (StrUtil.isBlank(classId) || !classIdsOfTeacher(teacherId).contains(classId)) {
            throw new EduException(EduError.FORBIDDEN, "只能操作自己班级的数据");
        }
    }

    /**
     * 校验学生是否归当前教师所在班级。
     */
    public void requireOwnStudent(String teacherId, String studentId) {
        EduStudentDO student = requireStudent(studentId);
        requireOwnClass(teacherId, student.getClassId());
    }

    private List<String> classIdsOfStudent(String studentId) {
        EduStudentDO student = Db.getById(studentId, EduStudentDO.class);
        return student == null || student.getClassId() == null ? Collections.emptyList()
            : List.of(student.getClassId());
    }

    /* ==================== 班级 / 学生 ==================== */

    public EduClassDO addClass(String name, String desc, String teacherId) {
        EduClassDO c = new EduClassDO();
        c.setName(name);
        c.setDescription(desc);
        c.setClassDesc(desc);
        c.setCreatedAt(System.currentTimeMillis());
        c.setTeacherId(teacherId);
        c.setPublished(0);
        Db.save(c);
        return c;
    }

    public EduClassDO updateClass(String id, String name, String desc) {
        EduClassDO c = requireClass(id);
        c.setName(name);
        c.setDescription(desc);
        c.setClassDesc(desc);
        Db.updateById(c);
        return c;
    }

    public void deleteClass(String id) {
        requireClass(id);
        Db.lambdaQuery(EduStudentDO.class).eq(EduStudentDO::getClassId, id).list()
            .forEach(s -> Db.remove(
                Wrappers.lambdaQuery(EduRecordDO.class).eq(EduRecordDO::getStudentId, s.getId())));
        Db.remove(Wrappers.lambdaQuery(EduStudentDO.class).eq(EduStudentDO::getClassId, id));
        removeMaterialFilesOfClass(id);
        Db.remove(Wrappers.lambdaQuery(EduCourseDO.class).eq(EduCourseDO::getClassId, id));
        Db.remove(Wrappers.lambdaQuery(EduChapterDO.class).eq(EduChapterDO::getClassId, id));
        Db.remove(Wrappers.lambdaQuery(EduPointDO.class).eq(EduPointDO::getClassId, id));
        Db.remove(Wrappers.lambdaQuery(EduMaterialDO.class).eq(EduMaterialDO::getClassId, id));
        Db.remove(Wrappers.lambdaQuery(EduQuestionDO.class).eq(EduQuestionDO::getClassId, id));
        Db.remove(Wrappers.lambdaQuery(EduPaperDO.class).eq(EduPaperDO::getClassId, id));
        Db.remove(Wrappers.lambdaQuery(EduRecordDO.class).eq(EduRecordDO::getClassId, id));
        Db.removeById(id, EduClassDO.class);
    }

    public EduStudentDO addStudent(String classId, String name, String no, String email) {
        requireClass(classId);
        EduStudentDO s = new EduStudentDO();
        s.setClassId(classId);
        s.setName(name);
        s.setNo(no);
        s.setEmail(email);
        s.setPublished(0);
        s.setPassword(BCrypt.hashpw(DEFAULT_STUDENT_PASSWORD, BCrypt.gensalt()));
        Db.save(s);
        return s;
    }

    /** 按姓名 + 邮箱精确查找尚未加入班级的注册学生 */
    public List<EduStudentDO> lookupStudents(String name, String email) {
        LambdaQueryWrapper<EduStudentDO> q = Wrappers.lambdaQuery(EduStudentDO.class);
        q.eq(EduStudentDO::getName, name).eq(EduStudentDO::getEmail, email)
            .and(w -> w.isNull(EduStudentDO::getClassId).or().eq(EduStudentDO::getClassId, ""));
        return Db.list(q);
    }

    /** 把已注册但未分班的学生加入班级 */
    public EduStudentDO attachStudent(String classId, String studentId) {
        requireClass(classId);
        EduStudentDO s = requireStudent(studentId);
        s.setClassId(classId);
        s.setPublished(1);
        Db.updateById(s);
        return s;
    }

    public int batchAddStudents(String classId, List<EduStudentDO> students) {
        requireClass(classId);
        int added = 0;
        for (EduStudentDO item : students) {
            List<EduStudentDO> found = lookupStudents(item.getName(), item.getEmail());
            if (found.isEmpty()) {
                continue;
            }
            attachStudent(classId, found.get(0).getId());
            added++;
        }
        return added;
    }

    public EduStudentDO updateStudent(String id, String name, String no, String email) {
        EduStudentDO s = requireStudent(id);
        s.setName(name);
        s.setNo(no);
        s.setEmail(email);
        Db.updateById(s);
        return s;
    }

    public void deleteStudent(String id) {
        requireStudent(id);
        Db.remove(Wrappers.lambdaQuery(EduRecordDO.class).eq(EduRecordDO::getStudentId, id));
        Db.removeById(id, EduStudentDO.class);
    }

    public List<EduClassDO> listClasses() {
        return Db.list(EduClassDO.class);
    }

    public List<EduClassDO> listClasses(String teacherId) {
        if (StrUtil.isBlank(teacherId)) {
            return listClasses();
        }
        return Db.lambdaQuery(EduClassDO.class).eq(EduClassDO::getTeacherId, teacherId).list();
    }

    public List<EduStudentDO> listStudents(String classId, String kw) {
        return listStudents(classId, kw, null);
    }

    public List<EduStudentDO> listStudents(String classId, String kw, String teacherId) {
        LambdaQueryWrapper<EduStudentDO> q = Wrappers.lambdaQuery(EduStudentDO.class);
        if (StrUtil.isNotBlank(teacherId)) {
            List<String> ownClasses = classIdsOfTeacher(teacherId);
            if (StrUtil.isNotBlank(classId)) {
                requireOwnClass(teacherId, classId);
                q.eq(EduStudentDO::getClassId, classId);
            } else {
                q.in(EduStudentDO::getClassId,
                    ownClasses.isEmpty() ? List.of("__none__") : ownClasses);
            }
        } else if (StrUtil.isNotBlank(classId)) {
            q.eq(EduStudentDO::getClassId, classId);
        }
        if (StrUtil.isNotBlank(kw)) {
            q.and(w -> w.like(EduStudentDO::getName, kw).or().like(EduStudentDO::getNo, kw)
                .or().like(EduStudentDO::getEmail, kw));
        }
        return Db.list(q);
    }

    /* ==================== 知识库 ==================== */

    public List<EduCourseDO> listCourses(String classId) {
        return listCourses(classId, false, null, null);
    }

    public List<EduCourseDO> listCourses(String classId, boolean student, String studentId,
        String teacherId) {
        LambdaQueryWrapper<EduCourseDO> q = Wrappers.lambdaQuery(EduCourseDO.class);
        applyDataScope(q, EduCourseDO::getClassId, classId, student, studentId, teacherId);
        return Db.list(q);
    }

    public List<EduChapterDO> listChapters(String classId, String course) {
        return listChapters(classId, course, false, null, null);
    }

    public List<EduChapterDO> listChapters(String classId, String course, boolean student,
        String studentId, String teacherId) {
        LambdaQueryWrapper<EduChapterDO> q = Wrappers.lambdaQuery(EduChapterDO.class);
        applyDataScope(q, EduChapterDO::getClassId, classId, student, studentId, teacherId);
        if (StrUtil.isNotBlank(course)) {
            q.eq(EduChapterDO::getCourse, course);
        }
        return Db.list(q);
    }

    public List<EduPointDO> listPoints(String classId, String chapter) {
        return listPoints(classId, chapter, false, null, null);
    }

    public List<EduPointDO> listPoints(String classId, String chapter, boolean student,
        String studentId, String teacherId) {
        LambdaQueryWrapper<EduPointDO> q = Wrappers.lambdaQuery(EduPointDO.class);
        applyDataScope(q, EduPointDO::getClassId, classId, student, studentId, teacherId);
        if (StrUtil.isNotBlank(chapter)) {
            q.eq(EduPointDO::getChapter, chapter);
        }
        return Db.list(q);
    }

    /**
     * 给只带 classId 字段的表套用个人/教师/管理端数据范围。
     */
    private <T> void applyDataScope(LambdaQueryWrapper<T> q,
        com.baomidou.mybatisplus.core.toolkit.support.SFunction<T, ?> classIdGetter,
        String classId, boolean student, String studentId, String teacherId) {
        if (student) {
            q.eq(classIdGetter, StrUtil.isBlank(studentId) ? "__none__" : studentId);
            return;
        }
        if (StrUtil.isNotBlank(teacherId)) {
            List<String> ownClasses = classIdsOfTeacher(teacherId);
            if (StrUtil.isNotBlank(classId)) {
                requireOwnClass(teacherId, classId);
                q.eq(classIdGetter, classId);
            } else {
                q.in(classIdGetter, ownClasses.isEmpty() ? List.of("__none__") : ownClasses);
            }
            return;
        }
        if (StrUtil.isNotBlank(classId)) {
            q.eq(classIdGetter, classId);
        }
    }

    public EduCourseDO addCourse(String classId, String name) {
        EduCourseDO e = new EduCourseDO();
        e.setClassId(classId);
        e.setName(name);
        Db.save(e);
        return e;
    }

    public EduCourseDO updateCourse(String id, String name) {
        EduCourseDO e = Db.getById(id, EduCourseDO.class);
        required(e);
        e.setName(name);
        Db.updateById(e);
        return e;
    }

    public void deleteCourse(String id) {
        Db.lambdaQuery(EduChapterDO.class).eq(EduChapterDO::getCourse, id).list()
            .forEach(c -> deleteChapterInternal(c.getId()));
        Db.removeById(id, EduCourseDO.class);
    }

    public EduChapterDO addChapter(String classId, String course, String name) {
        EduChapterDO e = new EduChapterDO();
        e.setClassId(classId);
        e.setCourse(course);
        e.setName(name);
        Db.save(e);
        return e;
    }

    public EduChapterDO updateChapter(String id, String name, String course) {
        EduChapterDO e = Db.getById(id, EduChapterDO.class);
        required(e);
        e.setName(name);
        if (StrUtil.isNotBlank(course)) {
            e.setCourse(course);
        }
        Db.updateById(e);
        return e;
    }

    public void deleteChapter(String id) {
        deleteChapterInternal(id);
    }

    private void deleteChapterInternal(String id) {
        Db.lambdaQuery(EduPointDO.class).eq(EduPointDO::getChapter, id).list().forEach(p -> {
            Db.lambdaQuery(EduMaterialDO.class).eq(EduMaterialDO::getCat, p.getId()).list()
                .forEach(m -> Db.removeById(m.getId(), EduMaterialFileDO.class));
            Db.remove(
                Wrappers.lambdaQuery(EduMaterialDO.class).eq(EduMaterialDO::getCat, p.getId()));
        });
        Db.remove(Wrappers.lambdaQuery(EduPointDO.class).eq(EduPointDO::getChapter, id));
        Db.removeById(id, EduChapterDO.class);
    }

    public EduPointDO addPoint(String classId, String chapter, String name) {
        EduPointDO e = new EduPointDO();
        e.setClassId(classId);
        e.setChapter(chapter);
        e.setName(name);
        Db.save(e);
        return e;
    }

    public EduPointDO updatePoint(String id, String name, String chapter) {
        EduPointDO e = Db.getById(id, EduPointDO.class);
        required(e);
        e.setName(name);
        if (StrUtil.isNotBlank(chapter)) {
            e.setChapter(chapter);
        }
        Db.updateById(e);
        return e;
    }

    public void deletePoint(String id) {
        Db.lambdaQuery(EduMaterialDO.class).eq(EduMaterialDO::getCat, id).list()
            .forEach(m -> Db.removeById(m.getId(), EduMaterialFileDO.class));
        Db.remove(Wrappers.lambdaQuery(EduMaterialDO.class).eq(EduMaterialDO::getCat, id));
        Db.removeById(id, EduPointDO.class);
    }

    public EduMaterialDO addMaterial(EduMaterialDO m) {
        if (m.getPublished() == null) {
            m.setPublished(0);
        }
        Db.save(m);
        return m;
    }

    public EduMaterialDO updateMaterial(EduMaterialDO m) {
        EduMaterialDO exist = Db.getById(m.getId(), EduMaterialDO.class);
        required(exist);
        m.setClassId(exist.getClassId());
        Db.updateById(m);
        return m;
    }

    public void deleteMaterial(String id) {
        Db.removeById(id, EduMaterialFileDO.class);
        Db.removeById(id, EduMaterialDO.class);
    }

    private void removeMaterialFilesOfClass(String classId) {
        Db.lambdaQuery(EduMaterialDO.class).eq(EduMaterialDO::getClassId, classId).list()
            .forEach(m -> Db.removeById(m.getId(), EduMaterialFileDO.class));
    }

    /**
     * 把上传文件流式写入 MySQL（不经全量 byte[] 缓冲），并把资料的播放/下载地址指向 Java 后端接口。
     */
    public EduMaterialDO saveMaterialFile(String materialId, String fileName, String mimeType,
        java.io.InputStream content, long size) {
        EduMaterialDO material = Db.getById(materialId, EduMaterialDO.class);
        required(material);
        try (java.sql.Connection conn = dataSource.getConnection()) {
            try (java.sql.PreparedStatement del = conn
                .prepareStatement("DELETE FROM edu_material_file WHERE material_id = ?")) {
                del.setString(1, materialId);
                del.executeUpdate();
            }
            String sql = "INSERT INTO edu_material_file (material_id, file_name, mime_type, "
                + "file_size, content, created_at) VALUES (?,?,?,?,?,?)";
            try (java.sql.PreparedStatement ps = conn.prepareStatement(sql)) {
                ps.setString(1, materialId);
                ps.setString(2, fileName);
                ps.setString(3, mimeType);
                ps.setLong(4, size);
                ps.setBinaryStream(5, content, size);
                ps.setLong(6, System.currentTimeMillis());
                ps.executeUpdate();
            }
        } catch (java.sql.SQLException e) {
            throw new EduException(EduError.PARAM, "保存资料文件失败");
        }

        String url = "/edu/materials/" + materialId + "/file";
        material.setVideo(url);
        material.setFileUrl(url);
        material.setMimeType(mimeType);
        material.setFileSize(size);
        material.setFileType(fileTypeOf(mimeType));
        material.setSize(formatSize(size));
        Db.updateById(material);
        return material;
    }

    /**
     * 读取资料文件元信息（不含 content BLOB，避免大文件整体进内存）。
     */
    public EduMaterialFileDO getMaterialFile(String materialId) {
        EduMaterialFileDO file = Db.lambdaQuery(EduMaterialFileDO.class)
            .select(EduMaterialFileDO::getMaterialId, EduMaterialFileDO::getFileName,
                EduMaterialFileDO::getMimeType, EduMaterialFileDO::getFileSize)
            .eq(EduMaterialFileDO::getMaterialId, materialId).one();
        if (file == null) {
            throw new EduException(EduError.PARAM, "资料文件不存在");
        }
        return file;
    }

    /**
     * 把资料文件 BLOB 流式写入响应输出流（逐流拷贝，不在业务层组装全量 byte[]）。
     */
    public void writeMaterialFileContent(String materialId, java.io.OutputStream out) {
        String sql = "SELECT content FROM edu_material_file WHERE material_id = ?";
        try (java.sql.Connection conn = dataSource.getConnection();
            java.sql.PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, materialId);
            try (java.sql.ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new EduException(EduError.PARAM, "资料文件不存在");
                }
                try (java.io.InputStream in = rs.getBinaryStream(1)) {
                    if (in == null) {
                        return;
                    }
                    in.transferTo(out);
                }
            }
        } catch (java.sql.SQLException e) {
            throw new EduException(EduError.PARAM, "读取资料文件失败");
        } catch (java.io.IOException e) {
            throw new EduException(EduError.PARAM, "写出资料文件失败");
        }
    }

    private String fileTypeOf(String mimeType) {
        if (mimeType == null) {
            return "other";
        }
        if (mimeType.startsWith("video/")) {
            return "video";
        }
        if (mimeType.startsWith("audio/")) {
            return "audio";
        }
        if (mimeType.contains("pdf")) {
            return "pdf";
        }
        return "slides";
    }

    private String formatSize(long bytes) {
        if (bytes < 1024) {
            return bytes + " B";
        }
        if (bytes < 1024 * 1024) {
            return Math.round(bytes / 1024.0) + " KB";
        }
        return Math.round(bytes / 1024.0 / 1024.0) + " MB";
    }

    public List<EduMaterialDO> listMaterials(String classId, String course, String chapter,
        String point, String type, String kw, boolean student, String studentId, String teacherId) {
        LambdaQueryWrapper<EduMaterialDO> q = Wrappers.lambdaQuery(EduMaterialDO.class);
        if (student) {
            q.eq(EduMaterialDO::getClassId,
                StrUtil.isBlank(studentId) ? "__none__" : studentId);
        } else if (StrUtil.isNotBlank(teacherId)) {
            List<String> ownClasses = classIdsOfTeacher(teacherId);
            if (StrUtil.isNotBlank(classId)) {
                requireOwnClass(teacherId, classId);
                q.eq(EduMaterialDO::getClassId, classId);
            } else {
                q.in(EduMaterialDO::getClassId,
                    ownClasses.isEmpty() ? List.of("__none__") : ownClasses);
            }
        } else if (StrUtil.isNotBlank(classId)) {
            q.eq(EduMaterialDO::getClassId, classId);
        }
        if (StrUtil.isNotBlank(point)) {
            q.eq(EduMaterialDO::getCat, point);
        }
        if (StrUtil.isNotBlank(type)) {
            q.eq(EduMaterialDO::getType, type);
        }
        if (StrUtil.isNotBlank(kw)) {
            q.like(EduMaterialDO::getName, kw);
        }
        return Db.list(q);
    }

    /* ==================== 题库 / 试卷 ==================== */

    /* ==================== 试卷 / 题目热点缓存（交卷判分读缓存） ==================== */

    /** 交卷高峰全班共用同一份试卷：试卷/题目按 paperId 短 TTL 缓存，写操作立即失效 */
    public EduPaperDO getPaperCached(String id) {
        RBucket<String> bucket = top.continew.starter.cache.redisson.util.RedisUtils.getClient()
            .getBucket(PAPER_CACHE_PREFIX + id);
        String cached = bucket.get();
        if (StrUtil.isNotBlank(cached)) {
            return JSONUtil.toBean(cached, EduPaperDO.class);
        }
        EduPaperDO paper = getPaper(id);
        bucket.set(JSONUtil.toJsonStr(paper), java.time.Duration.ofMinutes(10));
        return paper;
    }

    /**
     * 读取试卷题目（个人命名空间），交卷判分使用，避免全班同时交卷重复查题。
     */
    public List<EduQuestionDO> listQuestionsOfPaperCached(String paperId, String studentId) {
        RBucket<String> bucket = top.continew.starter.cache.redisson.util.RedisUtils.getClient()
            .getBucket(PAPER_QUESTIONS_CACHE_PREFIX + studentId + ":" + paperId);
        String cached = bucket.get();
        if (StrUtil.isNotBlank(cached)) {
            return JSONUtil.toList(cached, EduQuestionDO.class);
        }
        List<EduQuestionDO> questions = listQuestions(studentId, paperId, null, null, null, true,
            studentId, null);
        bucket.set(JSONUtil.toJsonStr(questions), java.time.Duration.ofMinutes(10));
        return questions;
    }

    private void invalidatePaperCache() {
        top.continew.starter.cache.redisson.util.RedisUtils.getClient().getKeys()
            .deleteByPattern(PAPER_CACHE_PREFIX + "*");
        top.continew.starter.cache.redisson.util.RedisUtils.getClient().getKeys()
            .deleteByPattern(PAPER_QUESTIONS_CACHE_PREFIX + "*");
    }

    public EduQuestionDO addQuestion(EduQuestionDO question) {
        if (question.getPublished() == null) {
            question.setPublished(0);
        }
        Db.save(question);
        invalidatePaperCache();
        return question;
    }

    public int batchAddQuestions(String classId, List<EduQuestionDO> questions) {
        int added = 0;
        for (EduQuestionDO q : questions) {
            q.setId(null);
            q.setClassId(classId);
            q.setPublished(0);
            Db.save(q);
            added++;
        }
        invalidatePaperCache();
        return added;
    }

    public EduQuestionDO updateQuestion(EduQuestionDO question) {
        EduQuestionDO exist = Db.getById(question.getId(), EduQuestionDO.class);
        required(exist);
        question.setClassId(exist.getClassId());
        Db.updateById(question);
        invalidatePaperCache();
        return question;
    }

    public void deleteQuestion(String id) {
        Db.removeById(id, EduQuestionDO.class);
        invalidatePaperCache();
    }

    public List<EduQuestionDO> listQuestions(String classId, String paperId, String type,
        String difficulty, String kw, boolean student, String studentId, String teacherId) {
        return Db.list(buildQuestionQuery(classId, paperId, type, difficulty, kw, student,
            studentId, teacherId));
    }

    /**
     * 题目分页查询：过滤条件下推 SQL，LIMIT 分页，避免全表加载后内存截取。
     */
    public com.baomidou.mybatisplus.core.metadata.IPage<EduQuestionDO> pageQuestions(String classId,
        String paperId, String type, String difficulty, String kw, boolean student,
        String studentId, String teacherId, Integer page, Integer size) {
        LambdaQueryWrapper<EduQuestionDO> q = buildQuestionQuery(classId, paperId, type,
            difficulty, kw, student, studentId, teacherId);
        if (page != null && size != null && page > 0 && size > 0) {
            return Db.page(new Page<>(page, size), q);
        }
        List<EduQuestionDO> all = Db.list(q);
        Page<EduQuestionDO> p = new Page<>();
        p.setRecords(all);
        p.setTotal(all.size());
        return p;
    }

    private LambdaQueryWrapper<EduQuestionDO> buildQuestionQuery(String classId, String paperId,
        String type, String difficulty, String kw, boolean student, String studentId,
        String teacherId) {
        LambdaQueryWrapper<EduQuestionDO> q = Wrappers.lambdaQuery(EduQuestionDO.class);
        if (student) {
            q.eq(EduQuestionDO::getClassId,
                StrUtil.isBlank(studentId) ? "__none__" : studentId);
        } else if (StrUtil.isNotBlank(teacherId)) {
            List<String> ownClasses = classIdsOfTeacher(teacherId);
            if (StrUtil.isNotBlank(classId)) {
                requireOwnClass(teacherId, classId);
                q.eq(EduQuestionDO::getClassId, classId);
            } else {
                q.in(EduQuestionDO::getClassId,
                    ownClasses.isEmpty() ? List.of("__none__") : ownClasses);
            }
        } else if (StrUtil.isNotBlank(classId)) {
            q.eq(EduQuestionDO::getClassId, classId);
        }
        if (StrUtil.isNotBlank(paperId)) {
            q.eq(EduQuestionDO::getPaper, paperId);
        }
        if (StrUtil.isNotBlank(type)) {
            q.eq(EduQuestionDO::getType, type);
        }
        if (StrUtil.isNotBlank(difficulty)) {
            q.eq(EduQuestionDO::getDifficulty, difficulty);
        }
        if (StrUtil.isNotBlank(kw)) {
            q.like(EduQuestionDO::getStem, kw);
        }
        return q;
    }

    public List<EduPaperDO> listPapers(String classId, String ownerId, boolean student,
        String studentId, String teacherId) {
        return Db.list(buildPaperQuery(classId, ownerId, student, studentId, teacherId));
    }

    /**
     * 试卷分页查询：过滤条件下推 SQL，LIMIT 分页。
     */
    public com.baomidou.mybatisplus.core.metadata.IPage<EduPaperDO> pagePapers(String classId,
        String ownerId, boolean student, String studentId, String teacherId, Integer page,
        Integer size) {
        LambdaQueryWrapper<EduPaperDO> q = buildPaperQuery(classId, ownerId, student, studentId,
            teacherId);
        if (page != null && size != null && page > 0 && size > 0) {
            return Db.page(new Page<>(page, size), q);
        }
        List<EduPaperDO> all = Db.list(q);
        Page<EduPaperDO> p = new Page<>();
        p.setRecords(all);
        p.setTotal(all.size());
        return p;
    }

    private LambdaQueryWrapper<EduPaperDO> buildPaperQuery(String classId, String ownerId,
        boolean student, String studentId, String teacherId) {
        LambdaQueryWrapper<EduPaperDO> q = Wrappers.lambdaQuery(EduPaperDO.class);
        if (student) {
            String own = StrUtil.isBlank(studentId) ? "__none__" : studentId;
            q.and(w -> w.eq(EduPaperDO::getClassId, own).or().eq(EduPaperDO::getOwnerId, own));
        } else if (StrUtil.isNotBlank(teacherId)) {
            List<String> ownClasses = classIdsOfTeacher(teacherId);
            if (StrUtil.isNotBlank(classId)) {
                requireOwnClass(teacherId, classId);
                q.eq(EduPaperDO::getClassId, classId);
            } else {
                q.in(EduPaperDO::getClassId,
                    ownClasses.isEmpty() ? List.of("__none__") : ownClasses);
            }
            if (StrUtil.isNotBlank(ownerId)) {
                q.eq(EduPaperDO::getOwnerId, ownerId);
            }
        } else {
            if (StrUtil.isNotBlank(classId)) {
                q.eq(EduPaperDO::getClassId, classId);
            }
            if (StrUtil.isNotBlank(ownerId)) {
                q.eq(EduPaperDO::getOwnerId, ownerId);
            }
        }
        return q;
    }

    public EduPaperDO addPaper(EduPaperDO paper) {
        if (paper.getPublished() == null) {
            paper.setPublished(0);
        }
        Db.save(paper);
        return paper;
    }

    public EduPaperDO updatePaper(EduPaperDO paper) {
        EduPaperDO exist = Db.getById(paper.getId(), EduPaperDO.class);
        required(exist);
        paper.setClassId(exist.getClassId());
        paper.setOwnerId(exist.getOwnerId());
        Db.updateById(paper);
        invalidatePaperCache();
        return paper;
    }

    public void deletePaper(String id) {
        Db.removeById(id, EduPaperDO.class);
        invalidatePaperCache();
    }

    public EduPaperDO getPaper(String id) {
        EduPaperDO p = Db.getById(id, EduPaperDO.class);
        if (p == null) {
            throw new EduException(EduError.NOT_FOUND_PAPER, EduError.MSG_NOT_FOUND_PAPER);
        }
        return p;
    }

    /* ==================== 单条数据权限校验 ==================== */

    public EduMaterialDO getMaterial(String id, boolean student, String studentId,
        String teacherId) {
        EduMaterialDO m = Db.getById(id, EduMaterialDO.class);
        required(m);
        if (student) {
            requirePersonal(studentId, m.getClassId(), "资料");
        } else if (StrUtil.isNotBlank(teacherId)) {
            requireOwnClass(teacherId, m.getClassId());
        }
        return m;
    }

    public EduQuestionDO getQuestion(String id, boolean student, String studentId,
        String teacherId) {
        EduQuestionDO q = Db.getById(id, EduQuestionDO.class);
        required(q);
        if (student) {
            requirePersonal(studentId, q.getClassId(), "题目");
        } else if (StrUtil.isNotBlank(teacherId)) {
            requireOwnClass(teacherId, q.getClassId());
        }
        return q;
    }

    public EduPaperDO getPaper(String id, boolean student, String studentId, String teacherId) {
        EduPaperDO p = getPaper(id);
        if (student) {
            String own = StrUtil.isBlank(studentId) ? "__none__" : studentId;
            if (!own.equals(p.getClassId()) && !own.equals(p.getOwnerId())) {
                throw new EduException(EduError.FORBIDDEN, "只能访问自己的试卷");
            }
        } else if (StrUtil.isNotBlank(teacherId)) {
            requireOwnClass(teacherId, p.getClassId());
        }
        return p;
    }

    public void requireOwnCourse(String teacherId, String id) {
        EduCourseDO e = Db.getById(id, EduCourseDO.class);
        required(e);
        requireOwnClass(teacherId, e.getClassId());
    }

    public void requireOwnChapter(String teacherId, String id) {
        EduChapterDO e = Db.getById(id, EduChapterDO.class);
        required(e);
        requireOwnClass(teacherId, e.getClassId());
    }

    public void requireOwnPoint(String teacherId, String id) {
        EduPointDO e = Db.getById(id, EduPointDO.class);
        required(e);
        requireOwnClass(teacherId, e.getClassId());
    }

    public void requireOwnMaterial(String teacherId, String id) {
        EduMaterialDO e = Db.getById(id, EduMaterialDO.class);
        required(e);
        requireOwnClass(teacherId, e.getClassId());
    }

    public void requireOwnQuestion(String teacherId, String id) {
        EduQuestionDO e = Db.getById(id, EduQuestionDO.class);
        required(e);
        requireOwnClass(teacherId, e.getClassId());
    }

    public void requireOwnPaper(String teacherId, String id) {
        requireOwnClass(teacherId, getPaper(id).getClassId());
    }

    private void requirePersonal(String studentId, String ownerScope, String label) {
        String own = StrUtil.isBlank(studentId) ? "__none__" : studentId;
        if (!own.equals(ownerScope)) {
            throw new EduException(EduError.FORBIDDEN, "只能访问自己的" + label);
        }
    }

    /* ==================== 师生个人资料 ==================== */

    public Map<String, Object> profile() {
        String role = EduContext.role();
        if ("teacher".equals(role)) {
            EduTeacherDO t = Db.getById(EduContext.requireTeacherId(), EduTeacherDO.class);
            required(t);
            return Map.of("role", "teacher", "id", t.getId(), "name",
                t.getName() == null ? "" : t.getName(),
                "username", t.getUsername() == null ? "" : t.getUsername(),
                "email", "", "gender", t.getGender() == null ? 1 : t.getGender());
        }
        EduStudentDO s = Db.getById(EduContext.requireStudentId(), EduStudentDO.class);
        required(s);
        return Map.of("role", "student", "id", s.getId(), "name",
            s.getName() == null ? "" : s.getName(),
            "email", s.getEmail() == null ? "" : s.getEmail(),
            "classId", s.getClassId() == null ? "" : s.getClassId(),
            "gender", s.getGender() == null ? 1 : s.getGender());
    }

    public Map<String, Object> updateProfile(String name, Integer gender) {
        if (StrUtil.isBlank(name)) {
            throw new EduException(EduError.PARAM, "姓名不能为空");
        }
        if (gender == null || (gender != 1 && gender != 2)) {
            throw new EduException(EduError.PARAM, "性别无效");
        }
        String role = EduContext.role();
        if ("teacher".equals(role)) {
            EduTeacherDO t = Db.getById(EduContext.requireTeacherId(), EduTeacherDO.class);
            required(t);
            t.setName(name);
            t.setGender(gender);
            Db.updateById(t);
            return Map.of("role", "teacher", "name", name, "gender", gender);
        }
        EduStudentDO s = Db.getById(EduContext.requireStudentId(), EduStudentDO.class);
        required(s);
        s.setName(name);
        s.setGender(gender);
        Db.updateById(s);
        return Map.of("role", "student", "name", name, "gender", gender);
    }

    /* ==================== 公告 ==================== */

    /**
     * 教学端公告统一读取系统公告表 sys_notice，只返回已发布且面向所有人的公告。
     * 这样管理端一次发布，管理端、教师端、学生端看到的是同一条数据。
     */
    public List<EduNoticeDO> listNotices(String scope) {
        LambdaQueryWrapper<NoticeDO> q = Wrappers.lambdaQuery(NoticeDO.class);
        q.eq(NoticeDO::getStatus, NoticeStatusEnum.PUBLISHED)
            .eq(NoticeDO::getNoticeScope, NoticeScopeEnum.ALL);
        return Db.list(q).stream()
            .sorted((a, b) -> Long.compare(
                b.getPublishTime() == null ? 0L
                    : b.getPublishTime().atZone(java.time.ZoneId.systemDefault()).toInstant()
                        .toEpochMilli(),
                a.getPublishTime() == null ? 0L
                    : a.getPublishTime().atZone(java.time.ZoneId.systemDefault()).toInstant()
                        .toEpochMilli()))
            .map(n -> {
                EduNoticeDO e = new EduNoticeDO();
                e.setId(String.valueOf(n.getId()));
                e.setTitle(n.getTitle());
                e.setType(noticeTypeName(n.getType()));
                e.setContent(n.getContent());
                e.setCreateUserString("系统管理员");
                e.setNoticeScope("1");
                e.setNoticeMethods(n.getNoticeMethods() == null ? "" : n.getNoticeMethods().stream()
                    .map(String::valueOf).collect(Collectors.joining(",")));
                e.setStatus("3");
                e.setIsTiming(Boolean.TRUE.equals(n.getIsTiming()) ? 1 : 0);
                e.setPublishTime(n.getPublishTime() == null ? 0L
                    : n.getPublishTime().atZone(java.time.ZoneId.systemDefault()).toInstant()
                        .toEpochMilli());
                return e;
            })
            .collect(Collectors.toList());
    }

    private String noticeTypeName(String type) {
        if ("2".equals(type))
            return "通知";
        if ("3".equals(type))
            return "资源更新";
        return "公告";
    }

    public List<EduNoticeDO> listNoticesAdmin(String keyword, String type, String status) {
        LambdaQueryWrapper<EduNoticeDO> q = Wrappers.lambdaQuery(EduNoticeDO.class);
        if (StrUtil.isNotBlank(keyword)) {
            q.like(EduNoticeDO::getTitle, keyword);
        }
        if (StrUtil.isNotBlank(type)) {
            q.eq(EduNoticeDO::getType, type);
        }
        if (StrUtil.isNotBlank(status)) {
            q.eq(EduNoticeDO::getStatus, status);
        }
        return Db.list(q);
    }

    public EduNoticeDO addNotice(EduNoticeDO n) {
        Db.save(n);
        return n;
    }

    public EduNoticeDO updateNotice(EduNoticeDO n) {
        required(Db.getById(n.getId(), EduNoticeDO.class));
        Db.updateById(n);
        return n;
    }

    public void deleteNotice(String id) {
        Db.removeById(id, EduNoticeDO.class);
    }

    public EduNoticeDO publishNotice(String id, String status) {
        EduNoticeDO n = Db.getById(id, EduNoticeDO.class);
        required(n);
        n.setStatus(status);
        if ("3".equals(status) && n.getPublishTime() == null) {
            n.setPublishTime(System.currentTimeMillis());
        }
        Db.updateById(n);
        return n;
    }

    /* ==================== 教师同步到本班学生 ==================== */

    /**
     * 把教师个人库复制到本班每个学生的独立命名空间，而不是仅翻转 published 标记。
     *
     * <p>未选班级时按教师名下所有班级分别同步，每名学生只接收自己所在班级的资料，
     * 绝不把多班资料合并发给同一名学生。</p>
     *
     * @return 本次同步的学生数
     */
    @org.springframework.transaction.annotation.Transactional(rollbackFor = Exception.class)
    public int syncToStudents(String teacherId, String classId) {
        List<String> sourceClassIds;
        if (StrUtil.isNotBlank(classId)) {
            requireOwnClass(teacherId, classId);
            sourceClassIds = List.of(classId);
        } else {
            sourceClassIds = classIdsOfTeacher(teacherId);
        }
        if (sourceClassIds.isEmpty()) {
            return 0;
        }
        List<EduStudentDO> students = Db.lambdaQuery(EduStudentDO.class)
            .in(EduStudentDO::getClassId, sourceClassIds).list();
        int synced = 0;
        for (EduStudentDO student : students) {
            String studentId = student.getId();
            String ownClassId = student.getClassId();
            if (StrUtil.isBlank(studentId) || !sourceClassIds.contains(ownClassId)) {
                continue;
            }
            syncOneStudent(studentId, List.of(ownClassId));
            synced++;
        }
        return synced;
    }

    private void syncOneStudent(String studentId, List<String> sourceClassIds) {
        List<EduCourseDO> courses = Db.lambdaQuery(EduCourseDO.class)
            .in(EduCourseDO::getClassId, sourceClassIds).list();
        List<EduChapterDO> chapters = Db.lambdaQuery(EduChapterDO.class)
            .in(EduChapterDO::getClassId, sourceClassIds).list();
        List<EduPointDO> points = Db.lambdaQuery(EduPointDO.class)
            .in(EduPointDO::getClassId, sourceClassIds).list();
        List<EduMaterialDO> materials = Db.lambdaQuery(EduMaterialDO.class)
            .in(EduMaterialDO::getClassId, sourceClassIds).list();
        List<EduQuestionDO> questions = Db.lambdaQuery(EduQuestionDO.class)
            .in(EduQuestionDO::getClassId, sourceClassIds).list();
        List<EduPaperDO> papers = Db.lambdaQuery(EduPaperDO.class)
            .in(EduPaperDO::getClassId, sourceClassIds).list();

        Map<String, String> courseMap = new LinkedHashMap<>();
        for (EduCourseDO source : courses) {
            String copiedId = copyId("course", studentId, source.getId());
            courseMap.put(source.getId(), copiedId);
            if (StrUtil.isNotBlank(source.getName())) {
                courseMap.putIfAbsent(source.getName(), copiedId);
            }
            EduCourseDO copy = new EduCourseDO();
            copy.setId(copiedId);
            copy.setClassId(studentId);
            copy.setName(source.getName());
            Db.saveOrUpdate(copy);
        }

        Map<String, String> chapterMap = new LinkedHashMap<>();
        for (EduChapterDO source : chapters) {
            String copiedId = copyId("chapter", studentId, source.getId());
            chapterMap.put(source.getId(), copiedId);
            if (StrUtil.isNotBlank(source.getName())) {
                chapterMap.putIfAbsent(source.getName(), copiedId);
            }
            EduChapterDO copy = new EduChapterDO();
            copy.setId(copiedId);
            copy.setClassId(studentId);
            copy.setCourse(remap(courseMap, source.getCourse()));
            copy.setName(source.getName());
            Db.saveOrUpdate(copy);
        }

        Map<String, String> pointMap = new LinkedHashMap<>();
        for (EduPointDO source : points) {
            String copiedId = copyId("point", studentId, source.getId());
            pointMap.put(source.getId(), copiedId);
            if (StrUtil.isNotBlank(source.getName())) {
                pointMap.putIfAbsent(source.getName(), copiedId);
            }
            EduPointDO copy = new EduPointDO();
            copy.setId(copiedId);
            copy.setClassId(studentId);
            copy.setChapter(remap(chapterMap, source.getChapter()));
            copy.setName(source.getName());
            Db.saveOrUpdate(copy);
        }

        for (EduMaterialDO source : materials) {
            EduMaterialDO copy = new EduMaterialDO();
            copy.setId(copyId("material", studentId, source.getId()));
            copy.setClassId(studentId);
            copy.setCat(remap(pointMap, source.getCat()));
            copy.setType(source.getType());
            copy.setName(source.getName());
            copy.setSize(source.getSize());
            copy.setDate(source.getDate());
            copy.setContent(source.getContent());
            copy.setVideo(source.getVideo());
            copy.setDur(source.getDur());
            copy.setFileId(source.getFileId());
            copy.setFileUrl(source.getFileUrl());
            copy.setMimeType(source.getMimeType());
            copy.setFileType(source.getFileType());
            copy.setFileSize(source.getFileSize());
            copy.setCoverUrl(source.getCoverUrl());
            copy.setDurationSec(source.getDurationSec());
            copy.setSortNo(source.getSortNo());
            copy.setPublished(1);
            Db.saveOrUpdate(copy);
            copyMaterialFile(source.getId(), copy.getId());
        }

        Map<String, String> paperMap = new LinkedHashMap<>();
        for (EduPaperDO source : papers) {
            String copiedId = copyId("paper", studentId, source.getId());
            paperMap.put(source.getId(), copiedId);
            if (StrUtil.isNotBlank(source.getName())) {
                paperMap.putIfAbsent(source.getName(), copiedId);
            }
            List<String> oldQuestionIds = StrUtil.isBlank(source.getIds()) ? List.of()
                : JSONUtil.toList(source.getIds(), String.class);
            List<String> newQuestionIds = oldQuestionIds.stream()
                .map(id -> copyId("question", studentId, id)).collect(Collectors.toList());
            EduPaperDO copy = new EduPaperDO();
            copy.setId(copiedId);
            copy.setClassId(studentId);
            copy.setName(source.getName());
            copy.setSubject(source.getSubject());
            copy.setFileId(source.getFileId());
            copy.setDate(source.getDate());
            copy.setIds(JSONUtil.toJsonStr(newQuestionIds));
            copy.setOwnerId(studentId);
            copy.setPublished(1);
            Db.saveOrUpdate(copy);
        }

        Map<String, String> questionMap = new LinkedHashMap<>();
        for (EduQuestionDO source : questions) {
            String copiedId = copyId("question", studentId, source.getId());
            questionMap.put(source.getId(), copiedId);
            EduQuestionDO copy = new EduQuestionDO();
            copy.setId(copiedId);
            copy.setClassId(studentId);
            copy.setPaper(remap(paperMap, source.getPaper()));
            copy.setType(source.getType());
            copy.setPoint(remap(pointMap, source.getPoint()));
            copy.setDifficulty(source.getDifficulty());
            copy.setScore(source.getScore());
            copy.setStem(source.getStem());
            copy.setOptions(source.getOptions());
            copy.setAnswer(source.getAnswer());
            copy.setAnalysis(source.getAnalysis());
            copy.setImages(source.getImages());
            copy.setAttachments(source.getAttachments());
            copy.setPublished(1);
            Db.saveOrUpdate(copy);
        }
    }

    private void copyMaterialFile(String sourceMaterialId, String targetMaterialId) {
        EduMaterialFileDO source = Db.getById(sourceMaterialId, EduMaterialFileDO.class);
        if (source == null) {
            return;
        }
        EduMaterialFileDO copy = new EduMaterialFileDO();
        copy.setMaterialId(targetMaterialId);
        copy.setFileName(source.getFileName());
        copy.setMimeType(source.getMimeType());
        copy.setFileSize(source.getFileSize());
        copy.setContent(source.getContent());
        copy.setCreatedAt(System.currentTimeMillis());
        Db.saveOrUpdate(copy);
    }

    /**
     * 由来源 ID + 学生 ID 生成稳定副本 ID，重复同步覆盖同一条副本而不是新增重复数据。
     */
    private String copyId(String type, String studentId, String sourceId) {
        String seed = type + "|" + studentId + "|" + sourceId;
        return UUID.nameUUIDFromBytes(seed.getBytes(StandardCharsets.UTF_8)).toString().replace(
            "-", "");
    }

    private String remap(Map<String, String> map, String value) {
        return StrUtil.isBlank(value) ? value : map.getOrDefault(value, value);
    }

    /* ==================== 整块同步（兼容） ==================== */

    public void syncClasses(List<EduClassDO> classes) {
        if (classes == null) {
            return;
        }
        for (EduClassDO c : classes) {
            if (c.getId() != null && Db.getById(c.getId(), EduClassDO.class) != null) {
                Db.updateById(c);
            } else {
                c.setId(null);
                Db.save(c);
            }
        }
    }

    public void syncClasses(List<EduClassDO> classes, String teacherId) {
        if (classes == null) {
            return;
        }
        for (EduClassDO c : classes) {
            if (StrUtil.isBlank(c.getId())) {
                c.setId(null);
                c.setTeacherId(teacherId);
                Db.save(c);
            } else {
                requireOwnClass(teacherId, c.getId());
                c.setTeacherId(teacherId);
                Db.updateById(c);
            }
        }
    }

    public void syncKb(List<EduCourseDO> courses, List<EduChapterDO> chapters,
        List<EduPointDO> points, List<EduMaterialDO> mats) {
        saveAll(courses, EduCourseDO.class);
        saveAll(chapters, EduChapterDO.class);
        saveAll(points, EduPointDO.class);
        saveAll(mats, EduMaterialDO.class);
    }

    public void syncKb(List<EduCourseDO> courses, List<EduChapterDO> chapters,
        List<EduPointDO> points, List<EduMaterialDO> mats, String teacherId) {
        requireOwnClasses(teacherId, courses == null ? List.of()
            : courses.stream().map(EduCourseDO::getClassId).collect(Collectors.toList()),
            chapters == null ? List.of()
                : chapters.stream().map(EduChapterDO::getClassId).collect(Collectors.toList()),
            points == null ? List.of()
                : points.stream().map(EduPointDO::getClassId).collect(Collectors.toList()),
            mats == null ? List.of()
                : mats.stream().map(EduMaterialDO::getClassId).collect(Collectors.toList()));
        syncKb(courses, chapters, points, mats);
    }

    public void syncQuestions(List<EduQuestionDO> questions, List<EduPaperDO> papers) {
        saveAll(questions, EduQuestionDO.class);
        saveAll(papers, EduPaperDO.class);
        invalidatePaperCache();
    }

    public void syncQuestions(List<EduQuestionDO> questions, List<EduPaperDO> papers,
        String teacherId) {
        requireOwnClasses(teacherId, questions == null ? List.of()
            : questions.stream().map(EduQuestionDO::getClassId).collect(Collectors.toList()),
            papers == null ? List.of()
                : papers.stream().map(EduPaperDO::getClassId).collect(Collectors.toList()));
        syncQuestions(questions, papers);
    }

    public void syncRecords(List<EduRecordDO> records) {
        saveAll(records, EduRecordDO.class);
    }

    public void syncRecords(List<EduRecordDO> records, String teacherId) {
        requireOwnClasses(teacherId, records == null ? List.of()
            : records.stream().map(EduRecordDO::getClassId).collect(Collectors.toList()));
        syncRecords(records);
    }

    @SafeVarargs
    private final void requireOwnClasses(String teacherId, List<String>... groups) {
        for (List<String> group : groups) {
            if (group == null) {
                continue;
            }
            for (String classId : group) {
                requireOwnClass(teacherId, classId);
            }
        }
    }

    private <T> void saveAll(List<T> list, Class<T> clazz) {
        if (list == null) {
            return;
        }
        for (T item : list) {
            Db.saveOrUpdate(item);
        }
    }

    /* ==================== 工具 ==================== */

    private EduClassDO requireClass(String id) {
        EduClassDO c = Db.getById(id, EduClassDO.class);
        required(c);
        return c;
    }

    private EduStudentDO requireStudent(String id) {
        EduStudentDO s = Db.getById(id, EduStudentDO.class);
        required(s);
        return s;
    }

    private void required(Object o) {
        if (o == null) {
            throw new EduException(EduError.PARAM, "数据不存在");
        }
    }

    private List<EduNoticeDO> publishedNotices(String role) {
        return listNotices(role);
    }
}
