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

import cn.hutool.core.util.StrUtil;
import cn.hutool.json.JSONUtil;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.toolkit.Db;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import top.continew.admin.edu.constant.EduError;
import top.continew.admin.edu.exception.EduException;
import top.continew.admin.edu.model.entity.EduClassDO;
import top.continew.admin.edu.model.entity.EduPaperDO;
import top.continew.admin.edu.model.entity.EduQuestionDO;
import top.continew.admin.edu.model.entity.EduRecordDO;
import top.continew.admin.edu.model.entity.EduStudentDO;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

/**
 * 判分与测试记录服务（后端权威原则）。
 *
 * @author continew
 * @since 1.0.0
 */
@Service
@RequiredArgsConstructor
public class EduExamService {

    private static final String IDEMPOTENT_PREFIX = "edu:exam:submit:";
    /** 统计看板缓存前缀，TTL 2 分钟，交卷后失效 */
    private static final String STATS_CACHE_PREFIX = "edu:stats:";
    /** 工作台班级概览缓存前缀，TTL 2 分钟，交卷后失效 */
    private static final String WORKBENCH_CACHE_PREFIX = "edu:workbench:";
    private final EduDataService dataService;
    private final EduConcurrencyGuard concurrencyGuard;
    private final EduRecordItemService recordItemService;

    /**
     * 交卷判分：答案不落库前不得信任前端判定，全部后端重算。
     *
     * @param paperId   试卷 ID
     * @param studentId 学生 ID
     * @param answers   原始作答
     * @param times     每题用时（仅参考，最终以服务端为准）
     */
    @Transactional(rollbackFor = Exception.class)
    public Map<String, Object> submit(String paperId, String studentId, String classId,
        Map<String, String> answers, Map<String, Integer> times, String idempotencyKey) {
        concurrencyGuard.acquireExamSubmit();
        try {
            EduPaperDO paper = dataService.getPaperCached(paperId);
            EduStudentDO submitter = Db.getById(studentId, EduStudentDO.class);
            boolean personalPaper = studentId.equals(paper.getClassId())
                || studentId.equals(paper.getOwnerId());
            if (submitter == null) {
                throw new EduException(EduError.FORBIDDEN, "学生账号不存在");
            }
            if (!personalPaper) {
                throw new EduException(EduError.FORBIDDEN, "试卷不属于个人题库，无权交卷");
            }
            if (StrUtil.isNotBlank(idempotencyKey)) {
                Object cached = top.continew.starter.cache.redisson.util.RedisUtils.get(
                    IDEMPOTENT_PREFIX + idempotencyKey);
                if (cached != null) {
                    String recordId = String.valueOf(cached);
                    EduRecordDO record = Db.getById(recordId, EduRecordDO.class);
                    if (record != null) {
                        return resultOf(record);
                    }
                }
            }
            List<EduQuestionDO> questions = dataService.listQuestionsOfPaperCached(paperId,
                studentId);
            if (questions.isEmpty()) {
                questions = parseQuestionIds(paper.getIds());
            }
            answers = answers == null ? Map.of() : answers;
            times = times == null ? Map.of() : times;
            int total = 0;
            int score = 0;
            int correctCount = 0;
            int objCount = questions.size();
            long started = System.currentTimeMillis();
            List<Map<String, Object>> items = new ArrayList<>();
            List<Map<String, Object>> details = new ArrayList<>();
            for (EduQuestionDO q : questions) {
                int qScore = q.getScore() == null ? 0 : q.getScore();
                total += qScore;
                boolean correct = judge(q, answers.get(q.getId()));
                if (correct) {
                    score += qScore;
                    correctCount++;
                }
                Map<String, Object> item = new LinkedHashMap<>();
                item.put("qid", q.getId());
                item.put("type", q.getType());
                item.put("point", q.getPoint());
                item.put("score", qScore);
                item.put("correct", correct);
                item.put("studentAnswer", answers.get(q.getId()) == null ? ""
                    : answers.get(q.getId()));
                item.put("time", times.getOrDefault(q.getId(), 0));
                items.add(item);
                Map<String, Object> detail = new LinkedHashMap<>();
                detail.put("qid", q.getId());
                detail.put("correct", correct);
                detail.put("correctAnswer", q.getAnswer());
                details.add(detail);
            }
            int accuracy =
                total == 0 || objCount == 0 ? 0 : (int) Math.round(score * 100.0 / total);
            EduRecordDO record = new EduRecordDO();
            record.setStudentId(studentId);
            EduStudentDO student = Db.getById(studentId, EduStudentDO.class);
            record.setStudentName(student == null ? null : student.getName());
            record.setClassId(paper.getClassId());
            record.setPaperId(paperId);
            record.setPaperName(paper.getName());
            record.setTs(System.currentTimeMillis());
            record.setItems(JSONUtil.toJsonStr(items));
            record.setScore(score);
            record.setTotal(total);
            record.setCorrectCount(correctCount);
            record.setObjCount(objCount);
            record.setAccuracy(accuracy);
            record.setDuration((int) Math.max(1, (System.currentTimeMillis() - started) / 60000));
            Db.save(record);
            // 每题作答明细真实落库（唯一ID、满分、实际得分、耗时、关联ID）
            recordItemService.saveItems(record, questions);
            if (StrUtil.isNotBlank(idempotencyKey)) {
                top.continew.starter.cache.redisson.util.RedisUtils.set(IDEMPOTENT_PREFIX
                    + idempotencyKey, record.getId(), java.time.Duration.ofHours(24));
            }
            // 新记录会使 bootstrap 汇总与统计看板过期，立即失效
            dataService.bumpBootstrapVersion();
            invalidateStatsCache();
            Map<String, Object> result = resultOf(record);
            result.put("details", details);
            return result;
        } finally {
            concurrencyGuard.releaseExamSubmit();
        }
    }

