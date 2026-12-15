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

package top.continew.admin.edu.util;

import cn.dev33.satoken.stp.StpUtil;
import com.baomidou.mybatisplus.extension.toolkit.Db;
import top.continew.admin.edu.constant.EduError;
import top.continew.admin.edu.exception.EduException;
import top.continew.admin.edu.model.entity.EduStudentDO;
import top.continew.admin.edu.model.entity.EduTeacherDO;
import top.continew.admin.manage.role.model.entity.RoleDO;
import top.continew.admin.manage.user.model.entity.UserRoleDO;
import top.continew.admin.manage.user.model.entity.user.UserDO;

/**
 * 教学端身份上下文。
 *
 * <p>三套认证隔离策略：管理端沿用框架默认数字登录 ID；教师端登录 ID 形如 {@code T_xxx}；
 * 学生端形如 {@code S_xxx}。这样可在复用框架 Sa-Token 拦截器的同时，按前缀严格区分身份，
 * 防止学生令牌访问教师接口（返回 1003）。</p>
 *
 * @author continew
 * @since 1.0.0
 */
public final class EduContext {

    public static final String TEACHER_PREFIX = "T_";
    public static final String STUDENT_PREFIX = "S_";

    private EduContext() {
    }

    /**
     * 获取当前登录 ID（字符串），未登录抛 1002。
     */
    public static String requireLoginId() {
        try {
            Object id = StpUtil.getLoginId();
            return String.valueOf(id);
        } catch (Exception e) {
            throw new EduException(EduError.UNAUTHORIZED, EduError.MSG_UNAUTHORIZED);
        }
    }

    /**
     * 获取教师账号 ID，身份不符抛 1003。
     */
    public static String requireTeacherId() {
        String id = requireLoginId();
        if (!id.startsWith(TEACHER_PREFIX)) {
            throw new EduException(EduError.FORBIDDEN, EduError.MSG_FORBIDDEN);
        }
        checkTeachingRole(id, TEACHER_PREFIX, "teacher");
        return id.substring(TEACHER_PREFIX.length());
    }

    /**
     * 获取学生 ID，身份不符抛 1003。
     */
    public static String requireStudentId() {
        String id = requireLoginId();
        if (!id.startsWith(STUDENT_PREFIX)) {
            throw new EduException(EduError.FORBIDDEN, EduError.MSG_FORBIDDEN);
        }
        checkTeachingRole(id, STUDENT_PREFIX, "student");
        return id.substring(STUDENT_PREFIX.length());
    }

    private static void checkTeachingRole(String loginId, String prefix, String roleCode) {
        String entityId = loginId.substring(prefix.length());
        String username;
        if (TEACHER_PREFIX.equals(prefix)) {
            EduTeacherDO teacher = Db.getById(entityId, EduTeacherDO.class);
            if (teacher == null) {
                throw new EduException(EduError.FORBIDDEN, EduError.MSG_FORBIDDEN);
            }
            username = teacher.getUsername();
        } else {
            EduStudentDO student = Db.getById(entityId, EduStudentDO.class);
            if (student == null) {
                throw new EduException(EduError.FORBIDDEN, EduError.MSG_FORBIDDEN);
            }
            username = student.getEmail();
        }
        UserDO user = Db.lambdaQuery(UserDO.class).eq(UserDO::getUsername, username).one();
        if (user == null) {
            return;
        }
        RoleDO role = Db.lambdaQuery(RoleDO.class).eq(RoleDO::getCode, roleCode).one();
        if (role == null || Db.lambdaQuery(UserRoleDO.class)
            .eq(UserRoleDO::getUserId, user.getId())
            .eq(UserRoleDO::getRoleId, role.getId())
            .one() == null) {
            throw new EduException(EduError.FORBIDDEN, EduError.MSG_FORBIDDEN);
        }
    }

    /**
     * 获取当前教学身份：teacher / student / 其它（管理端）。
     */
    public static String role() {
        String id = requireLoginId();
        if (id.startsWith(TEACHER_PREFIX)) {
            return "teacher";
        }
        if (id.startsWith(STUDENT_PREFIX)) {
            return "student";
        }
        return "admin";
    }

    /**
     * 是否教师或管理员（教师端接口允许管理端访问）。
     */
    public static boolean isTeacherOrAdmin() {
        String r = role();
        return "teacher".equals(r) || "admin".equals(r);
    }
}
