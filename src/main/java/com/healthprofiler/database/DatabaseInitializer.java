package com.healthprofiler.database;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

import org.springframework.beans.factory.InitializingBean;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Component;

/**
 * Creates the authentication database and the {@code users} table on startup.
 *
 * <p>The schema is read from {@code db/schema.sql} and uses
 * {@code CREATE TABLE IF NOT EXISTS}, so existing data is never overwritten
 * when the application restarts.</p>
 */
@Component
public class DatabaseInitializer implements InitializingBean {

    private static final String SCHEMA_RESOURCE = "db/schema.sql";

    private final DatabaseConfig databaseConfig;

    public DatabaseInitializer(DatabaseConfig databaseConfig) {
        this.databaseConfig = databaseConfig;
    }

    @Override
    public void afterPropertiesSet() throws Exception {
        initialize();
    }

    /**
     * Applies the schema file to the database. Safe to call multiple times.
     */
    public void initialize() throws IOException, SQLException {
        String schema = readSchema();
        try (Connection connection = databaseConfig.getConnection();
             Statement statement = connection.createStatement()) {
            for (String sqlStatement : schema.split(";")) {
                if (!sqlStatement.trim().isEmpty()) {
                    statement.execute(sqlStatement);
                }
            }
        }
    }

    private String readSchema() throws IOException {
        ClassPathResource resource = new ClassPathResource(SCHEMA_RESOURCE);
        try (InputStream inputStream = resource.getInputStream()) {
            return new String(inputStream.readAllBytes(), StandardCharsets.UTF_8);
        }
    }
}
