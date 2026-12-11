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

package top.continew.admin.edu.controller;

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
import top.continew.admin.edu.model.entity.EduNoticeDO;
import top.continew.admin.edu.service.EduDataService;

import java.util.List;

/**
 * 管理端教学公告 API（补齐前端公告管理页面所需接口）
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "管理端教学公告 API")
@RestController
@RequiredArgsConstructor
@RequestMapping("/edu/admin")
public class EduNoticeController {

    private final EduDataService dataService;

    @Operation(summary = "公告列表")
    @GetMapping("/notices")
    public List<EduNoticeDO> list(@RequestParam(required = false) String keyword,
        @RequestParam(required = false) String type,
        @RequestParam(required = false) String status) {
        return dataService.listNoticesAdmin(keyword, type, status);
    }

    @Operation(summary = "新增公告")
    @PostMapping("/notices")
    public EduNoticeDO add(@RequestBody EduNoticeDO notice) {
        return dataService.addNotice(notice);
    }

    @Operation(summary = "修改公告")
    @PutMapping("/notices/{id}")
    public EduNoticeDO update(@PathVariable String id, @RequestBody EduNoticeDO notice) {
        notice.setId(id);
        return dataService.updateNotice(notice);
    }

    @Operation(summary = "删除公告")
    @DeleteMapping("/notices/{id}")
    public void delete(@PathVariable String id) {
        dataService.deleteNotice(id);
    }

    @Operation(summary = "发布/撤回公告")
    @PutMapping("/notices/{id}/publish")
    public EduNoticeDO publish(@PathVariable String id, @RequestParam String status) {
        return dataService.publishNotice(id, status);
    }
}
