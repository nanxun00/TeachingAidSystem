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
import cn.hutool.crypto.digest.DigestUtil;
import cn.hutool.json.JSONUtil;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.toolkit.Db;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import top.continew.admin.edu.constant.EduError;
import top.continew.admin.edu.exception.EduException;
import top.continew.admin.edu.model.entity.EduChapterDO;
import top.continew.admin.edu.model.entity.EduCourseDO;
import top.continew.admin.edu.model.entity.EduMaterialDO;
import top.continew.admin.edu.model.entity.EduPointDO;
import top.continew.admin.edu.model.entity.EduQuestionDO;
import top.continew.admin.edu.model.entity.EduRecordDO;
import top.continew.admin.edu.model.entity.EduRecordItemDO;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.Stream;

/**
 * AI 与图谱服务。
 *
 * <p>职责边界：Java 查询数据库并打包纯业务数据，Python 只调用大模型生成内容；
 * 发给 Python 的报文不包含 role/studentId/classId 等身份或查询参数。</p>
 *
 * @author continew
 * @since 1.0.0
 */
@Service
@RequiredArgsConstructor
public class EduAiService {

    private final EduAiPythonClient pythonClient;
    private final EduRecordItemService recordItemService;

    // ==================== AI 大模型接口 ====================

    /**
     * AI 学情分析（仅学生端）：把测试答题数据发给 Python，Python 返回一段分析文字。
     *
     * @param studentId  当前学生 ID，仅用于 Java 端查库，不发给 Python
     * @param paperIds   指定试卷 ID，为空表示全部试卷
     * @param reportType 报告类型，仅作为业务参数发给 Python
     * @param paperScope 试卷范围：all=全部试卷，papers=指定试卷，records=指定作答
     */
    public Map<String, Object> analysis(String studentId, List<String> paperIds,
        String reportType, String paperScope) {
        return analysis(studentId, paperIds, List.of(), reportType, paperScope);
    }

