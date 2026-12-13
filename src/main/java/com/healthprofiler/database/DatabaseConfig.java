package com.healthprofiler.database;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/**
 * Provides JDBC connections to the SQLite authentication database.
 *
 * <p>The database file location can be configured with the
 * {@code app.database.path} property. By default it lives in the
 * {@code data/} folder at the project root, which keeps it persistent
 * across application restarts.</p>
 */
@Component
public class DatabaseConfig {

    private final Path databasePath;
    private final String jdbcUrl;

    public DatabaseConfig(
            @Value("${app.database.path:data/bmi_health_profiler.db}") String configuredPath) {
        this.databasePath = Paths.get(configuredPath).toAbsolutePath().normalize();
        createParentDirectory();
        this.jdbcUrl = "jdbc:sqlite:" + this.databasePath;
    }

    private void createParentDirectory() {
        Path parent = databasePath.getParent();
        if (parent == null) {
            return;
        }
        try {
            Files.createDirectories(parent);
        } catch (IOException exception) {
            throw new IllegalStateException(
                    "Unable to create database directory: " + parent, exception);
        }
    }

    /**
     * Opens a new connection to the SQLite database.
     * The caller is responsible for closing the connection.
     */
    public Connection getConnection() throws SQLException {
        return DriverManager.getConnection(jdbcUrl);
    }

    public Path getDatabasePath() {
        return databasePath;
    }

    public String getJdbcUrl() {
        return jdbcUrl;
    }
}
