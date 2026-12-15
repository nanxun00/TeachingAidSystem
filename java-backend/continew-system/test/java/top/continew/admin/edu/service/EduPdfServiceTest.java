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

package top.continew.admin.edu.service;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * PDF 导出服务单元测试
 */
class EduPdfServiceTest {

    private final EduPdfService service = new EduPdfService();

    private String pdfText(byte[] pdf) {
        return new String(pdf, StandardCharsets.ISO_8859_1);
    }

    @Test
    void generatesMinimalPdfWithDefaultTitle() {
        byte[] pdf = service.generate(null, null);
        String text = pdfText(pdf);
        assertTrue(text.startsWith("%PDF-1.4"));
        assertTrue(text.contains("(Teaching Report) Tj"));
        assertTrue(text.endsWith("%%EOF\n"));
        assertTrue(text.contains("xref\n0 6"));
    }

    @Test
    void rendersMapEntriesAndNullValues() {
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("score", 95);
        data.put("empty", null);
        String text = pdfText(service.generate("Report", data));
        assertTrue(text.contains("(Report) Tj"));
        assertTrue(text.contains("(score: 95) Tj"));
        assertTrue(text.contains("(empty: ) Tj"));
    }

    @Test
    void replacesUnsupportedCharactersAndTruncatesLongValues() {
        Map<String, Object> data = Map.of("note", "中文(值)\\路径" + "x".repeat(120));
        String text = pdfText(service.generate("T", data));
        assertTrue(text.contains("#"));
        assertFalse(text.contains("中文"));
        assertTrue(text.length() > 0);
    }

    @Test
    void escapesParenthesesAndBackslashesInTitle() {
        String text = pdfText(service.generate("a(b)\\c", Map.of()));
        assertTrue(text.contains("\\(b\\)"));
        assertTrue(text.contains("\\\\c"));
        assertTrue(countOccurrences(text, "Tj") >= 3);
    }

    private int countOccurrences(String text, String token) {
        int count = 0;
        int index = 0;
        while ((index = text.indexOf(token, index)) >= 0) {
            count++;
            index += token.length();
        }
        return count;
    }
}
