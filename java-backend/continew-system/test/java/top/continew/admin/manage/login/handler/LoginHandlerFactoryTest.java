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

package top.continew.admin.manage.login.handler;

import org.junit.jupiter.api.Test;
import top.continew.admin.manage.login.enums.AuthTypeEnum;
import top.continew.admin.manage.login.model.req.LoginReq;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

/**
 * 登录处理器工厂单元测试
 */
class LoginHandlerFactoryTest {

    @Test
    void returnsHandlerRegisteredForAuthType() {
        LoginHandler<LoginReq> handler = mock(LoginHandler.class);
        when(handler.getAuthType()).thenReturn(AuthTypeEnum.ACCOUNT);

        LoginHandlerFactory factory = new LoginHandlerFactory(List.of(handler));

        assertEquals(handler, factory.getHandler(AuthTypeEnum.ACCOUNT));
        assertNull(factory.getHandler(AuthTypeEnum.EMAIL));
    }

    @Test
    void emptyFactoryReturnsNullForAnyAuthType() {
        assertNull(new LoginHandlerFactory(List.of()).getHandler(AuthTypeEnum.PHONE));
    }
}
