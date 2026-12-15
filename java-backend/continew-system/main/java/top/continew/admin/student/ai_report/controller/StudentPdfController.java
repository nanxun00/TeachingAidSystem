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

package top.continew.admin.student.ai_report.controller;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import top.continew.admin.edu.service.EduAiService;
import top.continew.admin.edu.service.EduDataService;
import top.continew.admin.edu.service.EduExamService;
import top.continew.admin.edu.service.EduPdfService;
import top.continew.admin.edu.util.EduContext;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 教学 PDF 导出 API（返回 application/pdf 文件流，不走统一响应包装）
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "教学 PDF 导出 API")
@RestController
@RequiredArgsConstructor
@RequestMapping("/edu/pdf")
public class StudentPdfController {

    private final EduPdfService pdfService;
    private final EduExamService examService;
    private final EduAiService aiService;
    private final EduDataService dataService;

    @Operation(summary = "导出 AI 学情分析报告（占位，待对接 Python）")
    @GetMapping("/analysis")
    public ResponseEntity<byte[]> analysis(@RequestParam String id) {
        EduContext.requireStudentId();
        // TODO 对接 Python：取回 AI 报告正文后再渲染 PDF，当前返回空报告占位
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("msg", "AI analysis report pending Python service");
        return pdf("analysis-" + id + ".pdf", pdfService.generate("AI Analysis Report", data));
    }

    @Operation(summary = "导出测试结果单")
    @GetMapping("/result")
    public ResponseEntity<byte[]> result(@RequestParam String id) {
        String studentId = EduContext.requireStudentId();
        Map<String, Object> data = examService.result(id, "student", studentId);
        return pdf("result-" + id + ".pdf", pdfService.generate("Exam Result", data));
    }

    @Operation(summary = "导出试卷打印版")
    @GetMapping("/paper")
    public ResponseEntity<byte[]> paper(@RequestParam String id) {
        String role = EduContext.role();
        boolean student = "student".equals(role);
        String studentId = student ? EduContext.requireStudentId() : null;
        String teacherId = "teacher".equals(role) ? EduContext.requireTeacherId() : null;
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("paper", dataService.getPaper(id, student, studentId, teacherId));
        data.put("questions", aiService.graph(List.of(), id));
        return pdf("paper-" + id + ".pdf", pdfService.generate("Exam Paper", data));
    }

    private ResponseEntity<byte[]> pdf(String filename, byte[] bytes) {
        return ResponseEntity.ok().header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename="
            + filename).contentType(MediaType.APPLICATION_PDF).body(bytes);
    }
}
