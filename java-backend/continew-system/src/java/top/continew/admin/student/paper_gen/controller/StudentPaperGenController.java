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

package top.continew.admin.student.paper_gen.controller;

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
 * 学生端智能组卷 API
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "学生端智能组卷 API")
@RestController
@RequiredArgsConstructor
@RequestMapping("/edu/paper")
public class StudentPaperGenController {

    private final EduAiService aiService;

    @Operation(summary = "智能组卷")
    @PostMapping("/generate")
    public Map<String, Object> generate(@RequestBody Map<String, Object> body) {
        String studentId = EduContext.requireStudentId();
        @SuppressWarnings("unchecked")
        Map<String, Integer> counts = (Map<String, Integer>) body.get("counts");
        @SuppressWarnings("unchecked")
        List<String> points = (List<String>) body.get("points");
        Integer total = body.get("total") == null ? null : Integer.valueOf(String.valueOf(body
            .get("total")));
        String requirement = str(body.get("requirement"));
        if (requirement == null) {
            requirement = str(body.get("prompt"));
        }
        return aiService.generatePaper(requirement, counts, str(body.get("difficulty")), points,
            total, str(body.get("name")), studentId);
    }

    private String str(Object v) {
        return v == null ? null : String.valueOf(v);
    }
}
