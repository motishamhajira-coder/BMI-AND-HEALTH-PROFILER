# Stage 23A - User Authentication Database Report

## 1. Overview

Stage 23A adds persistent SQLite storage for future authentication data. The implementation creates the `users` table at application startup and does not implement login, registration, or any authentication workflow. Existing BMI, health assessment, recommendation, and API behavior remains separate from the database.

## 2. Database Technology and Reason for Selection

SQLite was selected as a lightweight, file-based JDBC database. It requires no separate database server and is suitable for this project's local, persistent deployment model.

The JDBC dependency is `org.xerial:sqlite-jdbc:3.45.1.0`.

## 3. Database Location

The configured database path is:

- Relative path: `data/bmi_health_profiler.db`
- Absolute runtime path: `<project-root>/data/bmi_health_profiler.db`

The `data/` directory and `*.db` files are excluded from source control.

## 4. Database Schema

```sql
CREATE TABLE IF NOT EXISTS users (
    user_id       INTEGER      PRIMARY KEY AUTOINCREMENT,
    username      VARCHAR(50)  NOT NULL UNIQUE CHECK (length(trim(username)) > 0),
    password_hash VARCHAR(255) NOT NULL,
    created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

## 5. Column Descriptions

| Column | Type | Description |
|---|---|---|
| `user_id` | INTEGER | Surrogate primary key; automatically assigned and incremented. |
| `username` | VARCHAR(50) | Unique login identifier for future authentication use. |
| `password_hash` | VARCHAR(255) | Reserved for storing a password hash; no authentication code was implemented. |
| `created_at` | TIMESTAMP | Timestamp assigned automatically when a user row is created. |

## 6. Constraints

- `user_id` is the `INTEGER PRIMARY KEY` and uses `AUTOINCREMENT`.
- `username` is `NOT NULL`.
- `username` is `UNIQUE`.
- `username` must satisfy `length(trim(username)) > 0`.
- `password_hash` is `NOT NULL`.
- `created_at` is `NOT NULL` and defaults to `CURRENT_TIMESTAMP`.

Runtime verification confirmed:

- Duplicate usernames are rejected with `UNIQUE constraint failed: users.username`.
- `NULL` usernames are rejected with `NOT NULL constraint failed: users.username`.
- Empty usernames are rejected with `CHECK constraint failed: length(trim(username)) > 0`.
- Whitespace-only usernames are also rejected by the same check constraint.

## 7. Initialization Procedure

`DatabaseInitializer` implements Spring's `InitializingBean`. After Spring properties are initialized, it:

1. Reads `db/schema.sql` from the classpath.
2. Opens a JDBC connection through `DatabaseConfig`.
3. Executes the schema statements.
4. Creates the `users` table only if it does not already exist.

Because the schema uses `CREATE TABLE IF NOT EXISTS`, startup does not overwrite existing database data.

## 8. Dependencies

Added dependency in `pom.xml`:

```xml
<dependency>
    <groupId>org.xerial</groupId>
    <artifactId>sqlite-jdbc</artifactId>
    <version>3.45.1.0</version>
</dependency>
```

## 9. Runtime Verification Results

### Application startup

The Spring Boot application started successfully twice on port 8080:

- First startup created the SQLite database and initialized the `users` table.
- Second startup was a restart used to verify persisted data.

### Database and table creation

- `data/bmi_health_profiler.db` was generated.
- The SQLite catalog contains the `users` table.
- `PRAGMA table_info(users)` returned exactly four columns:
  - `user_id`
  - `username`
  - `password_hash`
  - `created_at`

### Multiple insert test

Two temporary users were inserted successfully:

- `stage23a_alpha`
- `stage23a_beta`

Both rows contained temporary password-hash values and automatically generated IDs/timestamps.

### Constraint tests

As described in the constraints section, duplicate, `NULL`, empty, and whitespace-only usernames were rejected.

### Cleanup

Both temporary rows were deleted after testing. A final database count showed zero remaining users.

## 10. Persistence Verification

The two temporary rows were present after stopping and restarting the Spring Boot application. This confirmed that data persisted in `data/bmi_health_profiler.db`; the rows were subsequently removed.

## 11. Existing Project Regression Test Results

Executed:

- `mvn -q test`
- Exit status: success
- 14 test suites
- 84 tests executed
- 0 failures
- 0 errors
- 0 skipped

Suites included BMI service/controller tests, assessment controller tests, measurement conversion tests, recommendation engine tests, and recommendation controller integration tests.

An additional runtime smoke test sent a valid BMI calculation request to `POST /api/bmi/calculate`. It returned HTTP success and a normal-weight BMI response.

## 12. Files Created and Modified

Created:

- `src/main/resources/db/schema.sql`
- `src/main/java/com/healthprofiler/database/DatabaseConfig.java`
- `src/main/java/com/healthprofiler/database/DatabaseInitializer.java`
- `outputs/authentication/Stage_23A_Database_Report.md`

Modified:

- `pom.xml`
- `src/main/resources/application.properties`
- `.gitignore`

Generated at runtime:

- `data/bmi_health_profiler.db`

No BMI, health assessment, ML recommendation, dataset, or preprocessing files were changed for this stage.

## 13. Final Completion Status

Stage 23A is fully complete. The SQLite database, schema, startup initialization, runtime constraints, restart persistence, cleanup, regression tests, and documentation have been verified.
