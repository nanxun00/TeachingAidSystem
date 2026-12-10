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

package top.continew.admin.teacher.workbench.controller;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import top.continew.admin.edu.service.EduDataService;
import top.continew.admin.edu.service.EduExamService;
import top.continew.admin.edu.util.EduContext;

import java.util.Map;

/**
 * 教师工作台 API
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "教师工作台 API")
@RestController
@RequiredArgsConstructor
@RequestMapping("/edu")
public class TeacherWorkbenchController {

    private final EduExamService examService;
    private final EduDataService dataService;

    @Operation(summary = "班级概览")
    @GetMapping("/stats/workbench")
    public Map<String, Object> workbench() {
        return examService.workbench(EduContext.requireTeacherId());
    }

    @Operation(summary = "首页公告")
    @GetMapping("/notices")
    public Object notices(@RequestParam(required = false) String scope) {
        String role = EduContext.role();
        return dataService.listNotices(scope == null ? role : scope);
    }
}
