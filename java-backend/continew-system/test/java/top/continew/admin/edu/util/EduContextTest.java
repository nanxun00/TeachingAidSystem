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

package top.continew.admin.edu.util;

import cn.dev33.satoken.stp.StpUtil;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;
import top.continew.admin.edu.exception.EduException;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.mockStatic;

class EduContextTest {

    @Test
    void distinguishesTeacherStudentAndAdministratorIdentities() {
        try (MockedStatic<StpUtil> login = mockStatic(StpUtil.class)) {
            login.when(StpUtil::getLoginId).thenReturn("T_teacher");
            assertEquals("teacher", EduContext.role());
            assertTrue(EduContext.isTeacherOrAdmin());
            assertThrows(EduException.class, EduContext::requireStudentId);

            login.when(StpUtil::getLoginId).thenReturn("S_student");
            assertEquals("student", EduContext.role());
            assertFalse(EduContext.isTeacherOrAdmin());
            assertThrows(EduException.class, EduContext::requireTeacherId);

            login.when(StpUtil::getLoginId).thenReturn(42L);
            assertEquals("42", EduContext.requireLoginId());
            assertEquals("admin", EduContext.role());
            assertTrue(EduContext.isTeacherOrAdmin());
        }
    }

    @Test
    void refusesRequestsWithoutLogin() {
        try (MockedStatic<StpUtil> login = mockStatic(StpUtil.class)) {
            login.when(StpUtil::getLoginId).thenThrow(new IllegalStateException("no login"));
            assertThrows(EduException.class, EduContext::requireLoginId);
        }
    }
}
