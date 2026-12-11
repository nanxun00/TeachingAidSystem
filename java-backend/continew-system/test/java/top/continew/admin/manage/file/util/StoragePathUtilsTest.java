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

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

/**
 * 存储路径工具单元测试
 */
class StoragePathUtilsTest {

    @Test
    void normalizeHandlesNullSlashesAndBackslashes() {
        assertEquals("", StoragePathUtils.normalize(null));
        assertEquals("a/b", StoragePathUtils.normalize("/a//b/"));
        assertEquals("a/b", StoragePathUtils.normalize("\\a\\b\\"));
        assertEquals("a/b", StoragePathUtils.normalize("a/b"));
    }

    @Test
    void toDbPathAlwaysStartsWithSlash() {
        assertEquals("/a/b", StoragePathUtils.toDbPath("a/b"));
        assertEquals("/", StoragePathUtils.toDbPath(null));
    }

    @Test
    void thumbnailPathHandlesBlankNameAndParent() {
        assertNull(StoragePathUtils.thumbnailPath("/a", null));
        assertNull(StoragePathUtils.thumbnailPath("/a", "  "));
        assertEquals("/a/thumb.jpg", StoragePathUtils.thumbnailPath("/a/", "thumb.jpg"));
        assertEquals("/thumb.jpg", StoragePathUtils.thumbnailPath(null, "thumb.jpg"));
    }
}
