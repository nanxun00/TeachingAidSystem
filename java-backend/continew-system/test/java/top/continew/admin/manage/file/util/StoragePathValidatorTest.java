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

package top.continew.admin.manage.file.util;

import org.junit.jupiter.api.Test;
import top.continew.starter.core.exception.BadRequestException;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * 存储路径校验工具单元测试
 */
class StoragePathValidatorTest {

    @Test
    void validateAcceptsEmptyAndNormalPaths() {
        assertDoesNotThrow(() -> StoragePathValidator.validate(null));
        assertDoesNotThrow(() -> StoragePathValidator.validate(""));
        assertDoesNotThrow(() -> StoragePathValidator.validate("/"));
        assertDoesNotThrow(() -> StoragePathValidator.validate("/user/avatar"));
        assertDoesNotThrow(() -> StoragePathValidator.validate("user/avatar"));
        assertDoesNotThrow(() -> StoragePathValidator.validate("user\\avatar"));
    }

    @Test
    void validateRejectsOsAbsolutePath() {
        assertThrows(BadRequestException.class, () -> StoragePathValidator.validate("C:/data"));
        assertThrows(BadRequestException.class, () -> StoragePathValidator.validate("/D:/data"));
    }

    @Test
    void validateRejectsDoubleSlashAndDotSegments() {
        assertThrows(BadRequestException.class,
            () -> StoragePathValidator.validate("//server/share"));
        assertThrows(BadRequestException.class, () -> StoragePathValidator.validate("a/../b"));
        assertThrows(BadRequestException.class, () -> StoragePathValidator.validate("a/."));
        assertThrows(BadRequestException.class, () -> StoragePathValidator.validate("a/.. "));
    }

    @Test
    void validateRejectsControlCharacters() {
        assertThrows(BadRequestException.class, () -> StoragePathValidator.validate("a/\nb"));
    }

    @Test
    void validateNameAcceptsNormalNames() {
        assertDoesNotThrow(() -> StoragePathValidator.validateName("report.txt"));
        assertDoesNotThrow(() -> StoragePathValidator.validateName("报告 2026.pdf"));
    }

    @Test
    void validateNameRejectsBlankAndOversized() {
        assertThrows(BadRequestException.class, () -> StoragePathValidator.validateName(null));
        assertThrows(BadRequestException.class, () -> StoragePathValidator.validateName("   "));
        assertThrows(BadRequestException.class,
            () -> StoragePathValidator.validateName("a".repeat(256)));
    }

    @Test
    void validateNameRejectsPathSeparatorsAndColon() {
        assertThrows(BadRequestException.class, () -> StoragePathValidator.validateName("a/b"));
        assertThrows(BadRequestException.class, () -> StoragePathValidator.validateName("a\\b"));
        assertThrows(BadRequestException.class, () -> StoragePathValidator.validateName("C:evil"));
        assertThrows(BadRequestException.class,
            () -> StoragePathValidator.validateName("file.txt:evil"));
    }

    @Test
    void validateNameRejectsDotSegmentsAndControlCharacters() {
        assertThrows(BadRequestException.class, () -> StoragePathValidator.validateName("."));
        assertThrows(BadRequestException.class, () -> StoragePathValidator.validateName(".."));
        assertThrows(BadRequestException.class, () -> StoragePathValidator.validateName(".. "));
        assertThrows(BadRequestException.class, () -> StoragePathValidator.validateName("a\tb"));
    }

    @Test
    void normalizeParentPathHandlesBlankAndTrailingSlashes() {
        assertEquals("/", StoragePathValidator.normalizeParentPath(null));
        assertEquals("/", StoragePathValidator.normalizeParentPath(""));
        assertEquals("/", StoragePathValidator.normalizeParentPath("/"));
        assertEquals("/user", StoragePathValidator.normalizeParentPath("user/"));
        assertEquals("/user", StoragePathValidator.normalizeParentPath("/user/"));
        assertEquals("/a/b", StoragePathValidator.normalizeParentPath("a/b//"));
    }

    @Test
    void isSameParentPathComparesNormalizedValues() {
        assertTrue(StoragePathValidator.isSameParentPath(null, "/"));
        assertTrue(StoragePathValidator.isSameParentPath("user/", "/user"));
        assertFalse(StoragePathValidator.isSameParentPath("/user", "/admin"));
    }
}
