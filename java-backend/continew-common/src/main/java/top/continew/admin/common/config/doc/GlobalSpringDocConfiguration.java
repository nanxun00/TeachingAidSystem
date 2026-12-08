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

package top.continew.admin.common.config.doc;

import org.springdoc.core.models.GroupedOpenApi;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * 全局接口文档配置
 *
 * @author Charles7c
 * @since 4.0.0
 */
@Configuration
public class GlobalSpringDocConfiguration {

    @Bean
    public GroupedOpenApi allModuleApi() {
        // 接口文档只展示本项目实际使用的接口，避免框架自带演示接口干扰阅读
        return GroupedOpenApi.builder()
            .group("all")
            .displayName("教学辅助系统接口")
            .pathsToMatch(
                "/auth/**", "/captcha/**", "/user/**",
                "/system/user/**", "/system/notice/**", "/system/log/**", "/system/option",
                "/system/dept/**", "/system/dict/**",
                "/dashboard/**", "/edu/**")
            .build();
    }

    @Bean
    public GroupedOpenApi commonModuleApi() {
        return GroupedOpenApi.builder()
            .group("common")
            .displayName("通用接口")
            .pathsToMatch("/captcha/**", "/dashboard/**")
            .build();
    }
}
