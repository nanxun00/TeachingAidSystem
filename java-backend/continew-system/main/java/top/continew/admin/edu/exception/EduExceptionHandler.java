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

package top.continew.admin.edu.exception;

import cn.hutool.core.util.IdUtil;
import jakarta.servlet.http.HttpServletRequest;
import lombok.extern.slf4j.Slf4j;
import org.springframework.core.annotation.Order;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.validation.BindException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import top.continew.admin.edu.constant.EduError;
import top.continew.starter.web.model.R;

/**
 * 教学模块异常处理（优先级高于框架默认）。
 *
 * <p>应用默认错误状态码也是 HTTP 200，因此所有教学端未捕获异常都在此记录
 * 带请求 ID 的完整堆栈（脱敏，不含请求体/Sa-Token/凭据），返回业务码 1007 与请求 ID，
 * 避免「HTTP 200 但无堆栈」的排障盲区。</p>
 *
 * @author continew
 * @since 1.0.0
 */
@Slf4j
@Order(50)
@RestControllerAdvice(basePackages = {"top.continew.admin.edu", "top.continew.admin.student",
    "top.continew.admin.teacher"})
public class EduExceptionHandler {

    @ExceptionHandler(EduException.class)
    public R handleEduException(EduException e, HttpServletRequest request) {
        String requestId = IdUtil.fastSimpleUUID();
        log.warn("[{}] [{}] {} {} - {} - {}", requestId, request.getMethod(),
            request.getRequestURI(), e.getCode(), e.getMessage(), e.getClass().getName());
        return R.fail(e.getCode(), e.getMessage());
    }

    @ExceptionHandler({HttpMessageNotReadableException.class, BindException.class,
        MethodArgumentNotValidException.class, MissingServletRequestParameterException.class,
        MethodArgumentTypeMismatchException.class})
    public R handleParamException(Exception e, HttpServletRequest request) {
        String requestId = IdUtil.fastSimpleUUID();
        log.warn("[{}] [{}] {} 参数校验失败：{}", requestId, request.getMethod(),
            request.getRequestURI(), e.getMessage());
        return R.fail("400", "请求参数不合法（请求ID：" + requestId + "）");
    }

    @ExceptionHandler(Exception.class)
    public R handleUnexpectedException(Exception e, HttpServletRequest request) {
        String requestId = IdUtil.fastSimpleUUID();
        log.error("[{}] [{}] {} 未捕获异常，业务码={}", requestId, request.getMethod(),
            request.getRequestURI(), EduError.SERVER_ERROR, e);
        return R.fail(EduError.SERVER_ERROR, "服务器异常，请联系管理员（请求ID：" + requestId + "）");
    }
}
