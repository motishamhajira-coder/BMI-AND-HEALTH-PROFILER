package com.healthprofiler.dto;

public class AuthUser {

    private final long userId;
    private final String username;

    public AuthUser(long userId, String username) {
        this.userId = userId;
        this.username = username;
    }

    public long getUserId() {
        return userId;
    }

    public String getUsername() {
        return username;
    }
}
