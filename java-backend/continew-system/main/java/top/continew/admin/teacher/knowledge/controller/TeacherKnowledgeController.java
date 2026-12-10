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

package top.continew.admin.teacher.knowledge.controller;

import cn.hutool.core.util.StrUtil;
import cn.hutool.json.JSONUtil;
import jakarta.servlet.http.HttpServletResponse;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import top.continew.admin.edu.constant.EduError;
import top.continew.admin.edu.exception.EduException;
import top.continew.admin.edu.model.dto.EduBootstrapDTO;
import top.continew.admin.edu.model.entity.EduMaterialDO;
import top.continew.admin.edu.model.entity.EduMaterialFileDO;
import top.continew.admin.edu.service.EduAiService;
import top.continew.admin.edu.service.EduDataService;
import top.continew.admin.edu.util.EduContext;

import java.io.IOException;
import java.util.Map;

/**
 * 教师端知识库 API（bootstrap/课程/章节/知识点/资料）
 *
 * @author continew
 * @since 1.0.0
 */
@Tag(name = "教师端知识库 API")
@RestController
@RequiredArgsConstructor
@RequestMapping("/edu")
public class TeacherKnowledgeController {

    private final EduDataService dataService;
    private final EduAiService aiService;

    @Operation(summary = "全量数据加载")
    @GetMapping("/bootstrap")
    public EduBootstrapDTO bootstrap(@RequestParam(required = false) String scope) {
        String role = EduContext.role();
        String studentId = "student".equals(role) ? EduContext.requireStudentId() : null;
        String teacherId = "teacher".equals(role) ? EduContext.requireTeacherId() : null;
        return dataService.bootstrap(role, studentId, teacherId);
    }

    @Operation(summary = "课程列表")
    @GetMapping("/courses")
    public Object listCourses(@RequestParam(required = false) String classId) {
        String role = EduContext.role();
        if ("student".equals(role)) {
            return dataService.listCourses(classId, true, EduContext.requireStudentId(), null);
        }
        if ("teacher".equals(role)) {
            return dataService.listCourses(classId, false, null, EduContext.requireTeacherId());
        }
        return dataService.listCourses(classId);
    }

    @Operation(summary = "新增课程")
    @PostMapping("/courses")
    public Object addCourse(@RequestBody Map<String, Object> body) {
        String teacherId = EduContext.requireTeacherId();
        String classId = str(body.get("classId"));
        dataService.requireOwnClass(teacherId, classId);
        return dataService.addCourse(classId, str(body.get("name")));
    }

    @Operation(summary = "修改课程")
    @PutMapping("/courses/{id}")
    public Object updateCourse(@PathVariable String id, @RequestBody Map<String, Object> body) {
        dataService.requireOwnCourse(EduContext.requireTeacherId(), id);
        return dataService.updateCourse(id, str(body.get("name")));
    }

    @Operation(summary = "删除课程")
    @DeleteMapping("/courses/{id}")
    public void deleteCourse(@PathVariable String id) {
        dataService.requireOwnCourse(EduContext.requireTeacherId(), id);
        dataService.deleteCourse(id);
    }

    @Operation(summary = "章节列表")
    @GetMapping("/chapters")
    public Object listChapters(@RequestParam(required = false) String classId,
        @RequestParam(required = false) String course) {
        String role = EduContext.role();
        if ("student".equals(role)) {
            return dataService.listChapters(classId, course, true, EduContext.requireStudentId(),
                null);
        }
        if ("teacher".equals(role)) {
            return dataService.listChapters(classId, course, false, null,
                EduContext.requireTeacherId());
        }
        return dataService.listChapters(classId, course);
    }

    @Operation(summary = "新增章节")
    @PostMapping("/chapters")
    public Object addChapter(@RequestBody Map<String, Object> body) {
        String teacherId = EduContext.requireTeacherId();
        String classId = str(body.get("classId"));
        dataService.requireOwnClass(teacherId, classId);
        return dataService.addChapter(classId, str(body.get("course")), str(body.get("name")));
    }

    @Operation(summary = "修改章节")
    @PutMapping("/chapters/{id}")
    public Object updateChapter(@PathVariable String id, @RequestBody Map<String, Object> body) {
        dataService.requireOwnChapter(EduContext.requireTeacherId(), id);
        return dataService.updateChapter(id, str(body.get("name")), str(body.get("course")));
    }

