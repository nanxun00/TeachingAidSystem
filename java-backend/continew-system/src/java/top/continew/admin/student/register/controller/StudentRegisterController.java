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

package top.continew.admin.student.register.controller;

import cn.dev33.satoken.annotation.SaIgnore;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import top.continew.admin.edu.model.dto.EduResp;
import top.continew.admin.edu.service.EduAuthService;
import top.continew.starter.ratelimiter.annotation.RateLimiter;
import top.continew.starter.ratelimiter.enums.LimitType;

import java.util.Map;
import java.util.concurrent.TimeUnit;

/**
 * 学生注册 API
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "学生注册 API")
@SaIgnore
@RestController
@RequiredArgsConstructor
@RequestMapping("/edu/student/auth")
public class StudentRegisterController {

    private final EduAuthService authService;

    @Operation(summary = "提交注册")
    @RateLimiter(name = "edu:auth:register:ip", rate = 5, interval = 1, unit = TimeUnit.HOURS,
        type = LimitType.IP, message = "注册太频繁，请稍后再试")
    @PostMapping("/register")
    public EduResp.Login register(@RequestBody Map<String, Object> body) {
        return authService.register(str(body.get("name")), str(body.get("email")), str(body
            .get("code")), str(body.get("password")), str(body.get("captcha")), str(
                body
                    .containsKey("captchaId") ? body.get("captchaId") : body.get("uuid")));
    }

    private String str(Object v) {
        return v == null ? null : String.valueOf(v);
    }
}
