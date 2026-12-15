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

package top.continew.admin.student.test_result.controller;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import top.continew.admin.edu.service.EduExamService;
import top.continew.admin.edu.util.EduContext;

import java.util.Map;

/**
 * 学生端测试结果 API
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "学生端测试结果 API")
@RestController
@RequiredArgsConstructor
@RequestMapping("/edu/exam")
public class StudentExamResultController {

    private final EduExamService examService;

    @Operation(summary = "测试结果详情")
    @GetMapping("/result")
    public Map<String, Object> result(@RequestParam String recordId) {
        String studentId = EduContext.requireStudentId();
        return examService.result(recordId, "student", studentId);
    }
}
