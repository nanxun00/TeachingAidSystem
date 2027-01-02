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

import cn.hutool.core.util.StrUtil;
import cn.hutool.json.JSONUtil;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import top.continew.admin.edu.constant.EduError;
import top.continew.admin.edu.exception.EduException;

import java.time.Duration;
import java.util.Map;

/**
 * Python AI 服务客户端。
 *
 * <p>职责边界：Python 服务只负责调用大模型，不连接任何数据库；Java 端负责查询业务数据、
 * 打包成纯业务 JSON（不含用户身份信息）后 POST 过来，Python 基于传入数据生成内容并返回。</p>
 *
 * @author continew
 * @since 1.0.0
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class EduAiPythonClient {

    private final EduConcurrencyGuard concurrencyGuard;

    @Value("${ai.python.base-url:http://127.0.0.1:8001}")
    private String baseUrl;

    @Value("${ai.python.timeout:60s}")
    private Duration timeout;

    @Value("${ai.python.graph-summarize-path:/graph/summarize}")
    private String graphSummarizePath;

    @Value("${ai.python.analysis-path:/analysis}")
    private String analysisPath;

    @Value("${ai.python.paper-generate-path:/paper/generate}")
    private String paperGeneratePath;

    @Value("${ai.python.paper-generate-teacher-path:/paper/generate/teacher}")
    private String teacherPaperGeneratePath;

    @Value("${ai.python.paper-parse-path:/paper/parse}")
    private String paperParsePath;

    @Value("${ai.python.material-parse-path:/material/parse}")
    private String materialParsePath;

    private RestClient restClient;

    /**
     * 请求 Python 对图谱节点做内容总结。
     */
    public Map<String, Object> summarizeGraph(Map<String, Object> payload) {
        return postMap(graphSummarizePath, payload);
    }

    /**
     * 请求 Python 基于测试答题数据生成学情分析文字；依赖异常显式抛出，便于与空数据区分。
     */
    public Map<String, Object> analyze(Map<String, Object> payload) {
        return requestMap(analysisPath, payload, "AI 学情分析服务暂不可用，请稍后重试");
    }

    /**
     * 请求 Python 从已有题库中挑选组卷题目。
     */
    public Map<String, Object> generatePaper(Map<String, Object> payload) {
        return postMap(paperGeneratePath, payload);
    }

    /**
     * 请求 Python D 模块从教师课程候选题中挑选组卷题目；依赖异常显式抛出，便于与「无解」区分。
     */
    public Map<String, Object> generateTeacherPaper(Map<String, Object> payload) {
        return requestMap(teacherPaperGeneratePath, payload, "AI 组卷服务暂不可用，请稍后重试");
    }

    /**
     * 请求 Python 解析题目文本。
     */
    public Map<String, Object> parseQuestions(Map<String, Object> payload) {
        return postMap(paperParsePath, payload);
    }

    /**
     * 请求 Python 整理资料内容。
     */
    public Map<String, Object> parseMaterial(Map<String, Object> payload) {
        return postMap(materialParsePath, payload);
    }

    /**
     * 统一 POST JSON；Python 返回 JSON 对象时解析为 Map，返回纯文本时包成 {"text": ...}。
     * 调用失败返回 null，由调用方降级处理。
     */
    private Map<String, Object> postMap(String path, Object payload) {
        return requestMap(path, payload, null);
    }

    /**
     * 统一 POST JSON；errorMessage 非空时表示依赖异常需要显式抛出，不再静默降级。
     */
    private Map<String, Object> requestMap(String path, Object payload, String errorMessage) {
        String token = concurrencyGuard.acquireAi();
        try {
            String response = client().post().uri(baseUrl + path)
                .contentType(MediaType.APPLICATION_JSON).body(payload).retrieve()
                .body(String.class);
            if (StrUtil.isBlank(response)) {
                if (errorMessage != null) {
                    throw new EduException(EduError.SERVER_ERROR, errorMessage);
                }
                return null;
            }
            String text = response.trim();
            if (text.startsWith("{")) {
                return JSONUtil.parseObj(text);
            }
            return Map.of("text", text);
        } catch (EduException e) {
            throw e;
        } catch (Exception e) {
            log.warn("调用 Python AI 服务 {} 失败：{}", path, e.getMessage());
            if (errorMessage != null) {
                throw new EduException(EduError.SERVER_ERROR, errorMessage, e);
            }
            return null;
        } finally {
            concurrencyGuard.releaseAi(token);
        }
    }

    private RestClient client() {
        if (restClient == null) {
            SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
            int timeoutMillis = (int) timeout.toMillis();
            factory.setConnectTimeout(timeoutMillis);
            factory.setReadTimeout(timeoutMillis);
            restClient = RestClient.builder().requestFactory(factory).build();
        }
        return restClient;
    }
}
