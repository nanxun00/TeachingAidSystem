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

package top.continew.admin.teacher.questions.controller;

import cn.hutool.json.JSONUtil;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import top.continew.admin.edu.constant.EduError;
import top.continew.admin.edu.exception.EduException;
import top.continew.admin.edu.model.dto.EduResp;
import top.continew.admin.edu.model.entity.EduPaperDO;
import top.continew.admin.edu.model.entity.EduQuestionDO;
import top.continew.admin.edu.model.entity.EduRecordDO;
import top.continew.admin.edu.service.EduAiService;
import top.continew.admin.edu.service.EduDataService;
import top.continew.admin.edu.util.EduContext;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * 教师端题库试卷 API
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "教师端题库试卷 API")
@RestController
@RequiredArgsConstructor
@RequestMapping("/edu")
public class TeacherQuestionController {

    private final EduDataService dataService;
    private final EduAiService aiService;

    @Operation(summary = "题目列表/筛选")
    @GetMapping("/questions")
    public EduResp.ListWrapper listQuestions(@RequestParam(required = false) String classId,
        @RequestParam(required = false) String paperId, @RequestParam(required = false) String type,
        @RequestParam(required = false) String difficulty,
        @RequestParam(required = false) String kw,
        @RequestParam(required = false) Integer page,
        @RequestParam(required = false) Integer size) {
        boolean student = "student".equals(EduContext.role());
        String studentId = student ? EduContext.requireStudentId() : null;
        String teacherId = student ? null : EduContext.requireTeacherId();
        com.baomidou.mybatisplus.core.metadata.IPage<EduQuestionDO> p = dataService
            .pageQuestions(classId, paperId, type, difficulty, kw, student, studentId, teacherId,
                page, size);
        return EduResp.ListWrapper.builder().list(p.getRecords()).total(p.getTotal()).build();
    }

    @Operation(summary = "题目详情")
    @GetMapping("/questions/{id}")
    public Object getQuestion(@PathVariable String id) {
        String role = EduContext.role();
        boolean student = "student".equals(role);
        String studentId = student ? EduContext.requireStudentId() : null;
        String teacherId = "teacher".equals(role) ? EduContext.requireTeacherId() : null;
        return dataService.getQuestion(id, student, studentId, teacherId);
    }

    @Operation(summary = "新增题目")
    @PostMapping("/questions")
    public Object addQuestion(@RequestBody EduQuestionDO question) {
        if ("student".equals(EduContext.role())) {
            question.setClassId(EduContext.requireStudentId());
            question.setPublished(0);
        } else {
            String teacherId = EduContext.requireTeacherId();
            dataService.requireOwnClass(teacherId, question.getClassId());
        }
        return dataService.addQuestion(question);
    }

    @Operation(summary = "批量录入题目")
    @PostMapping("/questions/batch")
    public EduResp.Success batchAdd(@RequestBody Map<String, Object> body) {
        String teacherId = EduContext.requireTeacherId();
        String classId = str(body.get("classId"));
        dataService.requireOwnClass(teacherId, classId);
        List<EduQuestionDO> questions = toList(body.get("questions"), EduQuestionDO.class);
        return EduResp.Success.builder().added(dataService.batchAddQuestions(classId, questions))
            .build();
    }

    @Operation(summary = "修改题目")
    @PutMapping("/questions/{id}")
    public Object updateQuestion(@PathVariable String id, @RequestBody EduQuestionDO question) {
        if ("student".equals(EduContext.role())) {
            requireOwnQuestion(id);
            question.setClassId(EduContext.requireStudentId());
            question.setPublished(0);
        } else {
            dataService.requireOwnQuestion(EduContext.requireTeacherId(), id);
        }
        question.setId(id);
        return dataService.updateQuestion(question);
    }

    @Operation(summary = "删除题目")
    @DeleteMapping("/questions/{id}")
    public void deleteQuestion(@PathVariable String id) {
        if ("student".equals(EduContext.role())) {
            requireOwnQuestion(id);
        } else {
            dataService.requireOwnQuestion(EduContext.requireTeacherId(), id);
        }
        dataService.deleteQuestion(id);
    }

    private void requireOwnQuestion(String id) {
        EduQuestionDO exist = com.baomidou.mybatisplus.extension.toolkit.Db.getById(id,
            EduQuestionDO.class);
        if (exist == null || !EduContext.requireStudentId().equals(exist.getClassId())) {
            throw new EduException(EduError.FORBIDDEN, "只能修改自己的题目");
        }
    }

    @Operation(summary = "试卷列表")
    @GetMapping("/papers")
    public EduResp.ListWrapper listPapers(@RequestParam(required = false) String classId,
        @RequestParam(required = false) String studentId,
        @RequestParam(required = false) Integer page,
        @RequestParam(required = false) Integer size) {
        boolean student = "student".equals(EduContext.role());
        com.baomidou.mybatisplus.core.metadata.IPage<EduPaperDO> p = student
            ? dataService.pagePapers(null, null, true, EduContext.requireStudentId(), null, page,
                size)
            : dataService.pagePapers(classId, studentId, false, null, EduContext.requireTeacherId(),
                page, size);
        return EduResp.ListWrapper.builder().list(p.getRecords()).total(p.getTotal()).build();
    }

    @Operation(summary = "试卷详情")
    @GetMapping("/papers/{id}")
    public Object getPaper(@PathVariable String id) {
        String role = EduContext.role();
        boolean student = "student".equals(role);
        String studentId = student ? EduContext.requireStudentId() : null;
        String teacherId = "teacher".equals(role) ? EduContext.requireTeacherId() : null;
        return dataService.getPaper(id, student, studentId, teacherId);
    }

