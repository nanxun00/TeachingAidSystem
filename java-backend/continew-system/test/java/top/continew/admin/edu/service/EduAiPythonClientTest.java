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

import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

/**
 * Verify the Java-to-Python HTTP boundary with an isolated loopback server.
 */
class EduAiPythonClientTest {

    private final EduConcurrencyGuard guard = mock(EduConcurrencyGuard.class);
    private final EduAiPythonClient client = new EduAiPythonClient(guard);
    private final AtomicReference<String> requestPath = new AtomicReference<>();
    private final AtomicReference<String> requestBody = new AtomicReference<>();
    private HttpServer server;
    private volatile String response = "{\"ok\":true}";
    private volatile int status = 200;

    @BeforeEach
    void startServer() throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/", exchange -> {
            try {
                requestPath.set(exchange.getRequestURI().getPath());
                requestBody.set(
                    new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
                byte[] body = response.getBytes(StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(status, body.length);
                exchange.getResponseBody().write(body);
            } finally {
                exchange.close();
            }
        });
        server.start();
        when(guard.acquireAi()).thenReturn("test-token");
        ReflectionTestUtils.setField(client, "baseUrl",
            "http://127.0.0.1:" + server.getAddress().getPort());
        ReflectionTestUtils.setField(client, "timeout", Duration.ofSeconds(3));
        ReflectionTestUtils.setField(client, "graphSummarizePath", "/graph/summarize");
        ReflectionTestUtils.setField(client, "analysisPath", "/analysis");
        ReflectionTestUtils.setField(client, "paperGeneratePath", "/paper/generate");
        ReflectionTestUtils.setField(client, "teacherPaperGeneratePath", "/paper/generate/teacher");
        ReflectionTestUtils.setField(client, "paperParsePath", "/paper/parse");
        ReflectionTestUtils.setField(client, "materialParsePath", "/material/parse");
    }

    @AfterEach
    void stopServer() {
        server.stop(0);
    }

    @Test
    void sendsJsonToEachConfiguredRouteAndReleasesLock() {
        Map<String, Object> payload = Map.of("sample", 1);
        assertEquals(true, client.summarizeGraph(payload).get("ok"));
        assertEquals("/graph/summarize", requestPath.get());
        assertEquals("{\"sample\":1}", requestBody.get());
        assertEquals(true, client.analyze(payload).get("ok"));
        assertEquals("/analysis", requestPath.get());
        assertEquals(true, client.generatePaper(payload).get("ok"));
        assertEquals("/paper/generate", requestPath.get());
        assertEquals(true, client.generateTeacherPaper(payload).get("ok"));
        assertEquals("/paper/generate/teacher", requestPath.get());
        assertEquals(true, client.parseQuestions(payload).get("ok"));
        assertEquals("/paper/parse", requestPath.get());
        assertEquals(true, client.parseMaterial(payload).get("ok"));
        assertEquals("/material/parse", requestPath.get());
        verify(guard, times(6)).releaseAi("test-token");
    }

    @Test
    void handlesPlainTextEmptyResponseAndHttpError() {
        response = "  model result  ";
        assertEquals(Map.of("text", "model result"), client.analyze(Map.of()));
        response = " ";
        assertNull(client.analyze(Map.of()));
        status = 503;
        assertNull(client.analyze(Map.of()));
        verify(guard, times(3)).releaseAi("test-token");
    }
}
