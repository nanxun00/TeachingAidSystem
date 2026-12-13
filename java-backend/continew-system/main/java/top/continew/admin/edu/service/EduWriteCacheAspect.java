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

package top.continew.admin.edu.service;

import org.aspectj.lang.annotation.AfterReturning;
import org.aspectj.lang.annotation.Aspect;
import org.springframework.stereotype.Component;

/**
 * 教学数据写操作缓存失效切面。
 *
 * <p>EduDataService 的增删改/同步/发布等写方法返回后递增 bootstrap 版本号，
 * 使所有用户的 bootstrap 缓存立即失效，避免读缓存在 60 秒 TTL 内返回旧数据。</p>
 *
 * @author continew
 * @since 1.0.0
 */
@Aspect
@Component
public class EduWriteCacheAspect {

    private final EduDataService dataService;

    public EduWriteCacheAspect(EduDataService dataService) {
        this.dataService = dataService;
    }

    @AfterReturning("(execution(public * top.continew.admin.edu.service.EduDataService.add*(..))"
        + " || execution(public * top.continew.admin.edu.service.EduDataService.update*(..))"
        + " || execution(public * top.continew.admin.edu.service.EduDataService.delete*(..))"
        + " || execution(public * top.continew.admin.edu.service.EduDataService.save*(..))"
        + " || execution(public * top.continew.admin.edu.service.EduDataService.sync*(..))"
        + " || execution(public * top.continew.admin.edu.service.EduDataService.publish*(..))"
        + " || execution(public * top.continew.admin.edu.service.EduDataService.attach*(..))"
        + " || execution(public * top.continew.admin.edu.service.EduDataService.batch*(..))"
        + " || execution(public * top.continew.admin.edu.service.EduAuthService.register*(..))"
        + " || execution(public * top.continew.admin.edu.service.EduExamService.deleteRecord(..)))")
    public void invalidateBootstrapCache() {
        dataService.bumpBootstrapVersion();
    }
}
