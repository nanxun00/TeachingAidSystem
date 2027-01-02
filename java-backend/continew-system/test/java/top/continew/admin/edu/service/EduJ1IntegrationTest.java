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

import cn.hutool.extra.spring.SpringUtil;
import cn.hutool.json.JSONUtil;
import com.baomidou.mybatisplus.autoconfigure.MybatisPlusAutoConfiguration;
import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.baomidou.mybatisplus.core.metadata.TableInfoHelper;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.toolkit.Db;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;
import org.mockito.Mockito;
import org.mybatis.spring.annotation.MapperScan;
import org.redisson.Redisson;
import org.redisson.api.RedissonClient;
import org.redisson.config.Config;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.ImportAutoConfiguration;
import org.springframework.boot.data.redis.autoconfigure.DataRedisAutoConfiguration;
import org.springframework.boot.jackson.autoconfigure.JacksonAutoConfiguration;
import org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration;
import org.springframework.boot.jdbc.autoconfigure.DataSourceTransactionManagerAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.transaction.autoconfigure.TransactionAutoConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.TestPropertySource;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import top.continew.admin.edu.constant.EduError;
import top.continew.admin.edu.exception.EduException;
import top.continew.admin.edu.exception.EduExceptionHandler;
import top.continew.admin.edu.model.entity.EduRecordDO;
import top.continew.admin.edu.model.entity.EduRecordItemDO;
import top.continew.admin.edu.util.EduContext;
import top.continew.admin.student.analysis.controller.StudentAnalysisController;
import top.continew.admin.teacher.paper_gen.controller.TeacherPaperGenController;
import top.continew.starter.cache.redisson.autoconfigure.RedissonAutoConfiguration;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

/**
 * J1 / J2 隔离库集成验证：复刻 3 次作答 / 2 个 paperId / items 3-2-0 样本。
 * 每个用例前后清理 edu_record_item 与临时记录，保证夹具可回滚、不触碰线上数据。
 */
@SpringBootTest(classes = EduJ1IntegrationTest.TestConfig.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE)
@TestPropertySource(properties = {
    "spring.datasource.url=jdbc:mysql://127.0.0.1:3306/continew_edu_j1_test?connectionTimeZone=Asia/Shanghai&useSSL=false&useUnicode=true&characterEncoding=utf8&rewriteBatchedStatements=true&allowPublicKeyRetrieval=true&nullCatalogMeansCurrent=true",
    "spring.datasource.username=root",
    "spring.datasource.password=123456",
    "spring.datasource.driver-class-name=com.mysql.cj.jdbc.Driver",
    "spring.liquibase.enabled=false",
    "spring.data.redisson.enabled=true",
    "spring.data.redis.host=127.0.0.1",
    "spring.data.redis.port=6379",
    "spring.data.redisson.mode=SINGLE",
    "mybatis-plus.configuration.database-id=mysql",
    "mybatis-plus.global-config.db-config.id-type=ASSIGN_ID",
    "ai.python.base-url=http://127.0.0.1:8001",
    "ai.python.timeout=10s",
    "logging.level.top.continew.admin=INFO"
})
public class EduJ1IntegrationTest {

    @SpringBootConfiguration
    @ImportAutoConfiguration({DataSourceAutoConfiguration.class,
        DataSourceTransactionManagerAutoConfiguration.class, TransactionAutoConfiguration.class,
        MybatisPlusAutoConfiguration.class, DataRedisAutoConfiguration.class,
        JacksonAutoConfiguration.class, RedissonAutoConfiguration.class})
    @Import({EduExceptionHandler.class, StudentAnalysisController.class,
        TeacherPaperGenController.class,
        top.continew.admin.teacher.classes.controller.TeacherClassController.class,
        EduAiService.class, EduRecordItemService.class, EduDataService.class,
        EduAiPythonClient.class, EduConcurrencyGuard.class, EduExamService.class,
        EduSyncQueueService.class})
    @MapperScan(basePackages = {"top.continew.admin.edu.mapper"},
        markerInterface = BaseMapper.class)
    static class TestConfig {

        @Bean
        public static SpringUtil springUtil() {
            return new SpringUtil();
        }

        @Bean(destroyMethod = "shutdown")
        public RedissonClient redissonClient() {
            Config config = new Config();
            config.useSingleServer().setAddress("redis://127.0.0.1:6379");
            return Redisson.create(config);
        }
    }

    @Autowired
    private StudentAnalysisController analysisController;