    /**
     * 查询测试结果（含薄弱知识点）。
     */
    public Map<String, Object> result(String recordId, String role, String currentStudentId) {
        EduRecordDO record = Db.getById(recordId, EduRecordDO.class);
        if (record == null) {
            throw new EduException(EduError.PARAM, "测试记录不存在");
        }
        if ("student".equals(role) && !record.getStudentId().equals(currentStudentId)) {
            throw new EduException(EduError.FORBIDDEN, EduError.MSG_FORBIDDEN);
        }
        Map<String, Object> result = resultOf(record);
        List<Map<String, Object>> items = parseItems(record.getItems());
        Map<String, Long> weak = items.stream().filter(i -> Boolean.FALSE.equals(i.get("correct")))
            .collect(Collectors.groupingBy(i -> String.valueOf(i.get("point")), Collectors
                .counting()));
        List<Map<String, Object>> weakPoints = new ArrayList<>();
        weak.forEach((name, count) -> {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("name", name);
            m.put("count", count);
            weakPoints.add(m);
        });
        List<Map<String, Object>> details = new ArrayList<>();
        for (Map<String, Object> item : items) {
            EduQuestionDO q = Db.getById(String.valueOf(item.get("qid")), EduQuestionDO.class);
            Map<String, Object> d = new LinkedHashMap<>();
            d.put("qid", item.get("qid"));
            d.put("correct", item.get("correct"));
            d.put("correctAnswer", q == null ? "题目已删除" : q.getAnswer());
            details.add(d);
        }
        result.put("details", details);
        result.put("weakPoints", weakPoints);
        return result;
    }

    /**
     * 删除测试记录（学生仅本人）。
     */
    public void deleteRecord(String recordId, String role, String currentStudentId) {
        EduRecordDO record = Db.getById(recordId, EduRecordDO.class);
        if (record == null) {
            return;
        }
        if ("student".equals(role) && !record.getStudentId().equals(currentStudentId)) {
            throw new EduException(EduError.FORBIDDEN, EduError.MSG_FORBIDDEN);
        }
        Db.removeById(recordId, EduRecordDO.class);
    }

    /**
     * 统计聚合：testCount/objCount/avg/avgTime/trend/pts/types。
     *
     * <p>看板高频率打开，结果按参数短 TTL 缓存，交卷后立即失效。</p>
     */
    public Map<String, Object> stats(String role, List<String> classIds, String studentId,
        List<String> paperIds) {
        String key = STATS_CACHE_PREFIX + cn.hutool.crypto.digest.DigestUtil.md5Hex(role + "|"
            + classIds + "|" + studentId + "|" + paperIds);
        org.redisson.api.RBucket<String> bucket =
            top.continew.starter.cache.redisson.util.RedisUtils
                .getClient().getBucket(key);
        String cached = bucket.get();
        if (cn.hutool.core.util.StrUtil.isNotBlank(cached)) {
            return cn.hutool.json.JSONUtil.toBean(cached, Map.class);
        }
        Map<String, Object> result = computeStats(role, classIds, studentId, paperIds);
        bucket.set(cn.hutool.json.JSONUtil.toJsonStr(result), java.time.Duration.ofMinutes(2));
        return result;
    }

