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

import com.baomidou.mybatisplus.extension.toolkit.Db;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import top.continew.admin.edu.model.entity.EduQuestionDO;
import top.continew.admin.edu.model.entity.EduRecordDO;
import top.continew.admin.edu.model.entity.EduRecordItemDO;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * 历史答题明细回填：应用启动时把 edu_record.items 拆成 edu_record_item 行。
 *
 * <p>幂等：仅回填尚无明细的记录；失败不影响应用启动，学情分析读取时仍会自愈补全。</p>
 *
 * @author continew
 * @since 1.0.0
 */
@Slf4j
@Component
@ConditionalOnProperty(prefix = "edu.record-item", name = "backfill-on-startup",
    havingValue = "true", matchIfMissing = true)
@RequiredArgsConstructor
@Order(100)
public class EduRecordItemBackfillRunner implements ApplicationRunner {

    private final EduRecordItemService recordItemService;

    @Override
    public void run(ApplicationArguments args) {
        try {
            List<EduRecordDO> records = Db.list(EduRecordDO.class);
            if (records.isEmpty()) {
                return;
            }
            List<String> done = Db.lambdaQuery(EduRecordItemDO.class).list().stream()
                .map(EduRecordItemDO::getRecordId).filter(java.util.Objects::nonNull)
                .collect(Collectors.toList());
            int filled = 0;
            for (EduRecordDO record : records) {
                if (done.contains(record.getId())) {
                    continue;
                }
                List<EduQuestionDO> questions = new ArrayList<>();
                for (Map<String, Object> raw : parseItems(record.getItems())) {
                    String qid = String.valueOf(raw.get("qid"));
                    EduQuestionDO q = Db.getById(qid, EduQuestionDO.class);
                    if (q != null) {
                        questions.add(q);
                    }
                }
                if (!questions.isEmpty()) {
                    recordItemService.saveItems(record, questions);
                    filled++;
                }
            }
            if (filled > 0) {
                log.info("答题明细回填完成，共补全 {} 条测试记录", filled);
            }
        } catch (Exception e) {
            log.warn("答题明细回填失败（不影响启动，读取时会自愈补全）：{}", e.getMessage());
        }
    }

    @SuppressWarnings("unchecked")
    private List<Map<String, Object>> parseItems(String items) {
        if (items == null || items.isBlank()) {
            return List.of();
        }
        try {
            return (List<Map<String, Object>>) (List<?>) cn.hutool.json.JSONUtil.parseArray(items)
                .toList(Map.class);
        } catch (Exception e) {
            return List.of();
        }
    }
}
