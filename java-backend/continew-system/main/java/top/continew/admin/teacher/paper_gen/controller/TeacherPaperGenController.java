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

package top.continew.admin.teacher.paper_gen.controller;

import cn.hutool.core.util.StrUtil;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import top.continew.admin.edu.constant.EduError;
import top.continew.admin.edu.exception.EduException;
import top.continew.admin.edu.service.EduAiService;
import top.continew.admin.edu.service.EduDataService;
import top.continew.admin.edu.util.EduContext;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 教师端智能组卷 API。
 *
 * <p>与学生端一句话组卷不同：Java 先按课程筛出真实候选题，Python D 模块只从候选中选题，
 * Java 复核后回查题目详情交给教师确认，保存仍走原有试卷接口。</p>
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "教师端智能组卷 API")
@RestController
@RequiredArgsConstructor
@RequestMapping("/edu/teacher/paper")
public class TeacherPaperGenController {

    private final EduAiService aiService;
    private final EduDataService dataService;

    @Operation(summary = "智能组卷（从课程候选题中选择）")
    @PostMapping("/generate")
    public Map<String, Object> generate(@RequestBody Map<String, Object> body) {
        String teacherId = EduContext.requireTeacherId();
        Map<String, Object> constraints = asMap(body == null ? null : body.get("constraints"));
        if (constraints.isEmpty()) {
            constraints = body == null ? Map.of() : body;
        }
        String courseId = str(constraints.get("courseId"));
        if (StrUtil.isBlank(courseId)) {
            throw new EduException(EduError.PARAM, "courseId 不能为空");
        }
        dataService.requireOwnCourse(teacherId, courseId);
        return aiService.generateTeacherPaper(constraints,
            body == null ? null : str(body.get("name")));
    }

    private Map<String, Object> asMap(Object value) {
        if (!(value instanceof Map<?, ?> map)) {
            return new LinkedHashMap<>();
        }
        Map<String, Object> result = new LinkedHashMap<>();
        for (Map.Entry<?, ?> e : map.entrySet()) {
            result.put(str(e.getKey()), e.getValue());
        }
        return result;
    }

    private String str(Object value) {
        return value == null ? null : String.valueOf(value);
    }
}
