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

import cn.hutool.json.JSONObject;
import cn.hutool.json.JSONUtil;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.redisson.api.RBucket;
import org.redisson.api.RList;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import top.continew.starter.cache.redisson.util.RedisUtils;

import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;

/**
 * 教师同步排队服务。
 *
 * <p>接口只负责入队并立即返回；后台定时任务按顺序取出，在系统不拥挤（AI 空闲且交卷未达上限）时才真正同步。</p>
 *
 * @author continew
 * @since 1.0.0
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class EduSyncQueueService {

    private static final String QUEUE_KEY = "edu:sync:students:queue";
    private static final String RUNNING_KEY = "edu:sync:students:running";

    private final EduDataService dataService;
    private final EduConcurrencyGuard concurrencyGuard;

    /**
     * 入队：相同老师和班级的重复请求只保留一条。
     */
    public void enqueue(String teacherId, String classId) {
        String normalizedClassId = classId == null ? "" : classId;
        RList<String> queue = RedisUtils.getClient().getList(QUEUE_KEY);
        Map<String, Object> task = new LinkedHashMap<>();
        task.put("teacherId", teacherId);
        task.put("classId", normalizedClassId);
        String item = JSONUtil.toJsonStr(task);
        if (!queue.contains(item)) {
            queue.add(item);
        }
    }

    /**
     * 后台按顺序消费队列；一次只处理一个任务，拥挤时跳过等待下次轮询。
     */
    @Scheduled(fixedDelayString = "${edu.concurrency.sync-poll-ms:5000}")
    public void drain() {
        RBucket<String> running = RedisUtils.getClient().getBucket(RUNNING_KEY);
        if (!running.trySet("1", Duration.ofHours(2).toMillis(), TimeUnit.MILLISECONDS)) {
            return;
        }
        try {
            if (concurrencyGuard.isBusy()) {
                return;
            }
            RList<String> queue = RedisUtils.getClient().getList(QUEUE_KEY);
            if (queue.isEmpty()) {
                return;
            }
            String item = queue.get(0);
            queue.remove(0);
            JSONObject json = JSONUtil.parseObj(item);
            String teacherId = json.getStr("teacherId");
            String classId = json.getStr("classId");
            int synced = dataService.syncToStudents(teacherId,
                classId == null || classId.isEmpty() ? null : classId);
            log.info("教师同步排队任务完成：teacherId={}, classId={}, synced={}", teacherId, classId, synced);
        } catch (Exception e) {
            log.warn("教师同步排队任务失败：{}", e.getMessage());
        } finally {
            running.delete();
        }
    }
}
