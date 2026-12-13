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

package top.continew.admin.student.test_center.controller;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import top.continew.admin.edu.model.dto.EduResp;
import top.continew.admin.edu.model.entity.EduRecordDO;
import top.continew.admin.edu.service.EduExamService;
import top.continew.admin.edu.util.EduContext;

import java.util.List;

/**
 * 学生端测试中心 API（记录列表/删除）
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "学生端测试中心 API")
@RestController
@RequiredArgsConstructor
@RequestMapping("/edu")
public class StudentTestController {

    private final EduExamService examService;

    @Operation(summary = "测试记录列表")
    @GetMapping("/records")
    public EduResp.ListWrapper records(@RequestParam(required = false) String studentId,
        @RequestParam(required = false) String classId,
        @RequestParam(required = false) Integer page,
        @RequestParam(required = false) Integer size,
        @RequestParam(required = false) Integer limit) {
        String current = EduContext.requireStudentId();
        com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper<EduRecordDO> q =
            com.baomidou.mybatisplus.core.toolkit.Wrappers.lambdaQuery(EduRecordDO.class);
        q.eq(EduRecordDO::getStudentId, current);
        if (classId != null) {
            q.eq(EduRecordDO::getClassId, classId);
        }
        q.orderByDesc(EduRecordDO::getTs);
        if (page != null && size != null && page > 0 && size > 0) {
            com.baomidou.mybatisplus.core.metadata.IPage<EduRecordDO> p =
                com.baomidou.mybatisplus.extension.toolkit.Db.page(
                    new com.baomidou.mybatisplus.extension.plugins.pagination.Page<>(page, size),
                    q);
            return EduResp.ListWrapper.builder().list(p.getRecords()).total(p.getTotal()).build();
        }
        if (limit != null && limit > 0) {
            q.last("LIMIT " + limit);
        }
        List<EduRecordDO> list = com.baomidou.mybatisplus.extension.toolkit.Db.list(q);
        return EduResp.ListWrapper.builder().list(list).total((long) list.size()).build();
    }

    @Operation(summary = "删除测试记录")
    @DeleteMapping("/records/{id}")
    public void deleteRecord(@PathVariable String id) {
        String studentId = EduContext.requireStudentId();
        examService.deleteRecord(id, "student", studentId);
    }
}
