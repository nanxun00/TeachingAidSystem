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

import cn.hutool.core.util.IdUtil;
import org.redisson.api.RAtomicLong;
import org.redisson.api.RBucket;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import top.continew.admin.edu.constant.EduError;
import top.continew.admin.edu.exception.EduException;
import top.continew.starter.cache.redisson.util.RedisUtils;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

/**
 * 教学模块并发守卫。
 *
 * <p>AI 大模型全局同时只允许一个用户使用；交卷和注册按阈值限流；教师同步依赖“是否拥挤”判断排队执行。</p>
 *
 * @author continew
 * @since 1.0.0
 */
@Component
public class EduConcurrencyGuard {

    public static final String AI_LOCK_KEY = "edu:ai:global:lock";
    private static final String EXAM_ACTIVE_KEY = "edu:exam:submit:active";
    private static final String REGISTER_TOTAL_KEY = "edu:register:total";
    private static final String REGISTER_DAILY_KEY = "edu:register:daily";

    @Value("${edu.concurrency.ai-lock-ttl:70s}")
    private Duration aiLockTtl;

    @Value("${edu.concurrency.exam-max-active:50}")
    private int examMaxActive;

    @Value("${edu.concurrency.register-max-total:1000}")
    private long registerMaxTotal;

    @Value("${edu.concurrency.register-max-daily:200}")
    private long registerMaxDaily;

    /**
     * 获取 AI 全局占用令牌；占用失败立即提示稍后再试，不排队。
     */
    public String acquireAi() {
        String token = IdUtil.fastUUID();
        RBucket<String> bucket = RedisUtils.getClient().getBucket(AI_LOCK_KEY);
        if (!bucket.trySet(token, aiLockTtl.toMillis(), TimeUnit.MILLISECONDS)) {
            throw new EduException(EduError.RATE_LIMIT, "大模型正在被其他用户使用，请稍后再试");
        }
        return token;
    }

    /**
     * 释放 AI 全局占用；只释放自己持有的令牌，避免误删他人锁。
     */
    public void releaseAi(String token) {
        if (token == null) {
            return;
        }
        RBucket<String> bucket = RedisUtils.getClient().getBucket(AI_LOCK_KEY);
        bucket.compareAndSet(token, null);
    }

    /**
     * 交卷并发计数 +1；超过阈值立即回滚并提示稍后再试。
     */
    public void acquireExamSubmit() {
        RAtomicLong counter = RedisUtils.getClient().getAtomicLong(EXAM_ACTIVE_KEY);
        long current = counter.incrementAndGet();
        counter.expire(Duration.ofHours(2));
        if (current > examMaxActive) {
            counter.decrementAndGet();
            throw new EduException(EduError.RATE_LIMIT, "当前交卷人数较多，请稍后再试");
        }
    }

    /**
     * 交卷完成后释放并发计数。
     */
    public void releaseExamSubmit() {
        RAtomicLong counter = RedisUtils.getClient().getAtomicLong(EXAM_ACTIVE_KEY);
        if (counter.get() > 0) {
            counter.decrementAndGet();
        }
    }

    /**
     * 注册名额校验并占位；失败时由调用方回滚。
     */
    public void acquireRegister() {
        RAtomicLong total = RedisUtils.getClient().getAtomicLong(REGISTER_TOTAL_KEY);
        RAtomicLong daily = RedisUtils.getClient().getAtomicLong(REGISTER_DAILY_KEY);
        long usedDaily = daily.incrementAndGet();
        daily.expire(Duration.ofDays(1));
        long usedTotal = total.incrementAndGet();
        if (usedTotal > registerMaxTotal || usedDaily > registerMaxDaily) {
            rollbackRegister();
            throw new EduException(EduError.RATE_LIMIT, "注册人数已满，请稍后再试");
        }
    }

    /**
     * 注册失败时回滚名额。
     */
    public void rollbackRegister() {
        rollback(REGISTER_TOTAL_KEY);
        rollback(REGISTER_DAILY_KEY);
    }

    private void rollback(String key) {
        RAtomicLong counter = RedisUtils.getClient().getAtomicLong(key);
        if (counter.get() > 0) {
            counter.decrementAndGet();
        }
    }

    /**
     * 系统是否拥挤：AI 正在使用，或交卷并发达到上限。
     */
    public boolean isBusy() {
        if (RedisUtils.getClient().getBucket(AI_LOCK_KEY).isExists()) {
            return true;
        }
        return RedisUtils.getClient().getAtomicLong(EXAM_ACTIVE_KEY).get() >= examMaxActive;
    }

    private long activeExamSubmits() {
        return RedisUtils.getClient().getAtomicLong(EXAM_ACTIVE_KEY).get();
    }
}