    @Operation(summary = "删除章节")
    @DeleteMapping("/chapters/{id}")
    public void deleteChapter(@PathVariable String id) {
        dataService.requireOwnChapter(EduContext.requireTeacherId(), id);
        dataService.deleteChapter(id);
    }

    @Operation(summary = "知识点列表")
    @GetMapping("/points")
    public Object listPoints(@RequestParam(required = false) String classId,
        @RequestParam(required = false) String chapter) {
        String role = EduContext.role();
        if ("student".equals(role)) {
            return dataService.listPoints(classId, chapter, true, EduContext.requireStudentId(),
                null);
        }
        if ("teacher".equals(role)) {
            return dataService.listPoints(classId, chapter, false, null,
                EduContext.requireTeacherId());
        }
        return dataService.listPoints(classId, chapter);
    }

    @Operation(summary = "新增知识点")
    @PostMapping("/points")
    public Object addPoint(@RequestBody Map<String, Object> body) {
        String teacherId = EduContext.requireTeacherId();
        String classId = str(body.get("classId"));
        dataService.requireOwnClass(teacherId, classId);
        return dataService.addPoint(classId, str(body.get("chapter")), str(body.get("name")));
    }

    @Operation(summary = "修改知识点")
    @PutMapping("/points/{id}")
    public Object updatePoint(@PathVariable String id, @RequestBody Map<String, Object> body) {
        dataService.requireOwnPoint(EduContext.requireTeacherId(), id);
        return dataService.updatePoint(id, str(body.get("name")), str(body.get("chapter")));
    }

    @Operation(summary = "删除知识点")
    @DeleteMapping("/points/{id}")
    public void deletePoint(@PathVariable String id) {
        dataService.requireOwnPoint(EduContext.requireTeacherId(), id);
        dataService.deletePoint(id);
    }

    @Operation(summary = "资料列表")
    @GetMapping("/materials")
    public Object listMaterials(@RequestParam(required = false) String classId,
        @RequestParam(required = false) String course,
        @RequestParam(required = false) String chapter,
        @RequestParam(required = false) String point, @RequestParam(required = false) String type,
        @RequestParam(required = false) String kw) {
        boolean student = "student".equals(EduContext.role());
        String studentId = student ? EduContext.requireStudentId() : null;
        String teacherId = student ? null : EduContext.requireTeacherId();
        return dataService.listMaterials(classId, course, chapter, point, type, kw, student,
            studentId, teacherId);
    }

    @Operation(summary = "资料详情")
    @GetMapping("/materials/{id}")
    public Object getMaterial(@PathVariable String id) {
        String role = EduContext.role();
        boolean student = "student".equals(role);
        String studentId = student ? EduContext.requireStudentId() : null;
        String teacherId = "teacher".equals(role) ? EduContext.requireTeacherId() : null;
        return dataService.getMaterial(id, student, studentId, teacherId);
    }

    @Operation(summary = "新增资料")
    @PostMapping("/materials")
    public Object addMaterial(@RequestBody EduMaterialDO material) {
        if ("student".equals(EduContext.role())) {
            material.setClassId(EduContext.requireStudentId());
            material.setPublished(0);
        } else {
            String teacherId = EduContext.requireTeacherId();
            dataService.requireOwnClass(teacherId, material.getClassId());
        }
        return dataService.addMaterial(material);
    }

    @Operation(summary = "上传资料（内容转发 Python 整理）")
    @PostMapping("/materials/ai-upload")
    public Object aiUpload(@RequestBody Map<String, Object> body) {
        String teacherId = EduContext.requireTeacherId();
        String classId = str(body.get("classId"));
        dataService.requireOwnClass(teacherId, classId);
        String cat = str(body.get("cat"));
        String content = text(body.get("content"));
        if (content.isEmpty()) {
            content = text(body.get("text"));
        }
        EduMaterialDO material = new EduMaterialDO();
        material.setClassId(classId);
        material.setCat(cat);
        material.setType("outline");
        material.setName("上传资料");
        material.setContent(content);
        material.setPublished(0);
        EduMaterialDO saved = dataService.addMaterial(material);

        Map<String, Object> parsed = aiService.parseMaterial(content);
        String title = text(parsed.get("title"));
        String category = text(parsed.get("category"));
        String summary = text(parsed.get("summary"));
        if (!title.isEmpty()) {
            saved.setName(title);
        }
        if (!category.isEmpty()) {
            saved.setCat(category);
        }
        if (!summary.isEmpty()) {
            saved.setContent(summary);
        }
        saved = dataService.updateMaterial(saved);
        return Map.of("material", saved, "parsed", parsed);
    }

