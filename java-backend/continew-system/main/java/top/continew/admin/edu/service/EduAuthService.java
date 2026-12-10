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

import cn.dev33.satoken.stp.StpUtil;
import cn.hutool.core.util.IdUtil;
import cn.hutool.core.util.RandomUtil;
import cn.hutool.crypto.digest.BCrypt;
import com.baomidou.mybatisplus.extension.toolkit.Db;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import top.continew.admin.edu.constant.EduError;
import top.continew.admin.edu.exception.EduException;
import top.continew.admin.edu.model.dto.EduResp;
import top.continew.admin.edu.model.entity.EduStudentDO;
import top.continew.admin.edu.model.entity.EduTeacherDO;
import top.continew.admin.edu.util.EduContext;
import top.continew.admin.common.enums.DisEnableStatusEnum;
import top.continew.admin.common.enums.GenderEnum;
import top.continew.admin.manage.role.model.entity.RoleDO;
import top.continew.admin.manage.user.model.entity.user.UserDO;
import top.continew.admin.manage.user.model.entity.UserRoleDO;
import top.continew.starter.cache.redisson.util.RedisUtils;
import top.continew.starter.captcha.graphic.core.GraphicCaptchaService;
import top.continew.starter.messaging.mail.util.MailUtils;

import java.time.Duration;
import java.util.HashMap;
import java.util.Map;

/**
 * 教学端认证服务（教师/学生三套隔离）。
 *
 * @author continew
 * @since 1.0.0
 */
@Service
@RequiredArgsConstructor
public class EduAuthService {

    private static final String CAPTCHA_PREFIX = "edu:captcha:";
    private static final String EMAIL_CODE_PREFIX = "edu:emailcode:";
    private static final String EMAIL_LIMIT_PREFIX = "edu:emaillimit:";

    private final GraphicCaptchaService graphicCaptchaService;
    private final EduConcurrencyGuard concurrencyGuard;

    /**
     * 生成图形验证码，返回 captchaId 与 base64 图片。
     */
    public EduResp.Captcha captcha() {
        String captchaId = IdUtil.fastUUID();
        com.wf.captcha.base.Captcha captcha = graphicCaptchaService.getCaptcha();
        RedisUtils.set(CAPTCHA_PREFIX + captchaId, captcha.text(), Duration.ofMinutes(5));
        return EduResp.Captcha.builder().captchaId(captchaId).image(captcha.toBase64()).build();
    }

    /**
     * 校验图形验证码，失败抛 1001。
     */
    public void checkCaptcha(String captchaId, String code) {
        String key = CAPTCHA_PREFIX + captchaId;
        Object cached = RedisUtils.get(key);
        if (cached == null || code == null || !String.valueOf(cached).equalsIgnoreCase(code)) {
            throw new EduException(EduError.PARAM, "验证码错误");
        }
        RedisUtils.delete(key);
    }

    /**
     * 教师登录。
     */
    public EduResp.Login teacherLogin(String username, String password, String captcha,
        String captchaId) {
        checkCaptcha(captchaId, captcha);
        EduTeacherDO teacher = Db.lambdaQuery(EduTeacherDO.class)
            .eq(EduTeacherDO::getUsername, username).one();
        if (teacher == null || password == null
            || !BCrypt.checkpw(password, teacher.getPassword())
            || !hasTeachingRole(username, "teacher")) {
            throw new EduException(EduError.PARAM, "账号或密码错误");
        }
        StpUtil.login(EduContext.TEACHER_PREFIX + teacher.getId());
        Map<String, Object> user = new HashMap<>(4);
        user.put("id", teacher.getId());
        user.put("username", teacher.getUsername());
        user.put("name", teacher.getName());
        return EduResp.Login.builder().token(StpUtil.getTokenValue()).user(user).build();
    }

    /**
     * 学生登录（email + password）。
     */
    public EduResp.Login studentLogin(String email, String password, String captcha,
        String captchaId) {
        checkCaptcha(captchaId, captcha);
        EduStudentDO student = findByEmail(email);
        if (student == null || password == null || (student.getPassword() != null
            && !BCrypt.checkpw(password, student.getPassword()))
            || !hasTeachingRole(email, "student")) {
            throw new EduException(EduError.PARAM, "邮箱或密码错误");
        }
        StpUtil.login(EduContext.STUDENT_PREFIX + student.getId());
        return EduResp.Login.builder().token(StpUtil.getTokenValue()).user(userOf(student)).build();
    }

