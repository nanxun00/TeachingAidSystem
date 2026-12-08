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

package top.continew.admin.job;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.toolkit.Db;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;
import top.continew.admin.manage.log.model.entity.LogDO;
import top.continew.starter.extension.tenant.annotation.TenantIgnore;

import java.util.List;

/**
 * 系统日志清理任务：登录日志和操作日志各保留最新 20 条。
 *
 * @author continew
 * @since 1.0.0
 */
@Slf4j
@Component
public class LogCleanupJob {

    private static final int KEEP_SIZE = 20;

    /**
     * 每 5 分钟清理一次历史日志，避免数据库无限堆积。
     */
    @TenantIgnore
    @Scheduled(initialDelay = 10000, fixedDelay = 300000)
    @Transactional(rollbackFor = Exception.class)
    public void cleanup() {
        this.trim("登录", Db.lambdaQuery(LogDO.class).like(LogDO::getModule, "登录")
            .orderByDesc(LogDO::getId).list());
        this.trim("操作", Db.lambdaQuery(LogDO.class).notLike(LogDO::getModule, "登录")
            .orderByDesc(LogDO::getId).list());
    }

    private void trim(String type, List<LogDO> logs) {
        if (logs == null || logs.size() <= KEEP_SIZE) {
            return;
        }
        List<Long> expiredIds =
            logs.subList(KEEP_SIZE, logs.size()).stream().map(LogDO::getId).toList();
        LambdaQueryWrapper<LogDO> wrapper =
            Wrappers.lambdaQuery(LogDO.class).in(LogDO::getId, expiredIds);
        Db.remove(wrapper);
        log.info("定时任务 [日志清理] 清理 {} 日志 {} 条。", type, expiredIds.size());
    }
}
