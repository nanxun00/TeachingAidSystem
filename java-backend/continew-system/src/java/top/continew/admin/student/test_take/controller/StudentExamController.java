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

package top.continew.admin.student.test_take.controller;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import top.continew.admin.edu.service.EduExamService;
import top.continew.admin.edu.util.EduContext;

import java.util.Map;

/**
 * 学生端在线答题 API（交卷判分）
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "学生端在线答题 API")
@RestController
@RequiredArgsConstructor
@RequestMapping("/edu/exam")
public class StudentExamController {

    private final EduExamService examService;

    @Operation(summary = "交卷判分")
    @PostMapping("/submit")
    public Map<String, Object> submit(@RequestBody Map<String, Object> body,
        @org.springframework.web.bind.annotation.RequestHeader(value = "Idempotency-Key",
            required = false) String idempotencyKey) {
        String studentId = EduContext.requireStudentId();
        @SuppressWarnings("unchecked")
        Map<String, String> answers = (Map<String, String>) body.get("answers");
        @SuppressWarnings("unchecked")
        Map<String, Integer> times = (Map<String, Integer>) body.get("times");
        return examService.submit(str(body.get("paperId")), studentId, str(body.get("classId")),
            answers, times, idempotencyKey);
    }

    private String str(Object v) {
        return v == null ? null : String.valueOf(v);
    }
}