    /**
     * AI 学情分析：支持按试卷（paperIds）或按作答记录（recordIds）筛选。
     * recordIds 与 studentId 强绑定，任一记录不属于当前学生即拒绝，避免跨学生读取。
     */
    public Map<String, Object> analysis(String studentId, List<String> paperIds,
        List<String> recordIds, String reportType, String paperScope) {
        List<String> selectedPaperIds = normalizeIds(paperIds);
        List<String> selectedRecordIds = normalizeIds(recordIds);
        LambdaQueryWrapper<EduRecordDO> query = Wrappers.lambdaQuery(EduRecordDO.class)
            .eq(EduRecordDO::getStudentId, studentId);
        if (!selectedRecordIds.isEmpty()) {
            query.in(EduRecordDO::getId, selectedRecordIds);
        }
        if (!selectedPaperIds.isEmpty()) {
            query.in(EduRecordDO::getPaperId, selectedPaperIds);
        }
        List<EduRecordDO> records = Db.list(query);
        if (!selectedRecordIds.isEmpty()) {
            Set<String> owned = records.stream().map(EduRecordDO::getId)
                .collect(Collectors.toSet());
            if (!owned.containsAll(selectedRecordIds)) {
                throw new EduException(EduError.FORBIDDEN, "分析对象与当前身份不一致或作答记录不存在");
            }
        }
        records.sort(Comparator.comparing(r -> r.getTs() == null ? 0L : r.getTs()));
        if (records.isEmpty()) {
            Map<String, Object> report = new LinkedHashMap<>();
            report.put("full", "");
            Map<String, Object> result = new LinkedHashMap<>();
            result.put("report", report);
            result.put("empty", true);
            return result;
        }

        List<Map<String, Object>> testRecords = new ArrayList<>();
        Map<String, EduQuestionDO> questionCache = new HashMap<>();
        for (EduRecordDO record : records) {
            Map<String, Object> item = new LinkedHashMap<>();
            // recordId = 一次考试（一次交卷）的唯一ID；paperId 仅为试卷ID
            item.put("recordId", str(record.getId()));
            item.put("paperId", str(record.getPaperId()));
            item.put("paperName", str(record.getPaperName()));
            item.put("score", record.getScore());
            item.put("total", record.getTotal());
            // 试卷总分（满分）与试卷实际得分，语义明确，score/total 保留兼容
            item.put("fullScore", record.getTotal());
            item.put("earnedScore", record.getScore());
            // 作答明细优先来自数据库 edu_record_item，历史空值按明细兜底
            List<EduRecordItemDO> detailRows = recordItemService.listOrBackfill(record);
            item.put("correctCount", record.getCorrectCount() == null
                ? (int) detailRows.stream().filter(d -> Boolean.TRUE.equals(d.getCorrect())).count()
                : record.getCorrectCount());
            item.put("questionCount", record.getObjCount() == null ? detailRows.size()
                : record.getObjCount());
            item.put("accuracy", record.getAccuracy());
            item.put("durationMinutes", record.getDuration());
            item.put("ts", record.getTs());
            List<Map<String, Object>> answers = new ArrayList<>();
            for (EduRecordItemDO detail : detailRows) {
                String qid = str(detail.getQuestionId());
                EduQuestionDO question = questionCache.computeIfAbsent(qid,
                    id -> StrUtil.isBlank(id) ? null : Db.getById(id, EduQuestionDO.class));
                Map<String, Object> answer = new LinkedHashMap<>();
                answer.put("answerId", str(detail.getId()));
                answer.put("qid", qid);
                answer.put("type", firstText(detail.getQuestionType(), question == null ? null
                    : question.getType()));
                answer.put("point", firstText(detail.getPointName(), question == null ? null
                    : question.getPoint()));
                answer.put("pointId", str(detail.getPointId()));
                answer.put("courseId", str(detail.getCourseId()));
                answer.put("stem", question == null ? "" : str(question.getStem()));
                answer.put("options", question == null ? List.of()
                    : parseArray(question.getOptions()));
                answer.put("correctAnswer", str(detail.getCorrectAnswer()));
                answer.put("studentAnswer", str(detail.getStudentAnswer()));
                answer.put("correct", detail.getCorrect());
                // 每题得分：fullScore=题目满分，gotScore=学生实际得分（答对得满分，答错 0）
                answer.put("fullScore", detail.getFullScore());
                answer.put("gotScore", detail.getGotScore());
                // 每题作答耗时（秒），来自明细表
                answer.put("timeSeconds", detail.getTimeSeconds() == null ? 0
                    : detail.getTimeSeconds());
                answers.add(answer);
            }
            item.put("answers", answers);
            testRecords.add(item);
        }

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("reportType", StrUtil.isBlank(reportType) ? "analysis" : reportType);
        payload.put("paperScope", StrUtil.isBlank(paperScope)
            ? (!selectedRecordIds.isEmpty() ? "records"
                : (selectedPaperIds.isEmpty() ? "all" : "papers"))
            : paperScope);
        if (!selectedRecordIds.isEmpty()) {
            payload.put("recordIds", selectedRecordIds);
        }
        payload.put("paperIds", selectedPaperIds);
        payload.put("paperCount", records.stream().map(EduRecordDO::getPaperId)
            .filter(StrUtil::isNotBlank).distinct().count());
        payload.put("testRecords", testRecords);

        Map<String, Object> response = pythonClient.analyze(payload);
        Map<String, Object> report = new LinkedHashMap<>();
        report.put("full", extractReportText(response));
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("report", report);
        result.put("empty", false);
        return result;
    }

    private List<String> normalizeIds(List<String> ids) {
        return ids == null ? List.of() : ids.stream().filter(StrUtil::isNotBlank)
            .distinct().collect(Collectors.toList());
    }

