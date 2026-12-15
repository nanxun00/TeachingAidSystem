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

package top.continew.admin.manage.role.controller;

import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.RestController;
import top.continew.admin.common.base.controller.BaseController;
import top.continew.admin.manage.role.model.query.RoleQuery;
import top.continew.admin.manage.role.model.req.RoleReq;
import top.continew.admin.manage.role.model.resp.role.RoleDetailResp;
import top.continew.admin.manage.role.model.resp.role.RoleResp;
import top.continew.admin.manage.role.service.RoleService;
import top.continew.starter.extension.crud.annotation.CrudRequestMapping;
import top.continew.starter.extension.crud.enums.Api;

/**
 * 角色列表 API（角色管理页面已移除，仅保留 LIST 供用户角色下拉与初始化使用）
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "角色列表 API")
@Validated
@RestController
@RequiredArgsConstructor
@CrudRequestMapping(value = "/system/role", api = {Api.LIST})
public class RoleController
    extends BaseController<RoleService, RoleResp, RoleDetailResp, RoleQuery, RoleReq> {
}
