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

package top.continew.admin.student.login.controller;

import cn.dev33.satoken.annotation.SaIgnore;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import top.continew.admin.edu.model.dto.EduResp;
import top.continew.admin.edu.service.EduAuthService;
import top.continew.starter.ratelimiter.annotation.RateLimiter;
import top.continew.starter.ratelimiter.annotation.RateLimiters;
import top.continew.starter.ratelimiter.enums.LimitType;

import java.util.Map;
import java.util.concurrent.TimeUnit;

/**
 * 学生端认证 API
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "学生端认证 API")
@SaIgnore
@RestController
@RequiredArgsConstructor
@RequestMapping("/edu/student/auth")
public class StudentAuthController {

    private final EduAuthService authService;

    @Operation(summary = "图形验证码")
    @RateLimiter(name = "edu:auth:captcha:student:ip", rate = 30, interval = 1,
        unit = TimeUnit.MINUTES,
        type = LimitType.IP, message = "操作太频繁，请稍后再试")
    @GetMapping("/captcha")
    public EduResp.Captcha captcha() {
        return authService.captcha();
    }

    @Operation(summary = "邮箱验证码")
    @RateLimiters({
        @RateLimiter(name = "edu:auth:emailcode:student:ip", rate = 10, interval = 1,
            unit = TimeUnit.MINUTES,
            type = LimitType.IP, message = "验证码发送太频繁，请稍后再试"),
        @RateLimiter(name = "edu:auth:emailcode:student:account", key = "#body['email']", rate = 3,
            interval = 1, unit = TimeUnit.MINUTES, message = "验证码发送太频繁，请稍后再试")})
    @PostMapping("/email-code")
    public EduResp.Success emailCode(@RequestBody Map<String, Object> body) {
        return authService.emailCode(str(body.get("email")));
    }

    @Operation(summary = "登录")
    @RateLimiters({
        @RateLimiter(name = "edu:auth:login:student:ip", rate = 20, interval = 1,
            unit = TimeUnit.MINUTES,
            type = LimitType.IP, message = "登录太频繁，请稍后再试"),
        @RateLimiter(name = "edu:auth:login:student:account", key = "#body['email']", rate = 10,
            interval = 1, unit = TimeUnit.MINUTES, message = "登录太频繁，请稍后再试")})
    @PostMapping("/login")
    public EduResp.Login login(@RequestBody Map<String, Object> body) {
        return authService.studentLogin(str(body.get("email")), str(body.get("password")),
            str(body.get("captcha")), str(body.containsKey("captchaId") ? body.get("captchaId")
                : body.get("uuid")));
    }

    @Operation(summary = "刷新会话")
    @RateLimiter(name = "edu:auth:refresh:student:ip", rate = 60, interval = 1,
        unit = TimeUnit.MINUTES,
        type = LimitType.IP, message = "刷新太频繁，请稍后再试")
    @PostMapping("/refresh")
    public EduResp.Login refresh() {
        return authService.refresh();
    }

    @Operation(summary = "退出登录")
    @PostMapping("/logout")
    public void logout() {
        authService.logout();
    }

    private String str(Object v) {
        return v == null ? null : String.valueOf(v);
    }
}
