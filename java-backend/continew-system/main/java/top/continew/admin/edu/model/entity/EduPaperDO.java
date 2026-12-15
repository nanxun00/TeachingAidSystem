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

package top.continew.admin.edu.model.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.io.Serial;
import java.io.Serializable;

/**
 * 试卷实体
 *
 * @author continew
 * @since 1.0.0
 */
@Data
@TableName("edu_paper")
public class EduPaperDO implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(type = IdType.ASSIGN_ID)
    private String id;

    private String classId;

    private String name;

    /** 学科（前端试卷字段） */
    private String subject;

    /** 试卷导出文件 sys_file.id */
    private Long fileId;

    private String date;

    /** JSON 数组字符串：题目 ID 列表 */
    private String ids;

    /** 归属学生 ID（学生自建试卷），教师试卷为空 */
    private String ownerId;

    /** 是否已发布到学生端（0/1） */
    private Integer published;
}
