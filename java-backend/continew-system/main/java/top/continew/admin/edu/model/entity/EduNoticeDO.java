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
 * 教学公告实体
 *
 * @author continew
 * @since 1.0.0
 */
@Data
@TableName("edu_notice")
public class EduNoticeDO implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(type = IdType.ASSIGN_ID)
    private String id;

    private String title;

    /** 1 教学通知 / 2 系统公告 / 3 资源更新 */
    private String type;

    private String content;

    /** 公告附件 JSON 数组 */
    private String attachments;

    private String createUserString;

    /** 1 全体 / 2 教师 / 3 学生 / 4 访客 */
    private String noticeScope;

    /** 1 系统消息 / 2 登录弹窗 */
    private String noticeMethods;

    /** 1 草稿 / 2 待发布 / 3 已发布 */
    private String status;

    private Integer isTiming;

    private Long publishTime;
}
