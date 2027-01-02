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

import java.io.Serial;
import java.io.Serializable;
import java.util.List;
import java.util.Map;

/**
 * 教学模块通用轻量响应 DTO 集合。
 *
 * @author continew
 * @since 1.0.0
 */
public final class EduResp {

    private EduResp() {
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class Captcha implements Serializable {

        @Serial
        private static final long serialVersionUID = 1L;
        private String captchaId;
        private String image;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class Login implements Serializable {

        @Serial
        private static final long serialVersionUID = 1L;
        private String token;
        private Map<String, Object> user;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class Id implements Serializable {

        @Serial
        private static final long serialVersionUID = 1L;
        private String id;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class Success implements Serializable {

        @Serial
        private static final long serialVersionUID = 1L;
        private Boolean success;
        private Integer added;
        private Integer published;
        private Integer synced;
        private Integer expireIn;
        private String taskId;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class ListWrapper implements Serializable {

        @Serial
        private static final long serialVersionUID = 1L;
        private List<?> list;
        private Long total;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class MapData implements Serializable {

        @Serial
        private static final long serialVersionUID = 1L;
        private Map<String, Object> data;
    }
}
