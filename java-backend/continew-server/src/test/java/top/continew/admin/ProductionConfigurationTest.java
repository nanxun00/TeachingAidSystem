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

package top.continew.admin;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.env.YamlPropertySourceLoader;
import org.springframework.context.support.GenericApplicationContext;
import org.springframework.core.io.ClassPathResource;
import org.springframework.mock.env.MockEnvironment;
import top.continew.admin.config.satoken.AccessTokenSecretValidator;
import top.continew.admin.config.satoken.SaTokenConfiguration;
import top.continew.starter.auth.satoken.autoconfigure.SaTokenExtensionProperties;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Stream;

class ProductionConfigurationTest {

    @Test
    void onlyProbePathsAreAddedToActuatorExclusions() throws IOException {
        MockEnvironment env = new MockEnvironment();
        ClassPathResource prod = new ClassPathResource("config/application-prod.yml");
        new YamlPropertySourceLoader().load("prod", prod)
            .forEach(source -> env.getPropertySources().addLast(source));
        Binder binder = Binder.get(env);
        SaTokenExtensionProperties properties = binder
            .bind("sa-token.extension", SaTokenExtensionProperties.class).get();
        try (GenericApplicationContext context = new GenericApplicationContext()) {
            context.registerBean(ProductionConfigurationTest.class);
            context.refresh();
            SaTokenConfiguration config = new SaTokenConfiguration(properties, null, null,
                context, null, null, null);
            config.configureSaTokenExcludes();
            List<String> paths = Arrays.stream(properties.getSecurity().getExcludes())
                .filter(path -> path.startsWith("/actuator")).toList();
            assertEquals(List.of("/actuator/health/liveness", "/actuator/health/readiness"), paths);
            assertEquals(false, binder.bind("spring.liquibase.enabled", Boolean.class).get());
            assertEquals(false,
                binder.bind("edu.record-item.backfill-on-startup", Boolean.class).get());
        }
    }

    @Test
    void requireIndependentStrongSecrets() {
        MockEnvironment env = new MockEnvironment();
        AccessTokenSecretValidator validator = new AccessTokenSecretValidator(env);
        assertThrows(IllegalStateException.class, validator::validate);
        env.setProperty("sa-token.jwt-secret-key", "a".repeat(32));
        env.setProperty("continew-starter.refresh-token.secret", "b".repeat(31));
        assertThrows(IllegalStateException.class, validator::validate);
        env.setProperty("continew-starter.refresh-token.secret", "a".repeat(32));
        assertThrows(IllegalStateException.class, validator::validate);
        env.setProperty("continew-starter.refresh-token.secret", "b".repeat(32));
        validator.validate();
    }

    @Test
    void excludedServerResourcesMustMatchSystemModule() throws IOException {
        Path server = Path.of("src/main/resources/mapper");
        Path system = Path.of("../continew-system/main/resources/mapper");
        try (Stream<Path> files = Files.walk(server)) {
            for (Path file : files.filter(Files::isRegularFile).toList()) {
                assertEquals(-1L, Files.mismatch(file, system.resolve(server.relativize(file))),
                    file.toString());
            }
        }
    }
}
