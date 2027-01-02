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

import cn.hutool.json.JSONUtil;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.redisson.api.RList;
import org.redisson.api.RMap;
import org.redisson.api.RBucket;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import top.continew.starter.cache.redisson.util.RedisUtils;

import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

/**
 * 教师同步排队服务。
 *
 * <p>接口只负责入队并立即返回 taskId；后台定时任务按顺序取出，在系统不拥挤（AI 空闲且交卷未达上限）
 * 时才真正同步。任务执行成功后才出队；失败保留在队首并记录状态，支持幂等重试，
 * 彻底消除「先出队再执行」导致的失败丢失风险。</p>
 *
 * @author continew
 * @since 1.0.0
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class EduSyncQueueService {

    private static final String QUEUE_KEY = "edu:sync:students:queue";
    private static final String TASKS_KEY = "edu:sync:students:tasks";
    private static final String RUNNING_KEY = "edu:sync:students:running";
    private static final int MAX_ATTEMPTS = 5;

    private static final String STATUS_PENDING = "PENDING";
    private static final String STATUS_RUNNING = "RUNNING";
    private static final String STATUS_DONE = "DONE";
    private static final String STATUS_FAILED = "FAILED";
    private static final String STATUS_FAILED_FINAL = "FAILED_FINAL";

    private final EduDataService dataService;
    private final EduConcurrencyGuard concurrencyGuard;

    /**
     * 入队：相同老师和班级的重复请求复用同一待处理任务，返回任务 ID。
     * 指定班级时立即校验归属，跨班直接拒绝（1003）。
     */
    public String enqueue(String teacherId, String classId) {
        String normalizedClassId = classId == null ? "" : classId.trim();
        if (!normalizedClassId.isEmpty()) {
            dataService.requireOwnClass(teacherId, normalizedClassId);
        }
        RList<String> queue = RedisUtils.getClient().getList(QUEUE_KEY);
        RMap<String, String> tasks = RedisUtils.getClient().getMap(TASKS_KEY);
        for (String existingId : queue) {
            Map<String, Object> existing = parseTask(tasks.get(existingId));
            if (STATUS_PENDING.equals(existing.get("status"))
                && teacherId.equals(existing.get("teacherId"))
                && normalizedClassId.equals(existing.get("classId"))) {
                return existingId;
            }
        }
        String taskId = UUID.randomUUID().toString().replace("-", "");
        long now = System.currentTimeMillis();
        Map<String, Object> task = new LinkedHashMap<>();
        task.put("taskId", taskId);
        task.put("teacherId", teacherId);
        task.put("classId", normalizedClassId);
        task.put("status", STATUS_PENDING);
        task.put("attempts", 0);
        task.put("synced", 0);
        task.put("error", "");
        task.put("createdAt", now);
        task.put("updatedAt", now);
        tasks.put(taskId, JSONUtil.toJsonStr(task));
        queue.add(taskId);
        return taskId;
    }

    /**
     * 查询任务状态（含任务归属，供接口鉴权与前端轮询）。
     */
    public Map<String, Object> status(String taskId) {
        if (taskId == null || taskId.isBlank()) {
            return Map.of();
        }
        RMap<String, String> tasks = RedisUtils.getClient().getMap(TASKS_KEY);
        return parseTask(tasks.get(taskId));
    }

    /**
     * 幂等重试失败任务：仅 FAILED / FAILED_FINAL 可重试，重复调用不会重复入队。
     */
    public boolean retry(String taskId) {
        RMap<String, String> tasks = RedisUtils.getClient().getMap(TASKS_KEY);
        Map<String, Object> task = parseTask(tasks.get(taskId));
        String status = String.valueOf(task.getOrDefault("status", ""));
        if (!STATUS_FAILED.equals(status) && !STATUS_FAILED_FINAL.equals(status)) {
            return false;
        }
        task.put("status", STATUS_PENDING);
        task.put("attempts", 0);
        task.put("error", "");
        task.put("updatedAt", System.currentTimeMillis());
        tasks.put(taskId, JSONUtil.toJsonStr(task));
        RList<String> queue = RedisUtils.getClient().getList(QUEUE_KEY);
        if (!queue.contains(taskId)) {
            queue.add(taskId);
        }
        return true;
    }

    /**
     * 后台按顺序消费队列；一次只处理一个任务，拥挤时跳过等待下次轮询。
     * 关键：只有同步成功后才从队列移除；失败保留队首供下次轮询重试。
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
            String taskId = queue.get(0);
            RMap<String, String> tasks = RedisUtils.getClient().getMap(TASKS_KEY);
            Map<String, Object> task = parseTask(tasks.get(taskId));
            if (task.isEmpty() || STATUS_DONE.equals(task.get("status"))) {
                queue.remove(0);
                return;
            }
            String teacherId = String.valueOf(task.get("teacherId"));
            String classId = String.valueOf(task.getOrDefault("classId", ""));
            int attempts = toInt(task.get("attempts")) + 1;
            task.put("attempts", attempts);
            task.put("status", STATUS_RUNNING);
            task.put("updatedAt", System.currentTimeMillis());
            tasks.put(taskId, JSONUtil.toJsonStr(task));
            try {
                int synced = dataService.syncToStudents(teacherId,
                    classId.isEmpty() ? null : classId);
                task.put("status", STATUS_DONE);
                task.put("synced", synced);
                task.put("error", "");
                task.put("updatedAt", System.currentTimeMillis());
                tasks.put(taskId, JSONUtil.toJsonStr(task));
                queue.remove(0);
                log.info("教师同步排队任务完成：taskId={}, teacherId={}, classId={}, synced={}",
                    taskId, teacherId, classId, synced);
            } catch (Exception e) {
                boolean exhausted = attempts >= MAX_ATTEMPTS;
                task.put("status", exhausted ? STATUS_FAILED_FINAL : STATUS_FAILED);
                task.put("error", e.getMessage() == null ? "同步失败" : e.getMessage());
                task.put("updatedAt", System.currentTimeMillis());
                tasks.put(taskId, JSONUtil.toJsonStr(task));
                if (exhausted) {
                    queue.remove(0);
                }
                log.warn("教师同步排队任务失败：taskId={}, teacherId={}, classId={}, attempts={}, {}",
                    taskId, teacherId, classId, attempts, e.getMessage());
            }
        } finally {
            running.delete();
        }
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> parseTask(String raw) {
        if (raw == null || raw.isBlank()) {
            return new LinkedHashMap<>();
        }
        try {
            return new LinkedHashMap<>(JSONUtil.parseObj(raw));
        } catch (Exception e) {
            return new LinkedHashMap<>();
        }
    }

    private int toInt(Object value) {
        if (value instanceof Number n) {
            return n.intValue();
        }
        try {
            return Integer.parseInt(String.valueOf(value));
        } catch (NumberFormatException e) {
            return 0;
        }
    }
}