    /**
     * AI 智能组卷：只读取学生个人题库，Python 只从中挑选，不凭空生成题目。
     */
    public Map<String, Object> generatePaper(String requirement, Map<String, Integer> counts,
        String difficulty, List<String> points, Integer total, String name, String studentId) {
        List<EduQuestionDO> candidates = StrUtil.isBlank(studentId) ? List.of()
            : Db.lambdaQuery(EduQuestionDO.class).eq(EduQuestionDO::getClassId, studentId).list();

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("requirement", StrUtil.isBlank(requirement) ? "" : requirement);
        payload.put("counts", counts == null ? Map.of() : counts);
        payload.put("difficulty", StrUtil.isBlank(difficulty) ? "" : difficulty);
        payload.put("points", points == null ? List.of() : points);
        payload.put("total", total);
        payload.put("questionBank", candidates.stream().map(this::questionSnapshot)
            .collect(Collectors.toList()));

        Map<String, Object> response = candidates.isEmpty() ? null
            : pythonClient.generatePaper(payload);
        Set<String> candidateIds = candidates.stream().map(EduQuestionDO::getId)
            .collect(Collectors.toCollection(LinkedHashSet::new));
        List<String> selectedIds = extractIds(response, candidateIds);
        Map<String, EduQuestionDO> byId = candidates.stream()
            .collect(Collectors.toMap(EduQuestionDO::getId, q -> q, (a, b) -> a,
                LinkedHashMap::new));
        List<Map<String, Object>> questions = new ArrayList<>();
        for (String id : selectedIds) {
            EduQuestionDO q = byId.get(id);
            if (q != null) {
                questions.add(questionSnapshot(q));
            }
        }

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("questions", questions);
        result.put("name", StrUtil.isNotBlank(name) ? name : "智能组卷");
        result.put("msg", questions.isEmpty() ? "AI 组卷服务暂未返回可用题目，请到检索组卷手工选题"
            : "");
        return result;
    }

