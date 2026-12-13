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

package top.continew.admin.manage.login.adapter;

import org.junit.jupiter.api.Test;
import top.continew.admin.manage.config.enums.LogoutModeEnum;
import top.continew.admin.manage.config.enums.ReplacedRangeEnum;
import top.continew.admin.manage.config.model.resp.ClientResp;
import top.continew.starter.auth.refresh.token.enums.LogoutReasonEnum;
import top.continew.starter.auth.refresh.token.enums.SessionReplacementScope;
import top.continew.starter.auth.refresh.token.model.RefreshClientPolicy;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * 客户端配置到会话策略映射单元测试
 */
class RefreshClientPolicyMapperTest {

    private ClientResp client() {
        ClientResp client = new ClientResp();
        client.setClientId("web");
        client.setClientType("PC");
        client.setRefreshTokenTimeout(3600L);
        client.setMaxLoginCount(1);
        client.setIsConcurrent(true);
        return client;
    }

    @Test
    void mapsAllDeviceTypeToAllClientTypes() {
        ClientResp client = client();
        client.setReplacedRange(ReplacedRangeEnum.ALL_DEVICE_TYPE);
        client.setOverflowLogoutMode(LogoutModeEnum.KICKOUT);

        RefreshClientPolicy policy = RefreshClientPolicyMapper.from(client);

        assertEquals("web", policy.clientId());
        assertEquals(SessionReplacementScope.ALL_CLIENT_TYPES, policy.replacementScope());
        assertEquals(LogoutReasonEnum.KICKOUT, policy.overflowLogoutMode());
        assertTrue(policy.concurrent());
    }

    @Test
    void mapsOtherRangeToCurrentClientType() {
        ClientResp client = client();
        client.setReplacedRange(ReplacedRangeEnum.CURR_DEVICE_TYPE);

        RefreshClientPolicy policy = RefreshClientPolicyMapper.from(client);

        assertEquals(SessionReplacementScope.CURRENT_CLIENT_TYPE, policy.replacementScope());
        assertTrue(policy.concurrent());
    }

    @Test
    void handlesNullRangesWithDefaults() {
        RefreshClientPolicy policy = RefreshClientPolicyMapper.from(client());

        assertNull(policy.replacementScope());
        assertEquals(LogoutReasonEnum.REPLACED, policy.overflowLogoutMode());
    }

    @Test
    void nullConcurrentIsMappedToFalse() {
        ClientResp client = client();
        client.setIsConcurrent(null);

        assertFalse(RefreshClientPolicyMapper.from(client).concurrent());
    }
}
