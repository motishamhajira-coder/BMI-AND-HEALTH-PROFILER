package com.healthprofiler.controller;

import com.healthprofiler.dto.AuthRequest;
import com.healthprofiler.dto.AuthResponse;
import com.healthprofiler.dto.AuthUser;
import com.healthprofiler.service.AuthService;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import jakarta.validation.Valid;
import java.sql.SQLException;
import java.util.Optional;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/auth")
public class AuthController {

    public static final String SESSION_USER = "AUTHENTICATED_USER";

    private final AuthService authService;

    public AuthController(AuthService authService) {
        this.authService = authService;
    }

    @PostMapping("/register")
    public ResponseEntity<AuthResponse> register(@Valid @RequestBody AuthRequest request)
            throws SQLException {
        Optional<AuthUser> registered = authService.register(
                request.getUsername(), request.getPassword());
        if (registered.isEmpty()) {
            return ResponseEntity.status(HttpStatus.CONFLICT)
                    .body(new AuthResponse(false, "Username already exists"));
        }
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new AuthResponse(true, "Registration successful"));
    }

    @PostMapping("/login")
    public ResponseEntity<AuthResponse> login(
            @Valid @RequestBody AuthRequest request,
            HttpServletRequest httpRequest) throws SQLException {
        Optional<AuthUser> authenticated = authService.login(
                request.getUsername(), request.getPassword());
        if (authenticated.isEmpty()) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED)
                    .body(new AuthResponse(false, "Invalid username or password"));
        }

        HttpSession session = httpRequest.getSession(true);
        session.setAttribute(SESSION_USER, authenticated.get());
        return ResponseEntity.ok(new AuthResponse(
                true, "Login successful", authenticated.get()));
    }

    @PostMapping("/logout")
    public ResponseEntity<AuthResponse> logout(HttpServletRequest httpRequest) {
        HttpSession session = httpRequest.getSession(false);
        if (session != null) {
            session.invalidate();
        }
        return ResponseEntity.ok(new AuthResponse(true, "Logout successful"));
    }

    @GetMapping("/me")
    public ResponseEntity<AuthResponse> me(HttpServletRequest httpRequest) {
        HttpSession session = httpRequest.getSession(false);
        if (session == null) {
            return unauthorized();
        }
        Object value = session.getAttribute(SESSION_USER);
        if (!(value instanceof AuthUser user)) {
            return unauthorized();
        }
        return ResponseEntity.ok(new AuthResponse(true, "Authenticated", user));
    }

    private ResponseEntity<AuthResponse> unauthorized() {
        return ResponseEntity.status(HttpStatus.UNAUTHORIZED)
                .body(new AuthResponse(false, "Authentication required"));
    }
}
