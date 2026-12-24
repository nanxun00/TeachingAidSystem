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
import top.continew.admin.edu.model.entity.EduChapterDO;
import top.continew.admin.edu.model.entity.EduCourseDO;
import top.continew.admin.edu.model.entity.EduPointDO;
import top.continew.admin.edu.model.entity.EduQuestionDO;
import top.continew.admin.edu.model.entity.EduRecordDO;
import top.continew.admin.edu.model.entity.EduRecordItemDO;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * 答题明细服务：把每题作答落成数据库行，供学情分析等使用。
 *
 * <p>职责：交卷后按题目维度写入 edu_record_item；学情分析读取时若明细缺失
 * （历史数据），依据 edu_record.items 自愈补全，保证新老数据一致。</p>
 *
 * @author continew
 * @since 1.0.0
 */
@Service
@RequiredArgsConstructor
public class EduRecordItemService {

    /**
     * 按测试记录生成并落库明细（先删后插，保证幂等）。
     */
    public void saveItems(EduRecordDO record, List<EduQuestionDO> questions) {
        Db.remove(Wrappers.lambdaQuery(EduRecordItemDO.class)
            .eq(EduRecordItemDO::getRecordId, record.getId()));
        List<EduRecordItemDO> rows = buildRows(record, questions);
        if (!rows.isEmpty()) {
            Db.saveBatch(rows);
        }
    }

    /**
     * 读取明细；若该记录尚无明细（历史数据），依据 items 自愈补全后返回。
     */
    public List<EduRecordItemDO> listOrBackfill(EduRecordDO record) {
        List<EduRecordItemDO> rows = Db.lambdaQuery(EduRecordItemDO.class)
            .eq(EduRecordItemDO::getRecordId, record.getId()).list();
        if (!rows.isEmpty()) {
            return rows;
        }
        List<EduQuestionDO> questions = new ArrayList<>();
        for (Map<String, Object> raw : parseItems(record.getItems())) {
            String qid = str(raw.get("qid"));
            if (StrUtil.isBlank(qid)) {
                continue;
            }
            EduQuestionDO q = Db.getById(qid, EduQuestionDO.class);
            if (q != null) {
                questions.add(q);
            }
        }
        saveItems(record, questions);
        return Db.lambdaQuery(EduRecordItemDO.class)
            .eq(EduRecordItemDO::getRecordId, record.getId()).list();
    }

    /**
     * 依据交卷明细与题目，构建每题数据库行。
     */
    private List<EduRecordItemDO> buildRows(EduRecordDO record, List<EduQuestionDO> questions) {
        Map<String, Map<String, Object>> rawById = new HashMap<>();
        for (Map<String, Object> raw : parseItems(record.getItems())) {
            rawById.put(str(raw.get("qid")), raw);
        }
        Map<String, EduPointDO> pointByName = new HashMap<>();
        for (EduPointDO p : Db.lambdaQuery(EduPointDO.class)
            .eq(EduPointDO::getClassId, record.getClassId()).list()) {
            pointByName.put(p.getName(), p);
            pointByName.put(p.getId(), p);
        }
        Map<String, EduCourseDO> courseById = new HashMap<>();
        for (EduCourseDO c : Db.lambdaQuery(EduCourseDO.class)
            .eq(EduCourseDO::getClassId, record.getClassId()).list()) {
            courseById.put(c.getId(), c);
            courseById.put(c.getName(), c);
        }
        Map<String, EduChapterDO> chapterByName = new HashMap<>();
        for (EduChapterDO ch : Db.lambdaQuery(EduChapterDO.class)
            .eq(EduChapterDO::getClassId, record.getClassId()).list()) {
            chapterByName.put(ch.getName(), ch);
            chapterByName.put(ch.getId(), ch);
        }

        List<EduRecordItemDO> rows = new ArrayList<>();
        for (EduQuestionDO q : questions) {
            Map<String, Object> raw = rawById.get(q.getId());
            if (raw == null) {
                raw = Map.of();
            }
            int fullScore = q.getScore() == null ? 0 : q.getScore();
            boolean correct = Boolean.TRUE.equals(raw.get("correct"));

            EduRecordItemDO row = new EduRecordItemDO();
            row.setRecordId(record.getId());
            row.setStudentId(record.getStudentId());
            row.setPaperId(record.getPaperId());
            row.setQuestionId(q.getId());
            row.setPointName(str(raw.get("point")));
            row.setQuestionType(firstText(str(raw.get("type")), q.getType()));
            row.setFullScore(fullScore);
            row.setGotScore(correct ? fullScore : 0);
            row.setCorrect(correct);
            Integer time = toInt(raw.get("time"));
            row.setTimeSeconds(time == null ? 0 : time);
            row.setStudentAnswer(firstText(str(raw.get("studentAnswer")),
                str(raw.get("answer")), str(raw.get("response"))));
            row.setCorrectAnswer(q.getAnswer());
            row.setTs(record.getTs());

            // 知识点ID：题库 point 存名称或ID，两者都建索引
            EduPointDO point = pointByName.get(str(raw.get("point")));
            if (point == null) {
                point = pointByName.get(q.getPoint());
            }
            if (point != null) {
                row.setPointId(point.getId());
                EduChapterDO chapter = chapterByName.get(point.getChapter());
                if (chapter != null) {
                    EduCourseDO course = courseById.get(chapter.getCourse());
                    if (course != null) {
                        row.setCourseId(course.getId());
                    }
                }
            }
            rows.add(row);
        }
        return rows;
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

    private String firstText(String... values) {
        for (String value : values) {
            if (StrUtil.isNotBlank(value)) {
                return value;
            }
        }
        return "";
    }

    private Integer toInt(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number number) {
            return number.intValue();
        }
        try {
            return Integer.valueOf(String.valueOf(value));
        } catch (NumberFormatException e) {
            return null;
        }
    }

    private String str(Object value) {
        return value == null ? "" : String.valueOf(value);
    }
}