    @Operation(summary = "修改资料")
    @PutMapping("/materials/{id}")
    public Object updateMaterial(@PathVariable String id, @RequestBody EduMaterialDO material) {
        if ("student".equals(EduContext.role())) {
            requireOwnMaterial(id);
            material.setClassId(EduContext.requireStudentId());
            material.setPublished(0);
        } else {
            dataService.requireOwnMaterial(EduContext.requireTeacherId(), id);
        }
        material.setId(id);
        return dataService.updateMaterial(material);
    }

    @Operation(summary = "删除资料")
    @DeleteMapping("/materials/{id}")
    public void deleteMaterial(@PathVariable String id) {
        if ("student".equals(EduContext.role())) {
            requireOwnMaterial(id);
        } else {
            dataService.requireOwnMaterial(EduContext.requireTeacherId(), id);
        }
        dataService.deleteMaterial(id);
    }

    @Operation(summary = "上传资料文件（字节存 MySQL）")
    @PostMapping(value = "/materials/{id}/file", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public Object uploadMaterialFile(@PathVariable String id,
        @RequestPart("file") MultipartFile file) {
        if ("student".equals(EduContext.role())) {
            requireOwnMaterial(id);
        } else {
            dataService.requireOwnMaterial(EduContext.requireTeacherId(), id);
        }
        try (java.io.InputStream in = file.getInputStream()) {
            return dataService.saveMaterialFile(id, file.getOriginalFilename(), file
                .getContentType(), in, file.getSize());
        } catch (Exception e) {
            throw new EduException(EduError.PARAM, "读取上传文件失败");
        }
    }

    @Operation(summary = "读取资料文件（从 MySQL 流式输出）")
    @GetMapping("/materials/{id}/file")
    public void downloadMaterialFile(@PathVariable String id, HttpServletResponse response)
        throws IOException {
        String role = EduContext.role();
        boolean student = "student".equals(role);
        String studentId = student ? EduContext.requireStudentId() : null;
        String teacherId = "teacher".equals(role) ? EduContext.requireTeacherId() : null;
        dataService.getMaterial(id, student, studentId, teacherId);
        EduMaterialFileDO file = dataService.getMaterialFile(id);
        String mimeType = StrUtil.isBlank(file.getMimeType()) ? "application/octet-stream"
            : file.getMimeType();
        response.setHeader(HttpHeaders.CONTENT_DISPOSITION, "inline");
        response.setContentType(mimeType);
        if (file.getFileSize() != null && file.getFileSize() > 0) {
            response.setContentLengthLong(file.getFileSize());
        }
        dataService.writeMaterialFileContent(id, response.getOutputStream());
    }

    private void requireOwnMaterial(String id) {
        EduMaterialDO exist = com.baomidou.mybatisplus.extension.toolkit.Db.getById(id,
            EduMaterialDO.class);
        if (exist == null || !EduContext.requireStudentId().equals(exist.getClassId())) {
            throw new EduException(EduError.FORBIDDEN, "只能修改自己的资料");
        }
    }

    @Operation(summary = "整块同步班级")
    @PutMapping("/sync/classes")
    public void syncClasses(
        @RequestBody java.util.List<top.continew.admin.edu.model.entity.EduClassDO> classes) {
        dataService.syncClasses(classes, EduContext.requireTeacherId());
    }

    @Operation(summary = "整块同步知识库")
    @PutMapping("/sync/kb")
    public void syncKb(@RequestBody Map<String, Object> body) {
        dataService.syncKb(
            list(body.get("courses"), top.continew.admin.edu.model.entity.EduCourseDO.class),
            list(body.get("chapters"), top.continew.admin.edu.model.entity.EduChapterDO.class),
            list(body.get("points"), top.continew.admin.edu.model.entity.EduPointDO.class),
            list(body.get("mats"), EduMaterialDO.class), EduContext.requireTeacherId());
    }

    private <T> java.util.List<T> list(Object v, Class<T> clazz) {
        if (v == null) {
            return java.util.List.of();
        }
        return JSONUtil.toList(JSONUtil.toJsonStr(v), clazz);
    }

    private String str(Object v) {
        return v == null ? null : String.valueOf(v);
    }

    private String text(Object v) {
        return v == null ? "" : String.valueOf(v);
    }
}
