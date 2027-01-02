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

package top.continew.admin.student.analysis.controller;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import top.continew.admin.edu.service.EduAiService;
import top.continew.admin.edu.util.EduContext;

import java.util.List;
import java.util.Map;

/**
 * 学生端学情分析 API
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "学生端学情分析 API")
@RestController
@RequiredArgsConstructor
@RequestMapping("/edu/ai")
public class StudentAnalysisController {

    private final EduAiService aiService;

    @Operation(summary = "AI 学情分析（学生端）")
    @PostMapping("/analysis")
    public Map<String, Object> analyze(@RequestBody Map<String, Object> body) {
        String studentId = EduContext.requireStudentId();
        Object requested = body.get("studentId");
        String scope = body.get("scope") == null ? "student" : String.valueOf(body.get("scope"));
        if (!"student".equals(scope) || (requested != null && !studentId.equals(String.valueOf(
            requested)))) {
            throw new top.continew.admin.edu.exception.EduException(
                top.continew.admin.edu.constant.EduError.FORBIDDEN,
                "分析对象与当前身份不一致");
        }
        String reportType = body.get("reportType") == null ? "analysis" : String.valueOf(body
            .get("reportType"));
        List<String> paperIds = toStringList(body.get("paperIds"));
        List<String> recordIds = toStringList(body.get("recordIds"));
        Object scopeValue = body.get("paperScope") == null ? body.get("scopeMode")
            : body.get("paperScope");
        String paperScope = scopeValue == null
            ? (!recordIds.isEmpty() ? "records"
                : (paperIds.isEmpty() ? "all" : "papers"))
            : String.valueOf(scopeValue);
        return aiService.analysis(studentId, paperIds, recordIds, reportType, paperScope);
    }

    private List<String> toStringList(Object value) {
        if (value == null) {
            return List.of();
        }
        if (value instanceof Iterable<?> iterable) {
            List<String> result = new java.util.ArrayList<>();
            iterable.forEach(item -> result.add(String.valueOf(item)));
            return result;
        }
        return List.of(String.valueOf(value));
    }
}
