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

package top.continew.admin.manage.file.enums;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * 文件类型枚举单元测试
 */
class FileTypeEnumTest {

    @Test
    void getByExtensionIsCaseInsensitive() {
        assertEquals(FileTypeEnum.IMAGE, FileTypeEnum.getByExtension("PNG"));
        assertEquals(FileTypeEnum.DOC, FileTypeEnum.getByExtension("pdf"));
        assertEquals(FileTypeEnum.VIDEO, FileTypeEnum.getByExtension("MP4"));
        assertEquals(FileTypeEnum.AUDIO, FileTypeEnum.getByExtension("mp3"));
    }

    @Test
    void getByExtensionFallsBackToUnknown() {
        assertEquals(FileTypeEnum.UNKNOWN, FileTypeEnum.getByExtension(null));
        assertEquals(FileTypeEnum.UNKNOWN, FileTypeEnum.getByExtension(""));
        assertEquals(FileTypeEnum.UNKNOWN, FileTypeEnum.getByExtension("xyz"));
    }

    @Test
    void getAllExtensionsContainsKnownExtensions() {
        assertTrue(FileTypeEnum.getAllExtensions().contains("jpg"));
        assertTrue(FileTypeEnum.getAllExtensions().contains("docx"));
    }
}
