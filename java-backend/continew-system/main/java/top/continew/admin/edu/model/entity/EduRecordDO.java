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
 * 测试记录实体
 *
 * @author continew
 * @since 1.0.0
 */
@Data
@TableName("edu_record")
public class EduRecordDO implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(type = IdType.ASSIGN_ID)
    private String id;

    private String studentId;

    /** 学生姓名（前端测试记录字段） */
    private String studentName;

    private String classId;

    private String paperId;

    private String paperName;

    /** 交卷时间戳（毫秒，服务端生成） */
    private Long ts;

    /** JSON 数组字符串：答题明细 */
    private String items;

    private Integer score;

    private Integer total;

    private Integer correctCount;

    private Integer objCount;

    private Integer accuracy;

    private Integer duration;
}