    @Autowired
    private TeacherPaperGenController teacherPaperGenController;

    @Autowired
    private EduRecordItemService recordItemService;

    @Autowired
    private EduSyncQueueService syncQueueService;

    @Autowired
    private PlatformTransactionManager transactionManager;

    @BeforeEach
    @AfterEach
    void resetFixture() {
        Db.remove(Wrappers.lambdaQuery(EduRecordItemDO.class));
        Db.remove(Wrappers.lambdaQuery(EduRecordDO.class).likeRight(EduRecordDO::getId, "tmp-j1-"));
        top.continew.starter.cache.redisson.util.RedisUtils.getClient()
            .getList("edu:sync:students:queue").clear();
        top.continew.starter.cache.redisson.util.RedisUtils.getClient()
            .getMap("edu:sync:students:tasks").clear();
        top.continew.starter.cache.redisson.util.RedisUtils.getClient()
            .getBucket("edu:sync:students:running").delete();
    }

    private String copiedId(String type, String studentId, String sourceId) {
        return UUID.nameUUIDFromBytes((type + "|" + studentId + "|" + sourceId)
            .getBytes(StandardCharsets.UTF_8)).toString().replace("-", "");
    }

    private Map<String, Object> analysisBody(String studentId, List<String> paperIds,
        List<String> recordIds, String paperScope) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("scope", "student");
        body.put("studentId", studentId);
        body.put("reportType", "analysis");
        body.put("paperScope", paperScope);
        body.put("paperIds", paperIds == null ? List.of() : paperIds);
        if (recordIds != null) {
            body.put("recordIds", recordIds);
        }
        return body;
    }

    private void writeTrace(String name, Object data) throws Exception {
        Path out = Path.of("target", "payload-capture", name);
        Files.createDirectories(out.getParent());
        Files.writeString(out, JSONUtil.toJsonStr(data), StandardCharsets.UTF_8);
    }

    @Test
    void mapperRegisteredAndAnalysisSuccessTrace() throws Exception {
        String requestId = "j1-ok-" + UUID.randomUUID().toString().substring(0, 8);
        assertTrue(TableInfoHelper.getTableInfo(EduRecordItemDO.class) != null,
            "EduRecordItemDO 必须已注册 Mapper/TableInfo");
        List<EduRecordDO> records = Db.lambdaQuery(EduRecordDO.class)
            .eq(EduRecordDO::getStudentId, "c1-s1").list();
        assertEquals(3, records.size(), "样本应有 3 次作答");

        Map<String, Object> trace = new LinkedHashMap<>();
        trace.put("requestId", requestId);
        trace.put("endpoint", "POST /edu/ai/analysis");
        trace.put("mapperRegistered", true);
        trace.put("traceRoute", "Vue -> Java -> Python -> Vue");

        Map<String, Object> first;
        try (MockedStatic<EduContext> ctx = Mockito.mockStatic(EduContext.class)) {
            ctx.when(EduContext::requireStudentId).thenReturn("c1-s1");
            first = analysisController.analyze(analysisBody("c1-s1", List.of(), List.of(), "all"));
        }
        // 首跑：3(来自 j1-rec-1) + 2(来自 j1-rec-2) + 0(来自 j1-rec-3 空 items) = 5 条
        assertEquals(5, Db.lambdaQuery(EduRecordItemDO.class).count());
        assertEquals(3, Db.lambdaQuery(EduRecordItemDO.class)
            .eq(EduRecordItemDO::getRecordId, "j1-rec-1").count());
        assertEquals(2, Db.lambdaQuery(EduRecordItemDO.class)
            .eq(EduRecordItemDO::getRecordId, "j1-rec-2").count());
        assertEquals(0, Db.lambdaQuery(EduRecordItemDO.class)
            .eq(EduRecordItemDO::getRecordId, "j1-rec-3").count());
        // 检查有效字段：题号、课程、知识点、得分、耗时
        EduRecordItemDO sample = Db.lambdaQuery(EduRecordItemDO.class)
            .eq(EduRecordItemDO::getRecordId, "j1-rec-1").list().get(0);
        assertNotNull(sample.getQuestionId());
        assertNotNull(sample.getCourseId());
        assertNotNull(sample.getPointId());
        assertEquals(5, sample.getFullScore());
        assertNotNull(sample.getGotScore());
        assertNotNull(sample.getTimeSeconds());

        // 二次运行仍是 5 条，空记录不捏造答案
        Map<String, Object> second;
        try (MockedStatic<EduContext> ctx = Mockito.mockStatic(EduContext.class)) {
            ctx.when(EduContext::requireStudentId).thenReturn("c1-s1");
            second = analysisController.analyze(analysisBody("c1-s1", List.of(), List.of(), "all"));
        }
        assertEquals(5, Db.lambdaQuery(EduRecordItemDO.class).count());
        assertEquals(first, second);

        // Python report.full 透传
        Map<?, ?> report = (Map<?, ?>) first.get("report");
        assertNotNull(report);
        assertTrue(String.valueOf(report.get("full")).contains("Python D 组"));
        assertTrue(String.valueOf(report.get("full")).contains("3 次作答、5 条题目明细"));
        trace.put("businessCode", "0");
        trace.put("firstRunItemCount", 5);
        trace.put("secondRunItemCount", 5);
        trace.put("emptyRecordItemCount", 0);
        trace.put("reportFull", report.get("full"));
        trace.put("pythonPayloadFile", "python_analysis_trace.json");
        writeTrace("j1_success_trace.json", trace);
    }

    @Test
    void recordIdsSelectionAndCrossStudentReject() throws Exception {
        Map<String, Object> trace = new LinkedHashMap<>();
        trace.put("requestId", "j1-records-" + UUID.randomUUID().toString().substring(0, 8));
        try (MockedStatic<EduContext> ctx = Mockito.mockStatic(EduContext.class)) {
            ctx.when(EduContext::requireStudentId).thenReturn("c1-s1");
            // 同一 paperId 两次作答，按 recordIds 只选 j1-rec-1（3 题），不应混入 j1-rec-3
            analysisController.analyze(analysisBody("c1-s1", List.of(),
                List.of("j1-rec-1"), "records"));
        }
        assertEquals(3, Db.lambdaQuery(EduRecordItemDO.class).count());
        Map<?, ?> pyTrace = JSONUtil.readJSONObject(
            Path.of("target", "payload-capture", "python_analysis_trace.json").toFile(),
            StandardCharsets.UTF_8);
        Map<?, ?> pyPayload = (Map<?, ?>) pyTrace.get("payload");
        assertEquals("records", pyPayload.get("paperScope"));
        assertEquals(List.of("j1-rec-1"), pyPayload.get("recordIds"));
        trace.put("recordSelection", pyPayload);

        // 跨学生 recordIds 必须拒绝，且不产生任何明细
        String deniedCode = null;
        try (MockedStatic<EduContext> ctx = Mockito.mockStatic(EduContext.class)) {
            ctx.when(EduContext::requireStudentId).thenReturn("c1-s1");
            analysisController.analyze(analysisBody("c1-s1", List.of(),
                List.of("j1-rec-other"), "records"));
            fail("跨学生 recordIds 应被拒绝");
        } catch (EduException e) {
            deniedCode = e.getCode();
        }
        assertEquals(EduError.FORBIDDEN, deniedCode);
        trace.put("crossStudentRejectedCode", deniedCode);
        writeTrace("j1_record_selection_trace.json", trace);
    }

    @Test
    void saveItemsRollsBackOnInsertFailure() {
        EduRecordDO record = Db.getById("j1-rec-1", EduRecordDO.class);
        recordItemService.listOrBackfill(record);
        assertEquals(3, Db.lambdaQuery(EduRecordItemDO.class)
            .eq(EduRecordItemDO::getRecordId, "j1-rec-1").count());

        // 构造超长 studentAnswer（超过 VARCHAR(512)）触发批量插入失败，
        // 目标 recordId 与已有 3 条明细相同，验证「先删后插」在同一事务内回滚
        EduRecordDO bad = new EduRecordDO();
        bad.setId(record.getId());
        bad.setStudentId(record.getStudentId());
        bad.setClassId(record.getClassId());
        bad.setPaperId(record.getPaperId());
        bad.setTs(record.getTs());
        bad.setItems("[{\"qid\":\"stu-q1\",\"correct\":true,\"studentAnswer\":\""
            + "X".repeat(600) + "\"}]");

        TransactionTemplate tx = new TransactionTemplate(transactionManager);
        tx.setPropagationBehavior(TransactionTemplate.PROPAGATION_REQUIRES_NEW);
        assertThrows(Exception.class,
            () -> tx.executeWithoutResult(
                status -> recordItemService.saveItems(bad, List.of(Db.getById("stu-q1",
                    top.continew.admin.edu.model.entity.EduQuestionDO.class)))));

        // 失败后原有 3 条明细必须完整保留（删除已回滚）
        List<EduRecordItemDO> rows = Db.lambdaQuery(EduRecordItemDO.class)
            .eq(EduRecordItemDO::getRecordId, "j1-rec-1").list();
        assertEquals(3, rows.size());
        assertEquals(3, rows.stream().filter(r -> Boolean.TRUE.equals(r.getCorrect())).count()
            + rows.stream().filter(r -> Boolean.FALSE.equals(r.getCorrect())).count());
    }

    @Test
    void concurrentBackfillAndDuplicateQidAndEmptyItems() throws Exception {
        EduRecordDO record = Db.getById("j1-rec-1", EduRecordDO.class);
        ExecutorService pool = Executors.newFixedThreadPool(4);
        CountDownLatch start = new CountDownLatch(1);
        List<Throwable> errors = java.util.Collections.synchronizedList(new ArrayList<>());
        for (int i = 0; i < 4; i++) {
            pool.submit(() -> {
                try {
                    start.await();
                    recordItemService.listOrBackfill(record);
                } catch (Throwable t) {
                    errors.add(t);
                }
            });
        }
        start.countDown();
        pool.shutdown();
        assertTrue(pool.awaitTermination(30, TimeUnit.SECONDS));
        assertTrue(errors.isEmpty(), () -> "并发补写异常：" + errors);
        assertEquals(3, Db.lambdaQuery(EduRecordItemDO.class)
            .eq(EduRecordItemDO::getRecordId, "j1-rec-1").count(), "并发补写不应产生重复行");

        // 重复题号去重
        EduRecordDO dup = new EduRecordDO();
        dup.setId("tmp-j1-dup");
        dup.setStudentId("c1-s1");
        dup.setClassId("c1-s1");
        dup.setPaperId("stu-p1");
        dup.setTs(1774000400000L);
        dup.setItems("[{\"qid\":\"stu-q1\",\"correct\":true},{\"qid\":\"stu-q1\","
            + "\"correct\":true}]");
        Db.save(dup);
        assertEquals(1, recordItemService.listOrBackfill(dup).size());

        // 空 items 不捏造答案
        EduRecordDO empty = new EduRecordDO();
        empty.setId("tmp-j1-empty");
        empty.setStudentId("c1-s1");
        empty.setClassId("c1-s1");
        empty.setPaperId("stu-p1");
        empty.setTs(1774000500000L);
        empty.setItems("");
        Db.save(empty);
        assertTrue(recordItemService.listOrBackfill(empty).isEmpty());
        assertEquals(0, Db.lambdaQuery(EduRecordItemDO.class)
            .eq(EduRecordItemDO::getRecordId, "tmp-j1-empty").count());
    }

    @Test
    void analysisDistinguishesEmptyDataAndDependencyFailure() throws Exception {
        Map<String, Object> trace = new LinkedHashMap<>();
        trace.put("requestId", "j1-err-" + UUID.randomUUID().toString().substring(0, 8));

        // 空数据：学生无任何作答记录，不调用 Python，不捏造答案
        Map<String, Object> emptyResult;
        try (MockedStatic<EduContext> ctx = Mockito.mockStatic(EduContext.class)) {
            ctx.when(EduContext::requireStudentId).thenReturn("c1-s3");
            emptyResult = analysisController.analyze(analysisBody("c1-s3", List.of(),
                List.of(), "all"));
        }
        assertEquals(true, emptyResult.get("empty"));
        assertEquals("", ((Map<?, ?>) emptyResult.get("report")).get("full"));
        trace.put("emptyData", emptyResult);

        // 参数校验失败：跨身份 studentId 不一致
        String paramCode = null;
        try (MockedStatic<EduContext> ctx = Mockito.mockStatic(EduContext.class)) {
            ctx.when(EduContext::requireStudentId).thenReturn("c1-s1");
            analysisController.analyze(analysisBody("c1-s2", List.of(), List.of(), "all"));
            fail("跨身份应被拒绝");
        } catch (EduException e) {
            paramCode = e.getCode();
        }
        assertEquals(EduError.FORBIDDEN, paramCode);
        trace.put("paramOrIdentityRejected", paramCode);

        // 依赖异常：Python 返回 500，显式 1007 而非静默空报告
        String dependencyCode = null;
        String dependencyMsg = null;
        try (MockedStatic<EduContext> ctx = Mockito.mockStatic(EduContext.class)) {
            ctx.when(EduContext::requireStudentId).thenReturn("c1-s1");
            Map<String, Object> body = analysisBody("c1-s1", List.of(), List.of(), "all");
            body.put("reportType", "simulate_python_failure");
            analysisController.analyze(body);
            fail("Python 故障应显式抛出");
        } catch (EduException e) {
            dependencyCode = e.getCode();
            dependencyMsg = e.getMessage();
        }
        assertEquals(EduError.SERVER_ERROR, dependencyCode);
        assertTrue(dependencyMsg.contains("暂不可用"));
        trace.put("dependencyFailure", Map.of("code", dependencyCode, "msg", dependencyMsg));
        writeTrace("j1_dependency_failure_trace.json", trace);
    }

    @Test
    void teacherPaperGeneratedButNotSavedOrPublished() throws Exception {
        // 教师 T_1000000000000000001 拥有课程 k-c1（classId=c1）
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", "教师智能组卷预览");
        Map<String, Object> constraints = new LinkedHashMap<>();
        constraints.put("courseId", "k-c1");
        constraints.put("totalScore", 10);
        constraints.put("questionCountByType", Map.of("单选题", 2));
        body.put("constraints", constraints);
        int paperBefore = Db.lambdaQuery(top.continew.admin.edu.model.entity.EduPaperDO.class)
            .count().intValue();
        Map<String, Object> result;
        try (MockedStatic<EduContext> ctx = Mockito.mockStatic(EduContext.class)) {
            ctx.when(EduContext::requireTeacherId).thenReturn("1000000000000000001");
            result = teacherPaperGenController.generate(body);
        }
        assertNotNull(result.get("questions"));
        assertNotNull(result.get("questionIds"));
        assertNotNull(result.get("candidateSetVersion"));
        assertEquals("教师智能组卷预览", result.get("name"));
        assertNotNull(result.get("msg"));
        assertEquals(2, ((List<?>) result.get("questions")).size(), "Python 从 c1 候选中选 2 题");
        assertEquals(paperBefore,
            Db.lambdaQuery(top.continew.admin.edu.model.entity.EduPaperDO.class)
                .count().intValue(),
            "预览不保存、不发布试卷");
        writeTrace("j2_teacher_preview_trace.json", result);
    }

    @Test
    void teacherPaperForbiddenNoSolutionAndPythonFailure() throws Exception {
        String teacherId = "1000000000000000001";
        Map<String, Object> trace = new LinkedHashMap<>();
        trace.put("requestId", "j2-probe-" + UUID.randomUUID().toString().substring(0, 8));

        // 其他教师课程被拒绝（k-c-other 归属 c3 班，不属于当前教师）
        String forbiddenCode = null;
        try (MockedStatic<EduContext> ctx = Mockito.mockStatic(EduContext.class)) {
            ctx.when(EduContext::requireTeacherId).thenReturn(teacherId);
            teacherPaperGenController.generate(Map.of("constraints", Map.of("courseId",
                "k-c-other")));
            fail("其他教师课程应被拒绝");
        } catch (EduException e) {
            forbiddenCode = e.getCode();
        }
        assertEquals(EduError.FORBIDDEN, forbiddenCode);
        trace.put("otherTeacherCourseRejected", forbiddenCode);

        try (MockedStatic<EduContext> ctx = Mockito.mockStatic(EduContext.class)) {
            ctx.when(EduContext::requireTeacherId).thenReturn(teacherId);
            // 无解：指定候选中不存在的知识点
            Map<String, Object> noSolution = new LinkedHashMap<>();
            noSolution.put("courseId", "k-c1");
            noSolution.put("totalScore", 10);
            noSolution.put("questionCountByType", Map.of("单选题", 2));
            noSolution.put("requiredKnowledgePointIds", List.of("not-exist-point"));
            Map<String, Object> noSolutionResult = teacherPaperGenController.generate(
                Map.of("constraints", noSolution));
            assertEquals(List.of(), noSolutionResult.get("questions"));
            assertEquals(false, noSolutionResult.get("pythonError"));
            assertTrue(String.valueOf(noSolutionResult.get("msg")).contains("未生成符合要求"));
            trace.put("noSolution", noSolutionResult);

            // Python 故障：与「无解」提示明确区分
            Map<String, Object> failing = new LinkedHashMap<>();
            failing.put("courseId", "k-c1");
            failing.put("totalScore", 10);
            failing.put("questionCountByType", Map.of("单选题", 2));
            failing.put("simulate", "python_failure");
            Map<String, Object> failureResult = teacherPaperGenController.generate(
                Map.of("constraints", failing));
            assertEquals(List.of(), failureResult.get("questions"));
            assertEquals(true, failureResult.get("pythonError"));
            assertTrue(String.valueOf(failureResult.get("msg")).contains("暂不可用"));
            assertNotNull(failureResult.get("candidateSetVersion"));
            trace.put("pythonFailure", failureResult);
        }
        writeTrace("j2_no_solution_vs_python_failure.json", trace);
    }

    @Test
    void syncQueueClassIsolationAndFailureRetry() throws Exception {
        String teacherId = "1000000000000000001";
        Map<String, Object> trace = new LinkedHashMap<>();
        trace.put("requestId", "j3-" + UUID.randomUUID().toString().substring(0, 8));

        // 未选班级：教师名下 3 个班级，每名学生只接收自己班级资料，不能合并多班资料
        String allTask = syncQueueService.enqueue(teacherId, null);
        syncQueueService.drain();
        Map<String, Object> allStatus = syncQueueService.status(allTask);
        assertEquals("DONE", allStatus.get("status"));
        assertEquals(3, allStatus.get("synced"));
        assertNotNull(Db.getById(copiedId("course", "c1-s1", "k-c1"),
            top.continew.admin.edu.model.entity.EduCourseDO.class));
        assertNull(Db.getById(copiedId("course", "c1-s1", "k-c3"),
            top.continew.admin.edu.model.entity.EduCourseDO.class), "c1 学生不得收到 c2 课程");
        assertNotNull(Db.getById(copiedId("course", "c2-s1", "k-c3"),
            top.continew.admin.edu.model.entity.EduCourseDO.class));
        assertNull(Db.getById(copiedId("course", "c2-s1", "k-c1"),
            top.continew.admin.edu.model.entity.EduCourseDO.class), "c2 学生不得收到 c1 课程");
        trace.put("allClasses", allStatus);

        // 指定班级：仅同步 c1
        String oneTask = syncQueueService.enqueue(teacherId, "c1");
        syncQueueService.drain();
        assertEquals("DONE", syncQueueService.status(oneTask).get("status"));
        assertEquals(1, syncQueueService.status(oneTask).get("synced"));
        trace.put("specifiedClass", syncQueueService.status(oneTask));

        // 跨班 / 他人班级：入队即拒绝
        String forbiddenCode = null;
        try {
            syncQueueService.enqueue(teacherId, "c3");
            fail("其他教师班级应被拒绝");
        } catch (EduException e) {
            forbiddenCode = e.getCode();
        }
        assertEquals(EduError.FORBIDDEN, forbiddenCode);
        trace.put("crossClassRejectedCode", forbiddenCode);

        // 失败不丢失：临时撤销班级归属使 drain 失败，任务应保留 FAILED 状态
        top.continew.admin.edu.model.entity.EduClassDO cls = Db.getById("c1",
            top.continew.admin.edu.model.entity.EduClassDO.class);
        String originalOwner = cls.getTeacherId();
        String failedTask = syncQueueService.enqueue(teacherId, "c1");
        cls.setTeacherId("1000000000000000002");
        Db.updateById(cls);
        try {
            syncQueueService.drain();
            assertEquals("FAILED", syncQueueService.status(failedTask).get("status"));
            assertEquals(1, top.continew.starter.cache.redisson.util.RedisUtils.getClient()
                .getList("edu:sync:students:queue").size(), "失败任务不得出队丢失");
        } finally {
            cls.setTeacherId(originalOwner);
            Db.updateById(cls);
        }
        trace.put("failedTask", syncQueueService.status(failedTask));

        // 幂等重试：恢复后重试成功，重复 retry 返回 false
        assertTrue(syncQueueService.retry(failedTask));
        assertFalse(syncQueueService.retry(failedTask));
        syncQueueService.drain();
        assertEquals("DONE", syncQueueService.status(failedTask).get("status"));
        assertEquals(1, syncQueueService.status(failedTask).get("synced"));
        assertEquals(0, top.continew.starter.cache.redisson.util.RedisUtils.getClient()
            .getList("edu:sync:students:queue").size());
        trace.put("retriedTask", syncQueueService.status(failedTask));
        writeTrace("j3_sync_trace.json", trace);
    }
}