    @Operation(summary = "试卷统计摘要")
    @GetMapping("/papers/{id}/summary")
    public Map<String, Object> paperSummary(@PathVariable String id) {
        String role = EduContext.role();
        boolean student = "student".equals(role);
        String studentId = student ? EduContext.requireStudentId() : null;
        String teacherId = "teacher".equals(role) ? EduContext.requireTeacherId() : null;
        EduPaperDO paper = dataService.getPaper(id, student, studentId, teacherId);
        List<String> ids = paper.getIds() == null ? List.of() : JSONUtil.toList(paper.getIds(),
            String.class);
        long score = ids.stream().mapToLong(qid -> {
            EduQuestionDO q = com.baomidou.mybatisplus.extension.toolkit.Db.getById(qid,
                EduQuestionDO.class);
            return q == null || q.getScore() == null ? 0 : q.getScore();
        }).sum();
        long testCount =
            com.baomidou.mybatisplus.extension.toolkit.Db.lambdaQuery(EduRecordDO.class)
                .eq(EduRecordDO::getPaperId, id).count();
        List<String> points = new ArrayList<>();
        for (String qid : ids) {
            EduQuestionDO q = com.baomidou.mybatisplus.extension.toolkit.Db.getById(qid,
                EduQuestionDO.class);
            if (q != null && q.getPoint() != null && !points.contains(q.getPoint())) {
                points.add(q.getPoint());
            }
        }
        return Map.of("count", ids.size(), "score", score, "testCount", testCount, "points",
            points);
    }

    @Operation(summary = "新增试卷")
    @PostMapping("/papers")
    public Object addPaper(@RequestBody EduPaperDO paper) {
        if ("student".equals(EduContext.role())) {
            paper.setOwnerId(EduContext.requireStudentId());
            paper.setClassId(EduContext.requireStudentId());
        } else {
            String teacherId = EduContext.requireTeacherId();
            dataService.requireOwnClass(teacherId, paper.getClassId());
        }
        return dataService.addPaper(paper);
    }

    @Operation(summary = "修改试卷")
    @PutMapping("/papers/{id}")
    public Object updatePaper(@PathVariable String id, @RequestBody EduPaperDO paper) {
        String role = EduContext.role();
        if ("student".equals(role)) {
            EduPaperDO exist = dataService.getPaper(id);
            if (!EduContext.requireStudentId().equals(exist.getOwnerId())) {
                throw new top.continew.admin.edu.exception.EduException(
                    top.continew.admin.edu.constant.EduError.FORBIDDEN,
                    top.continew.admin.edu.constant.EduError.MSG_FORBIDDEN);
            }
        } else {
            dataService.requireOwnPaper(EduContext.requireTeacherId(), id);
        }
        paper.setId(id);
        return dataService.updatePaper(paper);
    }

    @Operation(summary = "删除试卷")
    @DeleteMapping("/papers/{id}")
    public void deletePaper(@PathVariable String id) {
        String role = EduContext.role();
        if ("student".equals(role)) {
            EduPaperDO exist = dataService.getPaper(id);
            if (!EduContext.requireStudentId().equals(exist.getOwnerId())) {
                throw new top.continew.admin.edu.exception.EduException(
                    top.continew.admin.edu.constant.EduError.FORBIDDEN,
                    top.continew.admin.edu.constant.EduError.MSG_FORBIDDEN);
            }
        } else {
            dataService.requireOwnPaper(EduContext.requireTeacherId(), id);
        }
        dataService.deletePaper(id);
    }

    @Operation(summary = "AI 解析题目文件")
    @PostMapping(value = "/paper/parse", consumes = {MediaType.MULTIPART_FORM_DATA_VALUE,
        MediaType.APPLICATION_JSON_VALUE, MediaType.TEXT_PLAIN_VALUE,
        MediaType.APPLICATION_FORM_URLENCODED_VALUE})
    public Object parsePaper(@RequestParam(required = false) String classId,
        @RequestParam(required = false) String text) {
        // AI 解析为占位接口（返回空题目），教师与学生均可调用，学生端不再因权限不足报错
        return aiService.parseQuestions(text, null, true);
    }

    @Operation(summary = "整块同步题库")
    @PutMapping("/sync/questions")
    public void syncQuestions(@RequestBody Map<String, Object> body) {
        dataService.syncQuestions(toList(body.get("questions"), EduQuestionDO.class),
            toList(body.get("papers"), EduPaperDO.class), EduContext.requireTeacherId());
    }

    @Operation(summary = "整块同步试卷")
    @PutMapping("/sync/papers")
    public void syncPapers(@RequestBody Map<String, Object> body) {
        dataService.syncQuestions(List.of(), toList(body.get("papers"), EduPaperDO.class),
            EduContext.requireTeacherId());
    }

    @Operation(summary = "整块同步记录")
    @PutMapping("/sync/records")
    public void syncRecords(@RequestBody Map<String, Object> body) {
        dataService.syncRecords(toList(body.get("records"), EduRecordDO.class),
            EduContext.requireTeacherId());
    }

    private <T> List<T> toList(Object v, Class<T> clazz) {
        if (v == null) {
            return List.of();
        }
        return JSONUtil.toList(JSONUtil.toJsonStr(v), clazz);
    }

    private String str(Object v) {
        return v == null ? null : String.valueOf(v);
    }
}
