# Stage 23C - Authentication Frontend Integration Guide

## 1. Project Overview

The BMI & Health Profiler authentication backend provides registration, login, logout, and current-user APIs backed by SQLite.

Passwords are stored as BCrypt hashes. Authentication state is maintained by a Spring HTTP session identified by the `JSESSIONID` cookie.

The frontend is not implemented in this stage. This guide describes how a separate frontend team should call the existing backend.

## 2. Database Structure

- Database name: `bmi_health_profiler`
- Database file: `data/bmi_health_profiler.db`
- Relative to project root
- Table: `users`

| Column | Type | Constraints |
|---|---|---|
| `user_id` | INTEGER | Primary key, auto increment |
| `username` | VARCHAR(50) | Unique, not null, cannot be empty or whitespace |
| `password_hash` | VARCHAR(255) | Not null |
| `created_at` | TIMESTAMP | Not null, default current timestamp |

The frontend must never access SQLite directly. It must use the authentication APIs.

## 3. API Documentation

Backend base URL:

```text
http://localhost:8080
```

### Registration

- Method: `POST`
- URL: `/api/auth/register`
- Purpose: Create a new user

Request:

```json
{
  "username": "aisha123",
  "password": "mypassword123"
}
```

Success, HTTP 201:

```json
{
  "success": true,
  "message": "Registration successful",
  "user": null
}
```

Possible errors:

- HTTP 409: username already exists
- HTTP 400: empty/invalid username or password

### Login

- Method: `POST`
- URL: `/api/auth/login`
- Purpose: Validate credentials and create a session

Request:

```json
{
  "username": "aisha123",
  "password": "mypassword123"
}
```

Success, HTTP 200:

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

Possible errors:

- HTTP 401: invalid username or password
- HTTP 400: empty or invalid fields

### Logout

- Method: `POST`
- URL: `/api/auth/logout`
- Purpose: Invalidate the current session

Response, HTTP 200:

```json
{
  "success": true,
  "message": "Logout successful",
  "user": null
}
```

### Current User

- Method: `GET`
- URL: `/api/auth/me`
- Purpose: Check whether the browser is authenticated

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

## 4. Frontend Integration Instructions

The frontend should use `fetch` with `credentials: "include"` for login and every session-dependent request. This allows the browser to retain and send the `JSESSIONID` session cookie.

### Registration

```javascript
async function register(username, password) {
  const response = await fetch("/api/auth/register", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    credentials: "include",
    body: JSON.stringify({ username, password })
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(data.message || "Registration failed");
  }

  return data;
}
```

On success, show `Registration successful`. Optionally redirect the user to the login page.

For duplicate usernames, show `Username already exists`.

For HTTP 400 validation errors, display `data.message` or a suitable field-specific message.

### Login

```javascript
async function login(username, password) {
  const response = await fetch("/api/auth/login", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    credentials: "include",
    body: JSON.stringify({ username, password })
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(data.message || "Login failed");
  }

  return data.user;
}
```

On success:

- Use `data.user.username` for the welcome or navigation display.
- Redirect to the BMI input page.
- Do not save or display a password or password hash.

For HTTP 401 login failures, display `Invalid username or password`.

### Check Authentication

```javascript
async function getCurrentUser() {
  const response = await fetch("/api/auth/me", {
    method: "GET",
    credentials: "include"
  });

  if (response.status === 401) {
    return null;
  }

  const data = await response.json();
  return data.user;
}
```

Use this on protected page load or in app initialization. If it returns `null`, redirect to login.

### Logout

```javascript
async function logout() {
  const response = await fetch("/api/auth/logout", {
    method: "POST",
    credentials: "include"
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(data.message || "Logout failed");
  }

  return data;
}
```

After logout, clear local UI authentication state and redirect to login or the welcome page.

### Validation

Client-side validation should match the backend:

- Username is required.
- Username maximum length is 50 characters.
- Password is required.
- Password minimum length is 8 characters.
- Password maximum length is 128 characters.

## 5. Suggested Frontend Flow

```text
Welcome Page
     |
Login / Signup
     |
Authentication
     |
BMI Input Form
     |
BMI Result
     |
Health Assessment
     |
ML Recommendation Engine
     |
Personalized Recommendations
```

## 6. File Structure

New backend files:

- `AuthController.java` - REST endpoints
- `AuthService.java` - validation and BCrypt login/registration logic
- `UserRepository.java` - parameterized SQLite operations
- `UserAccount.java` - database account model
- `AuthRequest.java` - registration/login request validation
- `AuthUser.java` - public user response
- `AuthResponse.java` - consistent API response

Modified backend file:

- `pom.xml` - adds BCrypt support

Existing Stage 23A files remain responsible for database configuration and startup initialization:

- `DatabaseConfig.java`
- `DatabaseInitializer.java`
- `db/schema.sql`
- `application.properties`

## 7. Running Instructions

Start the backend from the project root:

```powershell
mvn spring-boot:run
```

Backend URL:

```text
http://localhost:8080
```

Registration and login can be tested with PowerShell, Postman, or browser JavaScript.

Example PowerShell registration:

```powershell
$body = '{"username":"aisha123","password":"mypassword123"}'
Invoke-RestMethod -Uri "http://localhost:8080/api/auth/register" `
  -Method Post -ContentType "application/json" -Body $body
```

To verify storage:

```powershell
python -c "import sqlite3; c=sqlite3.connect(r'data\bmi_health_profiler.db'); print(c.execute('SELECT user_id, username, password_hash, created_at FROM users').fetchall()); c.close()"
```

The `password_hash` value should begin with `$2` and must not equal the submitted password.

## 8. Known Limitations

- Existing Spring HTTP sessions are in-memory and are invalidated when the application restarts.
- The account remains in SQLite after restart, so the user can log in again.
- No persistent “remember me” feature is implemented.
- No CORS configuration is required for same-origin frontend calls on port 8080.
- If frontend hosting changes to another origin, CORS and credential policy must be configured explicitly.
- Password reset, account roles, email verification, and account management are not implemented.
- The frontend login and signup pages are outside this backend stage and must be implemented separately.