    /**
     * 教师智能组卷：Java 按课程筛出候选集，Python D 模块只从候选集中选题，Java 复核后回查题目详情。
     *
     * <p>不发送教师身份信息；教师确认后才通过原有试卷接口保存。</p>
     */
    @SuppressWarnings("unchecked")
    public Map<String, Object> generateTeacherPaper(Map<String, Object> constraints, String name) {
        Map<String, Object> req = new LinkedHashMap<>(constraints == null ? Map.of() : constraints);
        String courseId = str(req.get("courseId"));
        requireParam(StrUtil.isNotBlank(courseId), "courseId 不能为空");
        int totalScore = positiveInt(req.get("totalScore"), "totalScore");
        Map<String, Integer> counts = normalizeTypeCounts(req.get("questionCountByType"));
        requireParam(
            !counts.isEmpty() && counts.values().stream().mapToInt(Integer::intValue).sum() > 0,
            "questionCountByType 至少指定一个题型且题数大于 0");

        EduCourseDO course = Db.getById(courseId, EduCourseDO.class);
        requireParam(course != null, "课程不存在");

        Set<String> requiredPoints = toStringList(req.get("requiredKnowledgePointIds")).stream()
            .collect(Collectors.toCollection(LinkedHashSet::new));
        Map<String, Integer> pointScores = nonNegativeIntMap(req.get("knowledgePointScores"),
            "knowledgePointScores");
        Map<String, Double> pointRatios = ratioMap(req.get("knowledgePointRatios"),
            "knowledgePointRatios");
        for (String pointId : pointScores.keySet()) {
            requireParam(!pointRatios.containsKey(pointId), "知识点 " + pointId
                + " 不能同时指定分值和比例");
        }
        int specifiedScore = pointScores.values().stream().mapToInt(Integer::intValue).sum()
            + (int) Math.round(pointRatios.values().stream().mapToDouble(Double::doubleValue)
                .sum() * totalScore);
        requireParam(specifiedScore <= totalScore, "指定知识点分值之和不得超过总分");
        Map<String, Double> difficultyRatios = normalizeDifficultyRatios(
            req.get("targetDifficultyRatio"));
        if (req.get("durationMinutes") != null) {
            positiveInt(req.get("durationMinutes"), "durationMinutes");
        }

        Map<String, String> pointIdByKey = teacherPointIdMap(course);
        List<EduQuestionDO> candidates = Db.lambdaQuery(EduQuestionDO.class)
            .eq(EduQuestionDO::getClassId, course.getClassId()).list().stream()
            .filter(q -> q.getScore() != null && q.getScore() > 0)
            .filter(q -> StrUtil.isNotBlank(q.getType()))
            .filter(q -> pointIdByKey.containsKey(str(q.getPoint())))
            .collect(Collectors.toList());

        Map<String, String> pointIdByQuestion = new HashMap<>();
        Map<String, EduQuestionDO> byId = new LinkedHashMap<>();
        Set<String> candidateIds = new LinkedHashSet<>();
        List<Map<String, Object>> candidatePayload = new ArrayList<>();
        for (EduQuestionDO q : candidates) {
            String qid = str(q.getId());
            if (StrUtil.isBlank(qid)) {
                continue;
            }
            String pointId = pointIdByKey.get(str(q.getPoint()));
            Map<String, Object> candidate = new LinkedHashMap<>();
            candidate.put("questionId", qid);
            candidate.put("courseId", courseId);
            candidate.put("questionType", normalizeType(q.getType()));
            candidate.put("score", q.getScore());
            String difficulty = normalizeDifficulty(q.getDifficulty());
            if (StrUtil.isNotBlank(difficulty)) {
                candidate.put("difficulty", difficulty);
            }
            candidate.put("knowledgePointIds", List.of(pointId));
            candidate.put("active", q.getPublished() == null || q.getPublished() != 0);
            candidatePayload.add(candidate);
            candidateIds.add(qid);
            pointIdByQuestion.put(qid, pointId);
            byId.put(qid, q);
        }

        String candidateSetVersion = DigestUtil.md5Hex(JSONUtil.toJsonStr(candidatePayload));
        if (req.containsKey("candidateSetVersion")) {
            requireParam(candidateSetVersion.equals(str(req.get("candidateSetVersion"))),
                "候选题库已变化，请重新组卷");
        }
        req.put("courseId", courseId);
        req.put("totalScore", totalScore);
        req.put("questionCountByType", counts);
        req.put("candidateSetVersion", candidateSetVersion);
        if (!requiredPoints.isEmpty()) {
            req.put("requiredKnowledgePointIds", new ArrayList<>(requiredPoints));
        }
        if (!pointScores.isEmpty()) {
            req.put("knowledgePointScores", pointScores);
        }
        if (!pointRatios.isEmpty()) {
            req.put("knowledgePointRatios", pointRatios);
        }
        if (!difficultyRatios.isEmpty()) {
            req.put("targetDifficultyRatio", difficultyRatios);
        }

        Set<String> candidatePointIds = new HashSet<>(pointIdByQuestion.values());
        if (!candidatePointIds.containsAll(requiredPoints)
            || !candidatePointIds.containsAll(pointScores.keySet())
            || !candidatePointIds.containsAll(pointRatios.keySet())) {
            return emptyTeacherResult(candidateSetVersion, name);
        }

        Map<String, Object> response;
        try {
            response = candidatePayload.isEmpty() ? null
                : pythonClient.generateTeacherPaper(Map.of("constraints", req,
                    "candidates", candidatePayload));
        } catch (EduException e) {
            if (EduError.SERVER_ERROR.equals(e.getCode())) {
                return emptyTeacherResult(candidateSetVersion, name, e.getMessage(), true);
            }
            throw e;
        }
        List<String> selectedIds = extractIds(response, candidateIds);
        if (selectedIds.isEmpty()) {
            return emptyTeacherResult(candidateSetVersion, name);
        }

        Map<String, Integer> actualCounts = new LinkedHashMap<>();
        Set<String> selectedPoints = new LinkedHashSet<>();
        int actualScore = 0;
        for (String id : selectedIds) {
            EduQuestionDO q = byId.get(id);
            if (q == null) {
                continue;
            }
            actualCounts.merge(normalizeType(q.getType()), 1, Integer::sum);
            actualScore += q.getScore();
            selectedPoints.add(pointIdByQuestion.get(id));
        }
        int requiredCount = counts.values().stream().mapToInt(Integer::intValue).sum();
        if (selectedIds.size() != requiredCount || !actualCounts.equals(counts)
            || actualScore != totalScore || !selectedPoints.containsAll(requiredPoints)) {
            return emptyTeacherResult(candidateSetVersion, name);
        }
        for (Map.Entry<String, Integer> e : pointScores.entrySet()) {
            if (scoreOfPoint(selectedIds, byId, pointIdByQuestion, e.getKey()) != e.getValue()) {
                return emptyTeacherResult(candidateSetVersion, name);
            }
        }
        for (Map.Entry<String, Double> e : pointRatios.entrySet()) {
            int expected = (int) Math.round(e.getValue() * totalScore);
            if (scoreOfPoint(selectedIds, byId, pointIdByQuestion, e.getKey()) != expected) {
                return emptyTeacherResult(candidateSetVersion, name);
            }
        }

        List<Map<String, Object>> questions = new ArrayList<>();
        for (String id : selectedIds) {
            questions.add(questionSnapshot(byId.get(id)));
        }
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("questions", questions);
        result.put("questionIds", selectedIds);
        result.put("candidateSetVersion", candidateSetVersion);
        result.put("name", StrUtil.isNotBlank(name) ? name : "智能组卷");
        result.put("msg", "");
        result.put("pythonError", false);
        return result;
    }

