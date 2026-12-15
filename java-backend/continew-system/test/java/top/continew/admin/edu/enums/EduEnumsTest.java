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

package top.continew.admin.edu.enums;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * 教学模块枚举校验单元测试
 */
class EduEnumsTest {

    @Test
    void difficultyEnumContainsIgnoreCase() {
        assertTrue(DifficultyEnum.contains("easy"));
        assertTrue(DifficultyEnum.contains("HARD"));
        assertTrue(DifficultyEnum.contains("Medium"));
    }

    @Test
    void difficultyEnumRejectsNullAndUnknown() {
        assertFalse(DifficultyEnum.contains(null));
        assertFalse(DifficultyEnum.contains("unknown"));
    }

    @Test
    void noticeStatusEnumValidatesExactValue() {
        assertTrue(NoticeStatusEnum.isValid("1"));
        assertTrue(NoticeStatusEnum.isValid("3"));
        assertFalse(NoticeStatusEnum.isValid(null));
        assertFalse(NoticeStatusEnum.isValid("4"));
    }

    @Test
    void questionAndMaterialEnumsContainTheirValues() {
        assertTrue(QuestionTypeEnum.contains("single"));
        assertTrue(MaterialTypeEnum.contains("video"));
    }
}
