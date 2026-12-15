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
 * 教学资料文件实体（字节存 MySQL）。
 *
 * @author continew
 * @since 1.0.0
 */
@Data
@TableName("edu_material_file")
public class EduMaterialFileDO implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /** 关联 edu_material.id，同时作为主键 */
    @TableId(type = IdType.INPUT)
    private String materialId;

    private String fileName;

    private String mimeType;

    private Long fileSize;

    private byte[] content;

    private Long createdAt;
}