    private void invalidateStatsCache() {
        top.continew.starter.cache.redisson.util.RedisUtils.getClient().getKeys()
            .deleteByPattern(STATS_CACHE_PREFIX + "*");
        top.continew.starter.cache.redisson.util.RedisUtils.getClient().getKeys()
            .deleteByPattern(WORKBENCH_CACHE_PREFIX + "*");
    }

    private Map<String, Object> computeStats(String role, List<String> classIds, String studentId,
        List<String> paperIds) {
        com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper<EduRecordDO> q =
            Wrappers.lambdaQuery(EduRecordDO.class);
        if (classIds != null) {
            q.in(EduRecordDO::getClassId,
                classIds.isEmpty() ? List.of("__none__") : classIds);
        }
        if (StrUtil.isNotBlank(studentId)) {
            q.eq(EduRecordDO::getStudentId, studentId);
        }
        List<EduRecordDO> records = Db.list(q);
        if (paperIds != null && !paperIds.isEmpty()) {
            records = records.stream().filter(r -> paperIds.contains(r.getPaperId())).collect(
                Collectors.toList());
        }
        records.sort((a, b) -> Long.compare(a.getTs() == null ? 0 : a.getTs(), b.getTs() == null
            ? 0 : b.getTs()));
        int testCount = records.size();
        int objCount = records.stream().mapToInt(r -> r.getObjCount() == null ? 0 : r
            .getObjCount()).sum();
        int avg = records.isEmpty() ? 0 : (int) Math.round(records.stream().mapToInt(r -> r
            .getAccuracy() == null ? 0 : r.getAccuracy()).average().orElse(0));
        int avgTime = records.isEmpty() ? 0 : (int) Math.round(records.stream().mapToInt(r -> r
            .getDuration() == null ? 0 : r.getDuration()).average().orElse(0));
        List<Integer> trend = records.stream().map(r -> r.getAccuracy() == null ? 0 : r
            .getAccuracy()).collect(Collectors.toList());
        Map<String, int[]> pointStat = new HashMap<>();
        Map<String, int[]> typeStat = new HashMap<>();
        for (EduRecordDO record : records) {
            for (Map<String, Object> item : parseItems(record.getItems())) {
                String point = String.valueOf(item.get("point"));
                String type = String.valueOf(item.get("type"));
                boolean right = Boolean.TRUE.equals(item.get("correct"));
                int[] pa = pointStat.computeIfAbsent(point, k -> new int[2]);
                pa[0]++;
                if (right) {
                    pa[1]++;
                }
                int[] ta = typeStat.computeIfAbsent(type, k -> new int[2]);
                ta[0]++;
                if (right) {
                    ta[1]++;
                }
            }
        }
        List<Map<String, Object>> pts = new ArrayList<>();
        pointStat.forEach((name, a) -> {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("name", name);
            m.put("total", a[0]);
            m.put("right", a[1]);
            m.put("rate", a[0] == 0 ? 0 : Math.round(a[1] * 100.0 / a[0]));
            pts.add(m);
        });
        List<Map<String, Object>> types = new ArrayList<>();
        typeStat.forEach((k, a) -> {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("k", k);
            m.put("rate", a[0] == 0 ? 0 : Math.round(a[1] * 100.0 / a[0]));
            types.add(m);
        });
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("testCount", testCount);
        result.put("objCount", objCount);
        result.put("avg", avg);
        result.put("avgTime", avgTime);
        result.put("totalDuration", records.stream().mapToInt(r -> r.getDuration() == null ? 0 : r
            .getDuration()).sum());
        result.put("trend", trend);
        result.put("pts", pts);
        result.put("types", types);
        result.put("dims", List.of(Map.of("name", "正确率", "value", avg), Map.of("name",
            "最近测试", "value", trend.isEmpty() ? 0 : trend.get(trend.size() - 1))));
        result.put("accuracy", avg);
        result.put("grade", gradeOf(avg));
        result.put("weakCount", pts.stream().filter(p -> ((Number) p.get("rate")).intValue() < 60)
            .count());
        return result;
    }

