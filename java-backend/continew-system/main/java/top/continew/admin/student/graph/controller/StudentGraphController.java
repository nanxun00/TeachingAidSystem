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

package top.continew.admin.student.graph.controller;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import top.continew.admin.edu.service.EduAiService;
import top.continew.admin.edu.service.EduDataService;
import top.continew.admin.edu.util.EduContext;

import java.util.Map;

/**
 * 学生端知识图谱 API
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "学生端知识图谱 API")
@RestController
@RequiredArgsConstructor
@RequestMapping("/edu")
public class StudentGraphController {

    private final EduAiService aiService;
    private final EduDataService dataService;

    @Operation(summary = "知识图谱架构（不调用大模型）")
    @GetMapping("/graph")
    public Map<String, Object> graph(@RequestParam(required = false) String classId,
        @RequestParam(required = false) String courseId) {
        String studentId = EduContext.requireStudentId();
        return aiService.graph(dataService.dataScopesOfStudent(studentId), courseId, false);
    }

    @Operation(summary = "生成知识图谱内容（调用大模型）")
    @PostMapping("/graph/generate")
    public Map<String, Object> generateGraph(
        @RequestBody(required = false) Map<String, Object> body) {
        String studentId = EduContext.requireStudentId();
        String courseId = body == null || body.get("courseId") == null ? null
            : String.valueOf(body.get("courseId"));
        return aiService.graph(dataService.dataScopesOfStudent(studentId), courseId, true);
    }
}
