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

package top.continew.admin.manage.config.enums;

import org.junit.jupiter.api.Test;
import top.continew.admin.manage.config.model.req.StorageReq;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

/**
 * 存储类型枚举预处理单元测试
 */
class StorageTypeEnumTest {

    @Test
    void pretreatmentAppendsSlashToDomainAndRecyclePath() {
        StorageReq req = new StorageReq();
        req.setDomain("https://cdn.example.com");
        req.setRecycleBinEnabled(true);
        req.setRecycleBinPath("/recycle");

        StorageTypeEnum.OSS.pretreatment(req);

        assertEquals("https://cdn.example.com/", req.getDomain());
        assertEquals("recycle/", req.getRecycleBinPath());
    }

    @Test
    void pretreatmentDoesNothingForBlankValues() {
        StorageReq req = new StorageReq();
        req.setRecycleBinEnabled(false);

        StorageTypeEnum.OSS.pretreatment(req);

        assertNull(req.getDomain());
        assertNull(req.getRecycleBinPath());
    }

    @Test
    void localStorageAppendsSlashToBucketName() {
        StorageReq req = new StorageReq();
        req.setBucketName("data");

        StorageTypeEnum.LOCAL.pretreatment(req);

        assertEquals("data/", req.getBucketName());
    }
}
