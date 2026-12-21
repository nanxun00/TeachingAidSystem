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
 * 答题明细实体（每题一行，真实落库）。
 *
 * @author continew
 * @since 1.0.0
 */
@Data
@TableName("edu_record_item")
public class EduRecordItemDO implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(type = IdType.ASSIGN_ID)
    private String id;

    /** 所属测试记录ID（edu_record.id） */
    private String recordId;

    private String studentId;

    /** 试卷ID（考试ID） */
    private String paperId;

    /** 课程ID */
    private String courseId;

    /** 知识点ID */
    private String pointId;

    private String questionId;

    /** 知识点名称（冗余展示） */
    private String pointName;

    private String questionType;

    /** 题目满分 */
    private Integer fullScore;

    /** 学生实际得分 */
    private Integer gotScore;

    /** 是否正确 */
    private Boolean correct;

    /** 本题作答耗时（秒） */
    private Integer timeSeconds;

    private String studentAnswer;

    private String correctAnswer;

    private Long ts;
}
