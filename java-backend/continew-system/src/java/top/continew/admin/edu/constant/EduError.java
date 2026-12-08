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

package top.continew.admin.edu.constant;

/**
 * 教学模块错误码与提示
 *
 * @author continew
 * @since 1.0.0
 */
public final class EduError {

    public static final String PARAM = "1001";
    public static final String UNAUTHORIZED = "1002";
    public static final String FORBIDDEN = "1003";
    public static final String NOT_FOUND_PAPER = "1004";
    public static final String RATE_LIMIT = "1006";
    public static final String SERVER_ERROR = "1007";
    public static final String LLM_TIMEOUT = "1008";
    public static final String FILE_TOO_LARGE = "1010";

    public static final String MSG_UNAUTHORIZED = "请先登录";
    public static final String MSG_FORBIDDEN = "无权访问";
    public static final String MSG_NOT_FOUND_PAPER = "试卷不存在";

    private EduError() {
    }
}
