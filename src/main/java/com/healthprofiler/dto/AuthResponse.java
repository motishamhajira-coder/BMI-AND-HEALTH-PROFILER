package com.healthprofiler.dto;

public class AuthResponse {

    private final boolean success;
    private final String message;
    private final AuthUser user;

    public AuthResponse(boolean success, String message) {
        this(success, message, null);
    }

    public AuthResponse(boolean success, String message, AuthUser user) {
        this.success = success;
        this.message = message;
        this.user = user;
    }

    public boolean isSuccess() {
        return success;
    }

    public String getMessage() {
        return message;
    }

    public AuthUser getUser() {
        return user;
    }
}
