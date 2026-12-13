package com.healthprofiler.service;

import com.healthprofiler.database.UserRepository;
import com.healthprofiler.dto.AuthUser;
import com.healthprofiler.model.UserAccount;
import java.sql.SQLException;
import java.util.Optional;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.stereotype.Service;

@Service
public class AuthService {

    private final UserRepository userRepository;
    private final BCryptPasswordEncoder passwordEncoder;

    public AuthService(UserRepository userRepository) {
        this.userRepository = userRepository;
        this.passwordEncoder = new BCryptPasswordEncoder();
    }

    public Optional<AuthUser> register(String username, String password) throws SQLException {
        String normalizedUsername = username.trim();
        if (normalizedUsername.isEmpty()) {
            throw new IllegalArgumentException("Username is required");
        }
        if (normalizedUsername.length() > 50) {
            throw new IllegalArgumentException("Username must not exceed 50 characters");
        }
        if (password == null || password.isEmpty()) {
            throw new IllegalArgumentException("Password is required");
        }
        if (password.length() < 8 || password.length() > 128) {
            throw new IllegalArgumentException("Password must be between 8 and 128 characters");
        }
        if (userRepository.existsByUsername(normalizedUsername)) {
            return Optional.empty();
        }

        String passwordHash = passwordEncoder.encode(password);
        long userId = userRepository.insert(normalizedUsername, passwordHash);
        return Optional.of(new AuthUser(userId, normalizedUsername));
    }

    public Optional<AuthUser> login(String username, String password) throws SQLException {
        if (username == null || username.trim().isEmpty()
                || password == null || password.isEmpty()) {
            return Optional.empty();
        }

        UserAccount account = userRepository.findByUsername(username.trim());
        if (account == null || !passwordEncoder.matches(password, account.getPasswordHash())) {
            return Optional.empty();
        }
        return Optional.of(new AuthUser(account.getUserId(), account.getUsername()));
    }
}
