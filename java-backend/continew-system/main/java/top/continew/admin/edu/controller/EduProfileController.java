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

package top.continew.admin.edu.controller;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import top.continew.admin.edu.service.EduDataService;
import top.continew.admin.edu.util.EduContext;

import java.util.Map;

/**
 * 教师/学生个人资料接口。
 *
 * @author continew
 * @since 1.0.0
 */
@RestController
@RequestMapping("/edu/profile")
@RequiredArgsConstructor
@Tag(name = "师生个人资料 API")
public class EduProfileController {

    private final EduDataService dataService;

    @Operation(summary = "获取当前教师/学生资料")
    @GetMapping
    public Object get() {
        EduContext.requireLoginId();
        return dataService.profile();
    }

    @Operation(summary = "修改当前教师/学生姓名和性别")
    @PatchMapping
    public Object update(@RequestBody Map<String, Object> body) {
        EduContext.requireLoginId();
        String name = body.get("name") == null ? null : String.valueOf(body.get("name"));
        Integer gender =
            body.get("gender") == null ? null : Integer.valueOf(String.valueOf(body.get("gender")));
        return dataService.updateProfile(name, gender);
    }
}
