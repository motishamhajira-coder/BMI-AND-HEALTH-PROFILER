package com.healthprofiler.model;

public class UserAccount {

    private final long userId;
    private final String username;
    private final String passwordHash;

    public UserAccount(long userId, String username, String passwordHash) {
        this.userId = userId;
        this.username = username;
        this.passwordHash = passwordHash;
    }

    public long getUserId() {
        return userId;
    }

    public String getUsername() {
        return username;
    }

    public String getPasswordHash() {
        return passwordHash;
    }
}
