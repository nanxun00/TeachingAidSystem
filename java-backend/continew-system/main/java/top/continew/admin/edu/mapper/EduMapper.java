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

package top.continew.admin.edu.mapper;

import top.continew.starter.data.mapper.BaseMapper;
import top.continew.admin.edu.model.entity.EduChapterDO;
import top.continew.admin.edu.model.entity.EduClassDO;
import top.continew.admin.edu.model.entity.EduCourseDO;
import top.continew.admin.edu.model.entity.EduMaterialDO;
import top.continew.admin.edu.model.entity.EduMaterialFileDO;
import top.continew.admin.edu.model.entity.EduNoticeDO;
import top.continew.admin.edu.model.entity.EduPaperDO;
import top.continew.admin.edu.model.entity.EduPointDO;
import top.continew.admin.edu.model.entity.EduQuestionDO;
import top.continew.admin.edu.model.entity.EduRecordDO;
import top.continew.admin.edu.model.entity.EduRecordItemDO;
import top.continew.admin.edu.model.entity.EduStudentDO;
import top.continew.admin.edu.model.entity.EduTeacherDO;

/**
 * 教学模块 Mapper 聚合接口。
 *
 * <p>各实体使用 MyBatis-Plus {@link BaseMapper} 的通用能力即可满足细粒度 CRUD；
 * 这里以接口继承的方式集中声明，供 Service 通过 {@code Db} 或直接注入使用。</p>
 *
 * @author continew
 * @since 1.0.0
 */
public interface EduMapper extends BaseMapper<EduClassDO> {

    // 仅作标记；具体实体的 CRUD 通过 MyBatis-Plus Db 工具类完成，无需为每个实体声明独立 Mapper。
    interface Class extends BaseMapper<EduClassDO> {
    }

    interface Student extends BaseMapper<EduStudentDO> {
    }

    interface Teacher extends BaseMapper<EduTeacherDO> {
    }

    interface Course extends BaseMapper<EduCourseDO> {
    }

    interface Chapter extends BaseMapper<EduChapterDO> {
    }

    interface Point extends BaseMapper<EduPointDO> {
    }

    interface Material extends BaseMapper<EduMaterialDO> {
    }

    interface MaterialFile extends BaseMapper<EduMaterialFileDO> {
    }

    interface Question extends BaseMapper<EduQuestionDO> {
    }

    interface Paper extends BaseMapper<EduPaperDO> {
    }

    interface Record extends BaseMapper<EduRecordDO> {
    }

    interface RecordItem extends BaseMapper<EduRecordItemDO> {
    }

    interface Notice extends BaseMapper<EduNoticeDO> {
    }
}
