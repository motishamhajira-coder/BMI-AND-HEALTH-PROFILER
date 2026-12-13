# Stage 23B - Authentication Backend Implementation Report

## Implementation Summary

Stage 23B adds a beginner-friendly, modular authentication backend to the existing Spring Boot project.

Implemented capabilities:

- User registration
- BCrypt password hashing
- Username duplicate prevention
- Credential validation
- User login
- Session-based authentication
- Logout and session invalidation
- Current-user lookup
- Parameterized SQLite queries

No login or signup frontend was added. The existing BMI, health assessment, and ML recommendation functionality was not modified.

## Files Created

### Backend

- `src/main/java/com/healthprofiler/controller/AuthController.java`
- `src/main/java/com/healthprofiler/service/AuthService.java`
- `src/main/java/com/healthprofiler/database/UserRepository.java`
- `src/main/java/com/healthprofiler/model/UserAccount.java`
- `src/main/java/com/healthprofiler/dto/AuthRequest.java`
- `src/main/java/com/healthprofiler/dto/AuthUser.java`
- `src/main/java/com/healthprofiler/dto/AuthResponse.java`

### Tests

- `src/test/java/com/healthprofiler/AuthControllerIntegrationTest.java`

### Documentation

- `outputs/authentication/Stage_23B_Backend_Implementation_Report.md`
- `outputs/authentication/Stage_23C_Frontend_Integration_Guide.md`

## Files Modified

- `pom.xml`
  - Added `org.springframework.security:spring-security-crypto`
  - This dependency supplies the BCrypt password encoder.

No existing BMI, assessment, recommendation, dataset, preprocessing, or frontend files were changed.

## API Endpoints

### Registration

`POST /api/auth/register`

Request:

```json
{
  "username": "aisha123",
  "password": "mypassword123"
}
```

Success response, HTTP 201:

```json
{
  "success": true,
  "message": "Registration successful",
  "user": null
}
```

Duplicate response, HTTP 409:

```json
{
  "success": false,
  "message": "Username already exists",
  "user": null
}
```

Validation failures return HTTP 400.

### Login

`POST /api/auth/login`

Request:

```json
{
  "username": "aisha123",
  "password": "mypassword123"
}
```

Success response, HTTP 200:

```json
{
  "success": true,
  "message": "Login successful",
  "user": {
    "userId": 1,
    "username": "aisha123"
  }
}
```

A successful login creates a server-side HTTP session and stores `JSESSIONID` in the browser.

Invalid credentials return HTTP 401:

```json
{
  "success": false,
  "message": "Invalid username or password",
  "user": null
}
```

### Logout

`POST /api/auth/logout`

Response, HTTP 200:

```json
{
  "success": true,
  "message": "Logout successful",
  "user": null
}
```

The endpoint invalidates the current HTTP session if it exists.

### Current User

`GET /api/auth/me`

Authenticated response, HTTP 200:

```json
{
  "success": true,
  "message": "Authenticated",
  "user": {
    "userId": 1,
    "username": "aisha123"
  }
}
```

Unauthenticated response, HTTP 401:

```json
{
  "success": false,
  "message": "Authentication required",
  "user": null
}
```

## Security Measures

- Plain-text passwords are never inserted into SQLite.
- Passwords are hashed with BCrypt through `BCryptPasswordEncoder`.
- Login verifies submitted passwords with `BCryptPasswordEncoder.matches()`.
- Database operations use `PreparedStatement` parameters.
- Duplicate usernames are checked before insertion and also protected by the database unique constraint.
- Username length is limited to 50 characters.
- Password length is limited to 8-128 characters.
- The login endpoint uses the generic message `Invalid username or password` for nonexistent users and incorrect passwords.
- Authentication responses never return password hashes.
- HTTP sessions are used to hold the authenticated user.
- Existing BMI and ML endpoints remain public and unchanged.

## Database Behavior

The existing `users` table is reused. No additional table or health data is added.

The runtime password hash is BCrypt, for example:

```text
$2a$10$...
```

The stored value is not equal to the submitted plain-text password.

## Automated Test Results

Executed:

- `mvn -q -DskipTests compile`
- `mvn -q test`

Final Maven results:

- 93 tests executed
- 0 failures
- 0 errors
- 0 skipped

Authentication integration suite:

- 9 tests
- 0 failures
- 0 errors

Authentication tests cover:

- Registration with stored BCrypt hash
- Duplicate username rejection
- Empty username rejection
- Short password rejection
- Maximum username length rejection
- Successful login and session creation
- Incorrect-password rejection
- Unknown-user rejection
- `/me` without login
- Logout session invalidation

Temporary test users were deleted after testing.

## Runtime Verification

The application started successfully on port 8080.

Verified through HTTP:

- Registration returned success.
- Duplicate registration returned HTTP 409.
- Login returned success and the public user object.
- `/me` returned the authenticated user.
- Incorrect password returned HTTP 401.
- Logout returned success.
- `/me` returned HTTP 401 after logout in the integration test.
- `/me` returned HTTP 401 without a login session.

A temporary runtime user was logged in successfully after application restart, confirming account persistence. It was then removed. The final database contained zero users.

## Regression Verification

The existing BMI endpoint `POST /api/bmi/calculate` was smoke-tested after authentication implementation. It returned:

- BMI: `22.49`
- Category: `NORMAL_WEIGHT`

The full Maven suite, including BMI, assessment, conversion, and recommendation tests, passed.

## Known Issues and Limitations

- HTTP sessions are managed by the existing Spring embedded server and are not configured as persistent sessions. Restarting the application does not preserve an existing login session, although the SQLite account remains available and the user can log in again.
- No full Spring Security framework or role system was introduced.
- There is no CSRF protection framework. The frontend and backend are intended to run on the same Spring origin.
- No CORS configuration was added because the existing frontend is served by Spring from the same port.
- This stage implements authentication only; password reset and account management are not included.
