import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.CertPathValidatorException;
import java.security.cert.CertificateException;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Arrays;
import java.util.List;
import java.util.Set;

import com.mysql.cj.conf.PropertyKey;
import com.mysql.cj.jdbc.JdbcConnection;

/** Run only against the disposable Compose fixture with the candidate's own driver and URL. */
public class JdbcTlsProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1 || !List.of("trusted", "wrong-ca", "wrong-san").contains(args[0])) {
            throw new IllegalArgumentException("Specify a TLS test case");
        }
        String url = Files.readAllLines(Path.of("/app/config/application-prod.yml")).stream()
                .map(String::trim).filter(line -> line.startsWith("url: jdbc:mysql:"))
                .findFirst().orElseThrow().substring("url: ".length());
        String host = args[0].equals("wrong-san") ? "wrong-san" : "mysql";
        url = url.substring(url.indexOf('?'));
        var options = Arrays.asList(url.substring(1).split("&"));
        if (!options.containsAll(List.of("sslMode=VERIFY_IDENTITY",
                "trustCertificateKeyStoreUrl=file:/app/mysql-trust.p12",
                "trustCertificateKeyStoreType=PKCS12", "fallbackToSystemTrustStore=false"))
                || options.stream().filter(o -> o.startsWith("sslMode=")).count() != 1
                || url.contains("allowPublicKeyRetrieval")) {
            throw new IllegalStateException("Unsafe JDBC options");
        }
        try (var db = DriverManager.getConnection("jdbc:mysql://" + host + ":3306/fixture" + url,
                "fixture", System.getenv("DB_PWD")); var stmt = db.createStatement()) {
            if (!args[0].equals("trusted")) throw new AssertionError("Unexpected TLS acceptance");
            stmt.execute("START TRANSACTION READ ONLY");
            var props = db.unwrap(JdbcConnection.class).getPropertySet();
            if (!"VERIFY_IDENTITY".equals(props.getEnumProperty(PropertyKey.sslMode).getStringValue())) {
                throw new AssertionError("Unexpected effective JDBC TLS policy");
            }
            try (var rs = stmt.executeQuery("SELECT CURRENT_USER(), DATABASE(), VERSION(), @@require_secure_transport")) {
                if (!rs.next() || !"fixture@%".equals(rs.getString(1)) || !"fixture".equals(rs.getString(2))
                        || !"8.0.46".equals(rs.getString(3)) || !rs.getBoolean(4)) {
                    throw new AssertionError("Unexpected MySQL fixture identity or transport policy");
                }
                System.out.println("PASS fixture@% fixture MySQL 8.0.46 VERIFY_IDENTITY secure transport required");
            }
            try (var rs = stmt.executeQuery("SHOW SESSION STATUS WHERE Variable_name IN ('Ssl_cipher','Ssl_version')")) {
                var seen = new java.util.HashSet<String>();
                while (rs.next()) {
                    String name = rs.getString(1);
                    String value = rs.getString(2);
                    if (value.isBlank() || ("Ssl_version".equals(name) && !Set.of("TLSv1.2", "TLSv1.3").contains(value))) {
                        throw new AssertionError("Missing or unsafe TLS session");
                    }
                    seen.add(name);
                    System.out.println("PASS " + name + " " + value);
                }
                if (!seen.equals(Set.of("Ssl_cipher", "Ssl_version"))) throw new AssertionError("TLS status missing");
            }
            for (String table : List.of("sys_user", "sys_role_menu", "edu_course", "edu_question",
                                        "edu_paper", "edu_record", "edu_record_item")) {
                try (var rs = stmt.executeQuery("SELECT 1 FROM " + table + " LIMIT 1")) {
                    rs.next(); // An empty result is valid for an empty table.
                    System.out.println("PASS SELECT " + table);
                }
            }
            stmt.execute("ROLLBACK");
        } catch (SQLException failure) {
            if (args[0].equals("trusted")) throw failure;
            boolean rejected = false;
            for (Throwable cause = failure; cause != null; cause = cause.getCause()) {
                if (args[0].equals("wrong-ca") && cause instanceof CertPathValidatorException) {
                    rejected = true;
                }
                if (args[0].equals("wrong-san") && cause instanceof CertificateException
                        && String.valueOf(cause.getMessage()).contains("Server identity verification failed")) {
                    rejected = true;
                }
            }
            if (!rejected) throw failure;
        }
        System.out.println("PASS JDBC " + args[0]);
    }
}
