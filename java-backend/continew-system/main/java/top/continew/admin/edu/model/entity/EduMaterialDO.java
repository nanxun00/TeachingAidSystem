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
 * 教学资料实体
 *
 * @author continew
 * @since 1.0.0
 */
@Data
@TableName("edu_material")
public class EduMaterialDO implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(type = IdType.ASSIGN_ID)
    private String id;

    private String classId;

    /** 知识点 ID（前端字段 cat） */
    private String cat;

    /** outline / slides / video / exam */
    private String type;

    private String name;

    private String size;

    private String date;

    private String content;

    private String video;

    private String dur;

    /** sys_file.id，视频/PDF/课件等上传文件 */
    private Long fileId;

    /** 文件访问地址 */
    private String fileUrl;

    /** MIME 类型 */
    private String mimeType;

    /** 文件分类：video/pdf/slides/audio/other */
    private String fileType;

    /** 文件字节数 */
    private Long fileSize;

    /** 视频封面地址 */
    private String coverUrl;

    /** 视频时长（秒） */
    private Integer durationSec;

    /** 排序号 */
    private Integer sortNo;

    /** 是否已发布到学生端（0/1） */
    private Integer published;
}
