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

package top.continew.admin.edu.model.dto;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;
import top.continew.admin.edu.model.entity.EduChapterDO;
import top.continew.admin.edu.model.entity.EduClassDO;
import top.continew.admin.edu.model.entity.EduCourseDO;
import top.continew.admin.edu.model.entity.EduMaterialDO;
import top.continew.admin.edu.model.entity.EduNoticeDO;
import top.continew.admin.edu.model.entity.EduPaperDO;
import top.continew.admin.edu.model.entity.EduPointDO;
import top.continew.admin.edu.model.entity.EduQuestionDO;
import top.continew.admin.edu.model.entity.EduRecordDO;
import top.continew.admin.edu.model.entity.EduStudentDO;

import java.io.Serial;
import java.io.Serializable;
import java.util.List;
import java.util.Map;

/**
 * 教学全量数据（bootstrap）响应。
 *
 * <p>字段名严格对齐前端 {@code EduBootstrapResp}：cats 对应知识点、mats 对应资料，
 * students 额外返回供班级页使用，profile 为当前登录用户摘要。</p>
 *
 * @author continew
 * @since 1.0.0
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class EduBootstrapDTO implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    private List<EduClassDO> classes;
    private List<EduStudentDO> students;
    private List<EduCourseDO> courses;
    private List<EduChapterDO> chapters;
    private List<EduPointDO> cats;
    private List<EduMaterialDO> mats;
    private List<EduQuestionDO> questions;
    private List<EduPaperDO> papers;
    private List<EduRecordDO> records;
    private List<EduNoticeDO> notices;
    private Map<String, Object> profile;

    public static EduBootstrapDTO empty() {
        return EduBootstrapDTO.builder().build();
    }
}
