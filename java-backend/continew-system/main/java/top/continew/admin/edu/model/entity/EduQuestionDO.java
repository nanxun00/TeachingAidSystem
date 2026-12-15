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
 * 题目实体
 *
 * @author continew
 * @since 1.0.0
 */
@Data
@TableName("edu_question")
public class EduQuestionDO implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(type = IdType.ASSIGN_ID)
    private String id;

    private String classId;

    /** 所属试卷（存试卷 ID 或名称） */
    private String paper;

    /** single / multi / blank / judge */
    private String type;

    private String point;

    /** easy / medium / hard */
    private String difficulty;

    private Integer score;

    private String stem;

    /** JSON 数组字符串 */
    private String options;

    private String answer;

    private String analysis;

    /** 题面图片 JSON 数组 */
    private String images;

    /** 题目附件 JSON 数组（PDF/视频等） */
    private String attachments;

    /** 是否已发布到学生端（0/1） */
    private Integer published;
}
