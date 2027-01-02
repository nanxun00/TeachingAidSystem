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

package top.continew.admin.teacher.classes.controller;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import top.continew.admin.edu.model.dto.EduResp;
import top.continew.admin.edu.model.entity.EduStudentDO;
import top.continew.admin.edu.service.EduDataService;
import top.continew.admin.edu.util.EduContext;

import java.util.List;
import java.util.Map;

/**
 * 教师端班级学生 API
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "教师端班级学生 API")
@RestController
@RequiredArgsConstructor
@RequestMapping("/edu")
public class TeacherClassController {

    private final EduDataService dataService;
    private final top.continew.admin.edu.service.EduExamService examService;
    private final top.continew.admin.edu.service.EduSyncQueueService syncQueueService;

    @Operation(summary = "班级列表")
    @GetMapping("/classes")
    public Object listClasses() {
        return dataService.listClasses(EduContext.requireTeacherId());
    }

    @Operation(summary = "新增班级")
    @PostMapping("/classes")
    public Object addClass(@RequestBody Map<String, Object> body) {
        return dataService.addClass(str(body.get("name")), str(body.get("desc")),
            EduContext.requireTeacherId());
    }

    @Operation(summary = "修改班级")
    @PutMapping("/classes/{id}")
    public Object updateClass(@PathVariable String id, @RequestBody Map<String, Object> body) {
        String teacherId = EduContext.requireTeacherId();
        dataService.requireOwnClass(teacherId, id);
        return dataService.updateClass(id, str(body.get("name")), str(body.get("desc")));
    }

    @Operation(summary = "删除班级")
    @DeleteMapping("/classes/{id}")
    public void deleteClass(@PathVariable String id) {
        String teacherId = EduContext.requireTeacherId();
        dataService.requireOwnClass(teacherId, id);
        dataService.deleteClass(id);
    }

    @Operation(summary = "学生列表/搜索")
    @GetMapping("/students")
    public EduResp.ListWrapper listStudents(@RequestParam(required = false) String classId,
        @RequestParam(required = false) String kw) {
        List<EduStudentDO> list = dataService.listStudents(classId, kw,
            EduContext.requireTeacherId());
        return EduResp.ListWrapper.builder().list(list).total((long) list.size()).build();
    }

    @Operation(summary = "按姓名和邮箱查找已注册未分班学生")
    @GetMapping("/students/lookup")
    public EduResp.ListWrapper lookupStudents(@RequestParam(required = false) String name,
        @RequestParam(required = false) String email) {
        EduContext.requireTeacherId();
        java.util.List<EduStudentDO> list = dataService.lookupStudents(name, email);
        return EduResp.ListWrapper.builder().list(list).total((long) list.size()).build();
    }

    @Operation(summary = "将已注册学生加入班级")
    @PostMapping("/students/attach")
    public Object attachStudent(@RequestBody Map<String, Object> body) {
        String teacherId = EduContext.requireTeacherId();
        String classId = str(body.get("classId"));
        dataService.requireOwnClass(teacherId, classId);
        return dataService.attachStudent(classId, str(body.get("studentId")));
    }

    @Operation(summary = "新增学生")
    @PostMapping("/students")
    public Object addStudent(@RequestBody Map<String, Object> body) {
        String teacherId = EduContext.requireTeacherId();
        String classId = str(body.get("classId"));
        dataService.requireOwnClass(teacherId, classId);
        return dataService.addStudent(classId, str(body.get("name")), str(body.get("no")), str(body
            .get("email")));
    }

    @Operation(summary = "批量新增学生")
    @PostMapping("/students/batch")
    public EduResp.Success batchAddStudents(@RequestBody Map<String, Object> body) {
        String teacherId = EduContext.requireTeacherId();
        String classId = str(body.get("classId"));
        dataService.requireOwnClass(teacherId, classId);
        @SuppressWarnings("unchecked")
        List<Map<String, Object>> items = (List<Map<String, Object>>) body.get("students");
        java.util.List<EduStudentDO> students = new java.util.ArrayList<>();
        if (items != null) {
            for (Map<String, Object> item : items) {
                EduStudentDO s = new EduStudentDO();
                s.setName(str(item.get("name")));
                s.setNo(str(item.get("no")));
                s.setEmail(str(item.get("email")));
                students.add(s);
            }
        }
        return EduResp.Success.builder().added(dataService.batchAddStudents(classId, students))
            .build();
    }

    @Operation(summary = "修改学生")
    @PutMapping("/students/{id}")
    public Object updateStudent(@PathVariable String id, @RequestBody Map<String, Object> body) {
        dataService.requireOwnStudent(EduContext.requireTeacherId(), id);
        return dataService.updateStudent(id, str(body.get("name")), str(body.get("no")), str(body
            .get("email")));
    }

    @Operation(summary = "删除学生")
    @DeleteMapping("/students/{id}")
    public void deleteStudent(@PathVariable String id) {
        dataService.requireOwnStudent(EduContext.requireTeacherId(), id);
        dataService.deleteStudent(id);
    }

    @Operation(summary = "班级统计概览")
    @GetMapping("/stats/summary")
    public Map<String, Object> classStats(@RequestParam(required = false) String scope,
        @RequestParam(required = false) String classId,
        @RequestParam(required = false) String studentId) {
        String role = EduContext.role();
        String effectiveStudentId = studentId;
        List<String> classIds = null;
        if ("student".equals(role)) {
            effectiveStudentId = EduContext.requireStudentId();
            classIds = List.of(effectiveStudentId);
        } else if ("teacher".equals(role)) {
            String teacherId = EduContext.requireTeacherId();
            if (classId != null && !classId.trim().isEmpty()) {
                dataService.requireOwnClass(teacherId, classId);
                classIds = List.of(classId);
            } else {
                classIds = dataService.classIdsOfTeacher(teacherId);
            }
        } else if (classId != null && !classId.trim().isEmpty()) {
            classIds = List.of(classId);
        }
        return examService.stats(role, classIds, effectiveStudentId, null);
    }

    @Operation(summary = "同步到本班学生（排队异步执行，复制为独立副本）")
    @PostMapping({"/publish/students", "/sync/students"})
    public EduResp.Success publish(@RequestBody(required = false) Map<String, Object> body) {
        String teacherId = EduContext.requireTeacherId();
        String classId = body == null ? null : str(body.get("classId"));
        String taskId = syncQueueService.enqueue(teacherId, classId);
        return EduResp.Success.builder().success(true).published(0).synced(0).taskId(taskId)
            .build();
    }

    @Operation(summary = "查询同步任务状态")
    @GetMapping("/sync/students/task")
    public Map<String, Object> syncTaskStatus(@RequestParam String taskId) {
        String teacherId = EduContext.requireTeacherId();
        Map<String, Object> task = syncQueueService.status(taskId);
        if (task.isEmpty() || !teacherId.equals(String.valueOf(task.get("teacherId")))) {
            throw new top.continew.admin.edu.exception.EduException(
                top.continew.admin.edu.constant.EduError.FORBIDDEN, "无权查询该同步任务");
        }
        return task;
    }

    @Operation(summary = "幂等重试失败的同步任务")
    @PostMapping("/sync/students/retry")
    public Map<String, Object> retrySyncTask(@RequestBody Map<String, Object> body) {
        String teacherId = EduContext.requireTeacherId();
        String taskId = str(body == null ? null : body.get("taskId"));
        Map<String, Object> task = syncQueueService.status(taskId);
        if (task.isEmpty() || !teacherId.equals(String.valueOf(task.get("teacherId")))) {
            throw new top.continew.admin.edu.exception.EduException(
                top.continew.admin.edu.constant.EduError.FORBIDDEN, "无权操作该同步任务");
        }
        boolean retried = syncQueueService.retry(taskId);
        return Map.of("taskId", taskId, "retried", retried);
    }

    private String str(Object v) {
        return v == null ? null : String.valueOf(v);
    }
}