    /**
     * 发送邮箱验证码（60s 频控）。
     */
    public EduResp.Success emailCode(String email) {
        String limitKey = EMAIL_LIMIT_PREFIX + email;
        Object limit = RedisUtils.get(limitKey);
        if (limit != null) {
            throw new EduException(EduError.RATE_LIMIT, "发送过于频繁，请稍后再试");
        }
        String code = RandomUtil.randomNumbers(6);
        try {
            MailUtils.sendHtml(email, "教学辅助系统邮箱验证码", """
                <div style="font-family:Arial,sans-serif;font-size:16px;color:#1f2937">
                  <p>您的注册验证码为：</p>
                  <p style="font-size:28px;font-weight:700;letter-spacing:4px">%s</p>
                  <p>验证码 5 分钟内有效，请勿泄露给他人。</p>
                </div>
                """.formatted(code));
        } catch (Exception e) {
            throw new EduException(EduError.PARAM, "邮件发送失败，请检查系统配置中的邮件服务");
        }
        RedisUtils.set(EMAIL_CODE_PREFIX + email, code, Duration.ofMinutes(5));
        RedisUtils.set(limitKey, "1", Duration.ofSeconds(60));
        return EduResp.Success.builder().success(true).expireIn(300).build();
    }

    /**
     * 学生注册。
     */
    public EduResp.Login register(String name, String email, String code, String password,
        String captcha, String captchaId) {
        concurrencyGuard.acquireRegister();
        try {
            checkCaptcha(captchaId, captcha);
            Object cached = RedisUtils.get(EMAIL_CODE_PREFIX + email);
            if (cached == null || code == null || !String.valueOf(cached).equals(code)) {
                throw new EduException(EduError.PARAM, "邮箱验证码错误");
            }
            if (findByEmail(email) != null) {
                throw new EduException(EduError.PARAM, "该邮箱已注册");
            }
            EduStudentDO student = new EduStudentDO();
            student.setName(name);
            student.setEmail(email);
            student.setPassword(BCrypt.hashpw(password));
            student.setPublished(0);
            student.setGender(1);
            Db.save(student);

            // 注册即建立学生身份：默认未加入班级，同时写入管理端用户列表，分类为学生
            UserDO existing = Db.lambdaQuery(UserDO.class).eq(UserDO::getUsername, email).one();
            if (existing == null) {
                UserDO user = new UserDO();
                user.setUsername(email);
                user.setNickname(name);
                user.setPassword(password);
                user.setEmail(email);
                user.setGender(GenderEnum.MALE);
                user.setStatus(DisEnableStatusEnum.ENABLE);
                user.setDeptId(1L);
                user.setIsSystem(false);
                user.setDescription("注册学生，未加入班级");
                Db.save(user);
                Db.save(new UserRoleDO(user.getId(), 11L));
            } else {
                Db.save(new UserRoleDO(existing.getId(), 11L));
            }

            StpUtil.login(EduContext.STUDENT_PREFIX + student.getId());
            return EduResp.Login.builder().token(StpUtil.getTokenValue()).user(userOf(student))
                .build();
        } catch (Exception e) {
            concurrencyGuard.rollbackRegister();
            throw e;
        }
    }

    /**
     * 刷新会话：Sa-Token 无感刷新由一次新的 login 完成（沿用当前 loginId）。
     */
    public EduResp.Login refresh() {
        Object loginId = StpUtil.getLoginId();
        StpUtil.login(loginId);
        Map<String, Object> user = new HashMap<>(4);
        String id = String.valueOf(loginId);
        if (id.startsWith(EduContext.TEACHER_PREFIX)) {
            EduTeacherDO teacher = Db.getById(id.substring(EduContext.TEACHER_PREFIX.length()),
                EduTeacherDO.class);
            if (teacher != null) {
                user.put("id", teacher.getId());
                user.put("username", teacher.getUsername());
                user.put("name", teacher.getName());
            }
        } else if (id.startsWith(EduContext.STUDENT_PREFIX)) {
            EduStudentDO student = Db.getById(id.substring(EduContext.STUDENT_PREFIX.length()),
                EduStudentDO.class);
            if (student != null) {
                user.putAll(userOf(student));
            }
        }
        return EduResp.Login.builder().token(StpUtil.getTokenValue()).user(user).build();
    }

    /**
     * 退出登录。
     */
    public void logout() {
        StpUtil.logout();
    }

    private boolean hasTeachingRole(String username, String roleCode) {
        UserDO user = Db.lambdaQuery(UserDO.class).eq(UserDO::getUsername, username).one();
        if (user == null) {
            return true;
        }
        RoleDO role = Db.lambdaQuery(RoleDO.class).eq(RoleDO::getCode, roleCode).one();
        if (role == null) {
            return false;
        }
        return Db.lambdaQuery(UserRoleDO.class)
            .eq(UserRoleDO::getUserId, user.getId())
            .eq(UserRoleDO::getRoleId, role.getId())
            .one() != null;
    }

    private EduStudentDO findByEmail(String email) {
        return Db.lambdaQuery(EduStudentDO.class).eq(EduStudentDO::getEmail, email).one();
    }

    private Map<String, Object> userOf(EduStudentDO student) {
        Map<String, Object> user = new HashMap<>(4);
        user.put("id", student.getId());
        user.put("name", student.getName());
        user.put("email", student.getEmail());
        user.put("classId", student.getClassId());
        user.put("gender", student.getGender() == null ? 1 : student.getGender());
        return user;
    }
}
