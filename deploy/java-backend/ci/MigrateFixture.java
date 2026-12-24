import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import liquibase.Contexts;
import liquibase.LabelExpression;
import liquibase.Liquibase;
import liquibase.database.DatabaseFactory;
import liquibase.database.jvm.JdbcConnection;
import liquibase.resource.DirectoryResourceAccessor;

// Invoked only within the isolated integration network.
class MigrateFixture {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Expected the fixture changelog root");
        }
        System.setProperty("liquibase.changelogLockWaitTimeInMinutes", "0");
        try (Connection connection = DriverManager.getConnection(
                "jdbc:mysql://mysql:3306/fixture?sslMode=VERIFY_IDENTITY"
                        + "&trustCertificateKeyStoreUrl=file:/fixture/tls/trusted.p12"
                        + "&trustCertificateKeyStoreType=PKCS12&fallbackToSystemTrustStore=false",
                "fixture", System.getenv("FIXTURE_PASSWORD"));
             DirectoryResourceAccessor sources = new DirectoryResourceAccessor(Path.of(args[0]));
             Liquibase liquibase = new Liquibase("db/changelog/db.changelog-master.yaml", sources,
                 DatabaseFactory.getInstance().findCorrectDatabaseImplementation(new JdbcConnection(connection)))) {
            liquibase.update(new Contexts(), new LabelExpression());
        }
    }
}