    private Map<String, Object> emptyTeacherResult(String candidateSetVersion, String name) {
        return emptyTeacherResult(candidateSetVersion, name,
            "本次未生成符合要求的试卷，请补充候选题或调整组卷条件后重试", false);
    }

    private Map<String, Object> emptyTeacherResult(String candidateSetVersion, String name,
        String msg, boolean pythonError) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("questions", List.of());
        result.put("questionIds", List.of());
        result.put("candidateSetVersion", candidateSetVersion);
        result.put("name", StrUtil.isNotBlank(name) ? name : "智能组卷");
        result.put("msg", msg);
        result.put("pythonError", pythonError);
        return result;
    }

    private int scoreOfPoint(List<String> selectedIds, Map<String, EduQuestionDO> byId,
        Map<String, String> pointIdByQuestion, String pointId) {
        return selectedIds.stream().filter(id -> pointId.equals(pointIdByQuestion.get(id)))
            .mapToInt(id -> {
                EduQuestionDO q = byId.get(id);
                return q == null || q.getScore() == null ? 0 : q.getScore();
            }).sum();
    }

    private Map<String, String> teacherPointIdMap(EduCourseDO course) {
        Set<String> courseKeys = Stream.of(course.getId(), course.getName())
            .filter(StrUtil::isNotBlank).collect(Collectors.toCollection(LinkedHashSet::new));
        Set<String> chapterKeys = Db.lambdaQuery(EduChapterDO.class)
            .eq(EduChapterDO::getClassId, course.getClassId()).list().stream()
            .filter(ch -> courseKeys.contains(str(ch.getCourse())))
            .flatMap(ch -> Stream.of(str(ch.getId()), str(ch.getName())))
            .filter(StrUtil::isNotBlank).collect(Collectors.toCollection(LinkedHashSet::new));
        Map<String, String> result = new HashMap<>();
        for (EduPointDO p : Db.lambdaQuery(EduPointDO.class)
            .eq(EduPointDO::getClassId, course.getClassId()).list()) {
            if (!chapterKeys.contains(str(p.getChapter())) || StrUtil.isBlank(p.getId())) {
                continue;
            }
            result.put(p.getId(), p.getId());
            if (StrUtil.isNotBlank(p.getName())) {
                result.put(p.getName(), p.getId());
            }
        }
        return result;
    }

    private Map<String, Integer> normalizeTypeCounts(Object value) {
        Map<String, Integer> result = new LinkedHashMap<>();
        for (Map.Entry<String, Object> e : asObjectMap(value, "questionCountByType").entrySet()) {
            String type = normalizeType(e.getKey());
            int count = nonNegativeInt(e.getValue(), "questionCountByType." + e.getKey());
            if (StrUtil.isNotBlank(type) && count > 0) {
                result.merge(type, count, Integer::sum);
            }
        }
        return result;
    }

    private Map<String, Integer> nonNegativeIntMap(Object value, String field) {
        Map<String, Integer> result = new LinkedHashMap<>();
        for (Map.Entry<String, Object> e : asObjectMap(value, field).entrySet()) {
            int count = nonNegativeInt(e.getValue(), field + "." + e.getKey());
            if (count > 0) {
                result.put(e.getKey(), count);
            }
        }
        return result;
    }

    private Map<String, Double> ratioMap(Object value, String field) {
        Map<String, Double> result = new LinkedHashMap<>();
        for (Map.Entry<String, Object> e : asObjectMap(value, field).entrySet()) {
            result.put(e.getKey(), ratio(e.getValue(), field + "." + e.getKey()));
        }
        return result;
    }

    private Map<String, Double> normalizeDifficultyRatios(Object value) {
        Map<String, Double> result = new LinkedHashMap<>();
        for (Map.Entry<String, Object> e : asObjectMap(value, "targetDifficultyRatio").entrySet()) {
            String difficulty = normalizeDifficulty(e.getKey());
            if (StrUtil.isBlank(difficulty)) {
                continue;
            }
            result.merge(difficulty, ratio(e.getValue(), "targetDifficultyRatio." + e.getKey()),
                Double::sum);
        }
        if (result.values().stream().mapToDouble(Double::doubleValue).sum() > 1.0001) {
            throw new EduException(EduError.PARAM, "targetDifficultyRatio 比例之和不得超过 1");
        }
        return result;
    }

    private Map<String, Object> asObjectMap(Object value, String field) {
        if (value == null) {
            return Map.of();
        }
        if (!(value instanceof Map<?, ?> map)) {
            throw new EduException(EduError.PARAM, field + " 必须是对象");
        }
        Map<String, Object> result = new LinkedHashMap<>();
        for (Map.Entry<?, ?> e : map.entrySet()) {
            result.put(str(e.getKey()), e.getValue());
        }
        return result;
    }

    private void requireParam(boolean ok, String message) {
        if (!ok) {
            throw new EduException(EduError.PARAM, message);
        }
    }

    private int positiveInt(Object value, String field) {
        int parsed = integerValue(value, field);
        requireParam(parsed > 0, field + " 必须为正整数");
        return parsed;
    }

    private int nonNegativeInt(Object value, String field) {
        int parsed = integerValue(value, field);
        requireParam(parsed >= 0, field + " 必须为非负整数");
        return parsed;
    }

    private int integerValue(Object value, String field) {
        if (value == null) {
            throw new EduException(EduError.PARAM, field + " 不能为空");
        }
        try {
            return Integer.parseInt(String.valueOf(value));
        } catch (NumberFormatException e) {
            throw new EduException(EduError.PARAM, field + " 必须为整数");
        }
    }

    private double ratio(Object value, String field) {
        if (value == null) {
            throw new EduException(EduError.PARAM, field + " 不能为空");
        }
        try {
            double parsed = Double.parseDouble(String.valueOf(value));
            requireParam(parsed > 0 && parsed <= 1, field + " 必须在 0 到 1 之间");
            return parsed;
        } catch (NumberFormatException e) {
            throw new EduException(EduError.PARAM, field + " 必须为数字");
        }
    }

    private String normalizeType(String value) {
        String v = str(value);
        if (v.isEmpty()) {
            return "";
        }
        return switch (v) {
            case "单选题" -> "single";
            case "多选题" -> "multi";
            case "填空题" -> "blank";
            case "判断题" -> "judge";
            case "简答题" -> "short";
            default -> v.toLowerCase(Locale.ROOT);
        };
    }

    private String normalizeDifficulty(String value) {
        String v = str(value);
        if (v.isEmpty()) {
            return "";
        }
        return switch (v) {
            case "简单" -> "easy";
            case "中等" -> "medium";
            case "困难" -> "hard";
            default -> v.toLowerCase(Locale.ROOT);
        };
    }

    /**
     * AI 解析题目文本：只把文本和解析选项发给 Python。
     */
    @SuppressWarnings("unchecked")
    public Map<String, Object> parseQuestions(String text, String defaultPoint,
        Boolean inferMeta) {
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("text", StrUtil.isBlank(text) ? "" : text);
        payload.put("defaultPoint", StrUtil.isBlank(defaultPoint) ? "" : defaultPoint);
        payload.put("inferMeta", !Boolean.FALSE.equals(inferMeta));

        Map<String, Object> response = pythonClient.parseQuestions(payload);
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("questions", response == null ? List.of()
            : asList(response.get("questions")).stream().filter(Map.class::isInstance)
                .collect(Collectors.toList()));
        result.put("confidences",
            response == null ? List.of() : asList(response.get("confidences")));
        result.put("warnings", response == null ? List.of("AI 解析服务暂不可用")
            : asList(response.get("warnings")));
        result.put("rawText", response == null || StrUtil.isBlank(str(response.get("rawText")))
            ? (text == null ? "" : text) : str(response.get("rawText")));
        return result;
    }

    /**
     * 资料 AI 上传：把待上传内容发给 Python 整理，Java 用整理结果更新资料并回显前端。
     */
    public Map<String, Object> parseMaterial(String content) {
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("content", StrUtil.isBlank(content) ? "" : content);

        Map<String, Object> response = pythonClient.parseMaterial(payload);
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("title", response == null ? "" : firstText(response.get("title"),
            response.get("name")));
        result.put("category", response == null ? "" : firstText(response.get("category"),
            response.get("point")));
        result.put("summary", response == null ? "" : firstText(response.get("summary"),
            response.get("content"), response.get("desc")));
        result.put("keyPoints",
            response == null ? List.of() : toStringList(response.get("keyPoints")));
        result.put("warnings", response == null ? List.of("AI 整理服务暂不可用，已保留原始内容")
            : asList(response.get("warnings")));
        result.put("rawText", StrUtil.isBlank(content) ? "" : content);
        return result;
    }

    // ==================== 知识图谱（Java 构建架构 + Python 生成内容） ====================

    /**
     * 知识图谱：课程为中心、章节围绕课程、知识点围绕章节。
     *
     * <p>架构（nodes/edges）由 Java 从数据库构建；节点内容总结由 Python 大模型生成。
     * Python 服务不可用时降级为只返回架构，contents 为空。</p>
     */
    public Map<String, Object> graph(List<String> scopes, String courseId) {
        return graph(scopes, courseId, true);
    }

    /**
     * generate=false 只返回 Java 构建的图谱架构；generate=true 才请求 Python 生成节点内容。
     */
    public Map<String, Object> graph(List<String> scopes, String courseId, boolean generate) {
        List<EduCourseDO> courses = Db.list(EduCourseDO.class);
        List<EduChapterDO> chapters = Db.list(EduChapterDO.class);
        List<EduPointDO> points = Db.list(EduPointDO.class);
        List<EduMaterialDO> mats = Db.list(EduMaterialDO.class);
        List<EduQuestionDO> questions = Db.list(EduQuestionDO.class);
        if (scopes != null && !scopes.isEmpty()) {
            courses.removeIf(c -> !scopes.contains(c.getClassId()));
            chapters.removeIf(c -> !scopes.contains(c.getClassId()));
            points.removeIf(p -> !scopes.contains(p.getClassId()));
            mats.removeIf(m -> !scopes.contains(m.getClassId()));
            questions.removeIf(q -> !scopes.contains(q.getClassId()));
        }
        List<Map<String, Object>> nodes = new ArrayList<>();
        List<Map<String, Object>> edges = new ArrayList<>();
        for (EduCourseDO c : courses) {
            if (StrUtil.isNotBlank(courseId) && !courseId.equals(c.getId())) {
                continue;
            }
            nodes.add(node(c.getId(), c.getName(), "course", null, 0));
            for (EduChapterDO ch : chapters) {
                if (!c.getId().equals(ch.getCourse()) && !c.getName().equals(ch.getCourse())) {
                    continue;
                }
                nodes.add(node(ch.getId(), ch.getName(), "chapter", c.getId(), 0));
                edge(edges, c.getId(), ch.getId());
                for (EduPointDO p : points) {
                    if (!ch.getId().equals(p.getChapter())
                        && !ch.getName().equals(p.getChapter())) {
                        continue;
                    }
                    long count = mats.stream().filter(m -> p.getId().equals(m.getCat())).count();
                    nodes.add(node(p.getId(), p.getName(), "point", ch.getId(), (int) count));
                    edge(edges, ch.getId(), p.getId());
                }
            }
        }
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("nodes", nodes);
        result.put("edges", edges);
        result.put("contents", generate ? summarizeGraphContents(nodes, mats, questions)
            : Map.of("summaries", Map.of()));
        return result;
    }

    /**
     * 打包纯业务数据发给 Python 做内容总结。
     */
    private Map<String, Object> summarizeGraphContents(List<Map<String, Object>> nodes,
        List<EduMaterialDO> mats, List<EduQuestionDO> questions) {
        List<Map<String, Object>> enrichedNodes = new ArrayList<>();
        for (Map<String, Object> node : nodes) {
            Map<String, Object> item = new LinkedHashMap<>(node);
            String nodeId = str(node.get("id"));
            String nodeName = str(node.get("name"));
            item.put("materialNames", mats.stream()
                .filter(m -> nodeId.equals(m.getCat()) || nodeName.equals(m.getCat()))
                .map(EduMaterialDO::getName).collect(Collectors.toList()));
            item.put("relatedQuestions", questions.stream()
                .filter(q -> nodeId.equals(q.getPoint()) || nodeName.equals(q.getPoint()))
                .map(q -> Map.of("stem", q.getStem() == null ? "" : q.getStem(),
                    "answer", q.getAnswer() == null ? "" : q.getAnswer()))
                .collect(Collectors.toList()));
            enrichedNodes.add(item);
        }
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("nodes", enrichedNodes);
        Map<String, Object> response = pythonClient.summarizeGraph(payload);
        if (response == null || response.isEmpty()) {
            return Map.of("summaries", Map.of());
        }
        Object summaries = response.get("summaries");
        Map<String, Object> contents = new LinkedHashMap<>();
        contents.put("summaries", summaries == null ? Map.of() : summaries);
        if (response.containsKey("overview")) {
            contents.put("overview", response.get("overview"));
        }
        return contents;
    }

    private Map<String, Object> node(String id, String name, String type, String chapter,
        int materials) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("id", id);
        m.put("name", name);
        m.put("type", type);
        if (chapter != null) {
            m.put("chapter", chapter);
        }
        m.put("materials", materials);
        return m;
    }

    private void edge(List<Map<String, Object>> edges, String from, String to) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("from", from);
        m.put("to", to);
        m.put("type", "solid");
        edges.add(m);
    }

    // ==================== 通用工具 ====================

    private Map<String, Object> questionSnapshot(EduQuestionDO q) {
        Map<String, Object> item = new LinkedHashMap<>();
        item.put("id", q.getId());
        item.put("type", q.getType());
        item.put("point", q.getPoint());
        item.put("difficulty", q.getDifficulty());
        item.put("score", q.getScore());
        item.put("stem", q.getStem());
        item.put("options", parseArray(q.getOptions()));
        item.put("answer", q.getAnswer());
        item.put("analysis", q.getAnalysis());
        return item;
    }

    @SuppressWarnings("unchecked")
    private List<Map<String, Object>> parseItems(String items) {
        if (StrUtil.isBlank(items)) {
            return List.of();
        }
        try {
            return (List<Map<String, Object>>) (List<?>) JSONUtil.parseArray(items)
                .toList(Map.class);
        } catch (Exception e) {
            return List.of();
        }
    }

    private List<Object> parseArray(String json) {
        if (StrUtil.isBlank(json)) {
            return List.of();
        }
        try {
            return new ArrayList<>(JSONUtil.parseArray(json));
        } catch (Exception e) {
            return List.of(json);
        }
    }

    private List<Object> asList(Object value) {
        if (value == null) {
            return List.of();
        }
        if (value instanceof List<?> list) {
            return new ArrayList<>(list);
        }
        return List.of(value);
    }

    private List<String> toStringList(Object value) {
        return asList(value).stream().map(this::str).filter(StrUtil::isNotBlank)
            .collect(Collectors.toList());
    }

    private List<String> extractIds(Object response, Set<String> candidateIds) {
        List<String> ids = new ArrayList<>();
        if (response == null) {
            return ids;
        }
        collectIds(response, ids);
        List<String> valid = new ArrayList<>();
        Set<String> seen = new LinkedHashSet<>();
        for (Object id : ids) {
            String value = str(id);
            if (candidateIds.contains(value) && seen.add(value)) {
                valid.add(value);
            }
        }
        return valid;
    }

    private void collectIds(Object value, List<String> ids) {
        if (value instanceof Map<?, ?> map) {
            Object id = map.get("id");
            if (id == null) {
                id = map.get("qid");
            }
            if (id != null) {
                ids.add(str(id));
            }
            for (String key : List.of("questionIds", "ids", "selectedIds", "questions")) {
                if (map.get(key) != null) {
                    collectIds(map.get(key), ids);
                }
            }
            return;
        }
        if (value instanceof Iterable<?> iterable) {
            for (Object item : iterable) {
                collectIds(item, ids);
            }
            return;
        }
        if (value != null) {
            ids.add(str(value));
        }
    }

    private String extractReportText(Object response) {
        if (response == null) {
            return "";
        }
        if (response instanceof Map<?, ?> map) {
            Object report = map.get("report");
            if (report instanceof Map<?, ?> reportMap) {
                String text = firstText(reportMap.get("full"), reportMap.get("text"),
                    reportMap.get("content"), reportMap.get("analysis"));
                if (StrUtil.isNotBlank(text)) {
                    return text;
                }
            }
            return firstText(map.get("full"), map.get("text"), map.get("content"),
                map.get("analysis"), report);
        }
        return str(response);
    }

    private String firstText(Object... values) {
        for (Object value : values) {
            String text = str(value);
            if (StrUtil.isNotBlank(text)) {
                return text;
            }
        }
        return "";
    }

    private String str(Object value) {
        return value == null ? "" : String.valueOf(value);
    }
}