    /**
     * 工作台班级概览。
     */
    public Map<String, Object> workbench() {
        return workbench(null);
    }

    public Map<String, Object> workbench(String teacherId) {
        String key = WORKBENCH_CACHE_PREFIX + (StrUtil.isBlank(teacherId) ? "all" : teacherId);
        org.redisson.api.RBucket<String> bucket =
            top.continew.starter.cache.redisson.util.RedisUtils
                .getClient().getBucket(key);
        String cached = bucket.get();
        if (cn.hutool.core.util.StrUtil.isNotBlank(cached)) {
            return cn.hutool.json.JSONUtil.toBean(cached, Map.class);
        }
        Map<String, Object> result = computeWorkbench(teacherId);
        bucket.set(cn.hutool.json.JSONUtil.toJsonStr(result), java.time.Duration.ofMinutes(2));
        return result;
    }

    private Map<String, Object> computeWorkbench(String teacherId) {
        List<Map<String, Object>> classes = new ArrayList<>();
        for (EduClassDO c : dataService.listClasses(teacherId)) {
            List<EduRecordDO> records =
                Db.lambdaQuery(EduRecordDO.class).eq(EduRecordDO::getClassId, c.getId()).list();
            long studentCount = Db.lambdaQuery(EduStudentDO.class).eq(EduStudentDO::getClassId, c
                .getId()).count();
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("id", c.getId());
            m.put("name", c.getName());
            m.put("studentCount", studentCount);
            m.put("testCount", records.size());
            m.put("avgScore", records.isEmpty() ? 0 : Math.round(records.stream().mapToInt(r -> r
                .getScore() == null ? 0 : r.getScore()).average().orElse(0)));
            m.put("weakPoints", List.of());
            classes.add(m);
        }
        return Map.of("classes", classes);
    }

    private String gradeOf(int accuracy) {
        if (accuracy >= 90) {
            return "A";
        }
        if (accuracy >= 80) {
            return "B";
        }
        if (accuracy >= 70) {
            return "C";
        }
        if (accuracy >= 60) {
            return "D";
        }
        return "E";
    }

    private boolean judge(EduQuestionDO q, String answer) {
        if (answer == null || q.getAnswer() == null) {
            return false;
        }
        String type = q.getType();
        String standard = q.getAnswer().trim();
        String actual = answer.trim();
        if ("multi".equalsIgnoreCase(type)) {
            return sameSet(standard, actual);
        }
        if ("judge".equalsIgnoreCase(type)) {
            String s = normalizeJudge(standard);
            String a = normalizeJudge(actual);
            return s.equals(a);
        }
        return standard.equalsIgnoreCase(actual);
    }

    private String normalizeJudge(String v) {
        if ("正确".equals(v) || "对".equals(v) || "true".equalsIgnoreCase(v) || "1".equals(v)) {
            return "true";
        }
        return "false";
    }

    private boolean sameSet(String a, String b) {
        Set<String> sa = Arrays.stream(a.split("[,，、\\s]+")).filter(StrUtil::isNotBlank).collect(
            Collectors.toCollection(TreeSet::new));
        Set<String> sb = Arrays.stream(b.split("[,，、\\s]+")).filter(StrUtil::isNotBlank).collect(
            Collectors.toCollection(TreeSet::new));
        return sa.equals(sb);
    }

    private List<EduQuestionDO> parseQuestionIds(String ids) {
        if (StrUtil.isBlank(ids)) {
            return List.of();
        }
        List<String> idList = JSONUtil.toList(ids, String.class);
        List<EduQuestionDO> questions = new ArrayList<>();
        for (String id : idList) {
            EduQuestionDO q = Db.getById(id, EduQuestionDO.class);
            if (q != null) {
                questions.add(q);
            }
        }
        return questions;
    }

    private Map<String, Object> resultOf(EduRecordDO record) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("record", record);
        return m;
    }

    @SuppressWarnings("unchecked")
    private List<Map<String, Object>> parseItems(String items) {
        if (StrUtil.isBlank(items)) {
            return java.util.Collections.emptyList();
        }
        return (List<Map<String, Object>>) (List<?>) JSONUtil.parseArray(items).toList(Map.class);
    }
}
